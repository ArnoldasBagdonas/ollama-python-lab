"""Run the requested local providers sequentially against the shared views3d tool contract."""

import argparse
import base64
import csv
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
from uuid import uuid4
import platform
import shutil
import statistics
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from PIL import Image

from views3d.artifacts import export
from views3d.contract import TOOLS, dispatch
from views3d.catalog import bounded_seconds, model_settings
from views3d.jobs import JobStore, put, read
from views3d.schema import Policy
from pydantic import ValidationError
from seating_protocol import seating_attempt
import re

ROOT = Path(__file__).resolve().parents[2]
MODELS = ("qwen3.6:35b","qwen4:35b-a3b-q4_K_M","muse-glimmer-1.5:30b")
NPU = "qwen3.5:9b"
FLM = "qwen3.5-9b-FLM"

ANALYZE = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "scene": {"type":"string","description":"Visible structure, clear exclusions and occlusion."},
        "instances": {"type":"array","items":{"type":"object","properties":{
            "id":{"type":"string"},"bounds":{"type":"array","items":{"type":"integer"},"minItems":4,"maxItems":4},
            "facing":{"type":"string"},"yaw":{"type":"number","description":"Object heading in radians. At zero its front faces +Y, away from a camera at the front of the scene."},"landmarks":{"type":"array","items":{"type":"object","properties":{
                "feature":{"type":"string"},"x":{"type":"number"},"y":{"type":"number"},
                "confidence":{"type":"number"}},"required":["feature","x","y"]}}},
            "required":["id","bounds","facing","yaw","landmarks"]}},
    },
    "required": ["scene","instances"],
}

CROP_REVIEW = {
    "type":"object", "additionalProperties":False,
    "properties":{
        "visible_feature":{"type":"string"},
        "point_1000":{"type":"array","minItems":2,"maxItems":2,
                      "items":{"type":"integer","minimum":0,"maximum":1000}},
    },
    "required":["visible_feature","point_1000"],
}


GEOMETRY_EXAMPLE = """Generic example of the exact JSON value for geometry (use the photo for your own values):
{"parameters":{"width":{"initial":80,"lower":80,"upper":80},
"height":{"initial":30,"lower":16,"upper":50}},
"scale":{"parameter":"width","kind":"assumed","note":"80 mm width assumed"},
"frame":"Origin at center at floor, Z up",
"nodes":{"base":{"op":"box","origin":["-width/2",-10,0],"size":["width",20,"height"]}},
"components":{"base":"base"},
"features":{"top_left":{"component":"base","point":["-width/2",-10,"height"]}}}
Use JSON strings for EVERY parameter reference and arithmetic expression, including in vectors. JSON numbers are constants.
Give each point three coordinates. Parameter referenced by scale must have lower == upper == initial.
Use boxes and cylinders to establish a valid first result; they have native properties. Avoid overlap by placing adjacent faces
at equal coordinates. Add one or two curved profiles if feasible. For a curve feature use
{"component":"base","curve":[{"kind":"bezier","points":[[0,0,0],[0,2,1],[0,3,2],[0,4,0]]}]}.
Angles are radians for poses. Do not output an escaped JSON string for the geometry: return an object.
"""


def redact(value):
    if isinstance(value,dict):
        return {k:redact(v) for k,v in value.items() if k not in {"thinking","reasoning","reasoning_content","messages"}}
    if isinstance(value,list):
        return [redact(v) for v in value]
    if isinstance(value,str):
        return re.sub(r"<think>.*?(?:</think>|$)","",value,flags=re.DOTALL)
    return value


def inline(schema):
    defs = schema.get("$defs",{})
    def expand(node):
        if isinstance(node,dict):
            if "$ref" in node:
                return expand(defs[node["$ref"].split("/")[-1]])
            return {k:expand(v) for k,v in node.items() if k not in {"$defs","title","discriminator"}}
        if isinstance(node,list):
            return [expand(v) for v in node]
        return node
    return expand(schema)


def local_endpoint(url):
    address = urlparse(url)
    try:
        private = ipaddress.ip_address(address.hostname).is_private
    except ValueError:
        private = address.hostname in {"localhost","ollama-direct","ollama","lemonade"}
    if not private or address.scheme != "http" or address.username or address.password:
        raise ValueError("Use a local HTTP provider address")
    return url.rstrip("/")


def image_payload(path, maximum=None):
    if maximum:
        with Image.open(path) as source:
            image = source.convert("RGB")
            image.thumbnail((maximum,maximum))
            data = io.BytesIO()
            image.save(data,format="PNG")
            return base64.b64encode(data.getvalue()).decode(), image.size
    with Image.open(path) as source:
        size = source.size
    return base64.b64encode(path.read_bytes()).decode(), size


class LocalOnlyRedirects(HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):
        raise HTTPError(request.full_url,code,"Provider redirects are disabled",headers,fp)


class Provider:
    def __init__(self, base, model, context, log, *, flm=False, request_timeout=300):
        self.base = local_endpoint(base)
        self.model = model
        self.context = context
        self.flm = flm
        self.request_timeout = request_timeout
        self.log = log
        self.opener = build_opener(ProxyHandler({}),LocalOnlyRedirects())

    def api(self,path,payload=None,timeout=240):
        encoded = payload if isinstance(payload,bytes) else (json.dumps(payload).encode() if payload is not None else None)
        request = Request(self.base+path,data=encoded,headers={"Content-Type":"application/json"})
        try:
            with self.opener.open(request,timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            body = exc.read(2000).decode(errors="replace")
            raise RuntimeError(f"{path} HTTP {exc.code}: {body}") from exc

    def query(self, text, name, tool, description, images=(), max_tokens=3000, timeout=180, seed=42):
        started = time.monotonic()
        function = {"type":"function","function":{"name":name,"description":description,"parameters":tool}}
        if self.flm:
            content = [{"type":"text","text":text}]
            content += [{"type":"image_url","image_url":{"url":"data:image/png;base64,"+image}} for image in images]
            body = {"model":self.model,"messages":[{"role":"user","content":content}],"stream":False,
                    "tools":[function],"max_tokens":max_tokens,"temperature":0.1,"seed":seed,
                    "chat_template_kwargs":{"enable_thinking":False}}
            route = "/api/v1/chat/completions"
        else:
            body = {"model":self.model,"messages":[{"role":"user","content":text,**({"images":images} if images else {})}],
                    "stream":False,"tools":[function],"keep_alive":"5m","think":False,
                    "options":{"num_predict":max_tokens,"temperature":0.1,"seed":seed}}
            if self.context is not None:
                body["options"]["num_ctx"] = self.context
            route = "/api/chat"
        encoded = json.dumps(body).encode()
        transfer_ready = time.monotonic()
        try:
            output = redact(self.api(route,encoded,timeout))
        except (OSError,ValueError,RuntimeError) as e:
            self.event({"event":"provider_error","model":self.model,"tool":name,"seconds":time.monotonic()-started,
                        "error":str(e),"request_timeout_seconds":timeout})
            raise
        self.event({"event":"provider_response","model":self.model,"tool":name,"prompt":text,
                    "image_bytes":sum(len(i) for i in images),"http_body_bytes":len(encoded),"image_base64_sha256":[hashlib.sha256(i.encode()).hexdigest() for i in images],
                    "tool_schema_sha256":hashlib.sha256(json.dumps(tool,sort_keys=True).encode()).hexdigest(),
                    "generation_budget":max_tokens,"request_timeout_seconds":timeout,"seed":seed,"temperature":0.1,"thinking_requested":False,
                    "local_serialization_seconds":transfer_ready-started,"seconds":time.monotonic()-started,
                    "reply":output})
        message = output["choices"][0]["message"] if self.flm else output["message"]
        for call in message.get("tool_calls") or []:
            function = call["function"]
            if function["name"] == name:
                data = function["arguments"]
                return json.loads(data) if isinstance(data,str) else data
        raise ValueError(f"{self.model} did not call {name}")

    def event(self,data):
        with self.log.open("a") as stream:
            stream.write(json.dumps(data,allow_nan=False)+"\n")


def telemetry():
    data = {}
    try:
        mem = {line.split(":")[0]:int(line.split()[1])*1024 for line in Path("/proc/meminfo").read_text().splitlines()
               if line.split(":")[0] in {"MemTotal","MemAvailable","SwapTotal","SwapFree"}}
        data["system_ram_in_use_bytes"] = mem["MemTotal"]-mem["MemAvailable"]
        data["system_swap_in_use_bytes"] = mem["SwapTotal"]-mem["SwapFree"]
    except (OSError,ValueError,KeyError):
        pass
    for name in ("mem_info_vram_used","mem_info_gtt_used","gpu_busy_percent"):
        for device in Path("/sys/class/drm").glob("card[0-9]*/device"):
            try:
                data[name] = int((device/name).read_text().strip())
                break
            except (OSError,ValueError):
                continue
    return data


class Monitor:
    def __enter__(self):
        self.peak = {}
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.sample,daemon=True)
        self.thread.start()
        return self

    def sample(self):
        while not self.stop.is_set():
            for key, value in telemetry().items():
                self.peak[key] = max(value,self.peak.get(key,0))
            self.stop.wait(1)

    def __exit__(self,*args):
        self.stop.set()
        self.thread.join()


def ask(store, job, provider, name, prompt, context, pictures, deadline, seed):
    schema, description = TOOLS[name]
    spec = inline(schema.model_json_schema())
    spec["properties"].pop("job",None)
    spec["required"] = [field for field in spec.get("required",[]) if field != "job"]
    error = ""
    for _ in range(2):
        if time.monotonic() >= deadline:
            raise TimeoutError("Run reached its wall-clock limit")
        try:
            arguments = provider.query(prompt+"\n"+context+"\n"+error,"views3d_"+name,spec,description,
                                       pictures, max_tokens=3000, timeout=max(1,min(provider.request_timeout,deadline-time.monotonic())),seed=seed)
            result = dispatch(store,name,{**arguments,"job":job})
            provider.event({"event":"tool_result","name":name,"result":result})
            return arguments,result
        except (ValueError,TypeError) as exc:
            detail = ([{"location":item["loc"],"error":item["msg"]}
                       for item in exc.errors(include_input=False,include_url=False)[:8]]
                      if isinstance(exc,ValidationError) else str(exc))
            error = "Prior call failed. Correct this and call the tool: "+str(detail)[:1800]
            provider.event({"event":"tool_error","name":name,"error":error})
    raise ValueError(f"{name} rejected twice: {error}")


def inspect_hybrid_crop(store, job, provider, seeds, deadline, seed):
    def area(item):
        left,top,right,bottom = item["roi"]
        return (right-left)*(bottom-top)

    selected = max(seeds,key=area)
    crop = dispatch(store,"crop_image",{"job":job,"image":"img1","box":selected["roi"]})
    provider.event({"event":"tool_result","name":"crop_image","result":crop})
    encoded,(width,height) = image_payload(Path(crop["view"]))
    instructions = (
        "Look at the cropped photograph. The reconstruction target is a wooden armchair. Exclude the table, "
        "background furniture and unrelated objects. Report one visible feature of an armchair in the crop and a point "
        "on that feature. Use integer thousandths for x and y, with [0,0] at top-left and [1000,1000] at bottom-right. "
        'Use the tool with two separate JSON fields, for example {"visible_feature":"feature description","point_1000":[500,500]}. '
        'If no armchair feature is visible, use {"visible_feature":"not visible","point_1000":[0,0]}.')
    location = {"instance":selected["id"],"crop_box":crop["roi"]}
    left,top = crop["original_origin"]
    for _ in range(2):
        remaining = deadline-time.monotonic()
        if remaining <= 1:
            raise TimeoutError("Run reached its wall-clock limit before the crop review")
        try:
            reply = provider.query(instructions,"record_crop",CROP_REVIEW,"Describe one visible armchair feature.",
                                   [encoded],max_tokens=300,timeout=min(provider.request_timeout,remaining),seed=seed)
            x,y = reply["point_1000"]
            feature = reply["visible_feature"]
            if (not isinstance(feature,str) or not 1<=len(feature.strip())<=400
                    or any(type(v) is not int or not 0<=v<=1000 for v in (x,y))):
                raise ValueError("Invalid crop feature or normalized point")
        except (ValueError,TypeError,KeyError) as exc:
            instructions += "\nThe previous call was malformed. Include both JSON fields with no markup or extra text."
            provider.event({"event":"crop_tool_error","error":str(exc)})
            continue
        if feature.strip().lower()=="not visible":
            return {"status":"no_target",**location}
        return {"status":"passed",**location,"visible_feature":feature,
                "pixel_original":[left+round(x*(width-1)/1000),top+round(y*(height-1)/1000)]}
    raise ValueError("The provider returned two malformed crop reviews")


def run(args, route, model, number, logdir, main, vision, load_status):
    data = {"route":route,"model":model,"run":number,"provider_path":"direct-provider","load_at_start":load_status,
            "requested_context":main.context,"max_context":args.max_context,"vision_context":vision.context,
            "request_timeout_seconds":main.request_timeout,"vision_request_timeout_seconds":vision.request_timeout,
            "run_timeout_seconds":args.timeout,"max_attempts":args.attempts,"authoring":args.geometry_authoring,
            "status":"failed","prompt_sha256":None}
    seed = 42+number-1
    data["seed"] = seed
    begin = time.monotonic()
    deadline = begin+args.timeout
    prompt = (ROOT/"prompts/3d_from_views_blind.md").read_text()
    data["prompt_sha256"] = hashlib.sha256(prompt.encode()).hexdigest()
    input_dir = logdir/"input"
    input_dir.mkdir()
    original = input_dir/args.image.name
    shutil.copyfile(args.image,original)
    data["input_filename"] = original.name
    data["input_sha256"] = hashlib.sha256(original.read_bytes()).hexdigest()
    options = Policy(patience=args.patience,min_improvement=args.min_improvement,max_attempts=args.attempts,
                     timeout=args.timeout)
    store = JobStore(logdir/"jobs",input_dir)
    job = store.create([str(original)],"repeated","Blind local-model benchmark",options)["job"]
    data["job"] = job
    frozen = store.root(job)
    encoding_start = time.monotonic()
    pictures,size = image_payload(frozen/"images"/"img1.png")
    data["image_encoding_seconds"] = time.monotonic()-encoding_start
    input_context = f"Image ID img1. Dimensions {size[0]} x {size[1]} pixels. Use original top-left coordinates."
    geometry = scene = observations = None
    with Monitor() as monitor:
        try:
            if args.geometry_authoring == "seating":
                seating_attempt(args,data,store,job,frozen,main,vision,[pictures],size,prompt,deadline,seed,ask)
                return data
            start = time.monotonic()
            analysis = vision.query(prompt+"\n"+input_context+
                                    "\nCall record_image with your visual findings for all visible instances. "
                                    "Include yaw hints and consistent visible original-pixel landmark names. Give clear ROIs inside the image. Call promptly.",
                                    "record_image",ANALYZE,"Structured visual evidence from the photo",
                                    [pictures],max_tokens=1800,timeout=min(vision.request_timeout,max(1,deadline-time.monotonic())),seed=seed)
            data["vision_seconds"] = time.monotonic()-start
            data["vision_model"] = vision.model
            put(logdir/"vision_annotations.json",analysis)
            # Hybrid sends no image bytes to the main orchestration model.
            visual = [] if route=="hybrid" else [pictures]
            context = input_context+"\nVisual observations from the image route:\n"+json.dumps(analysis)
            feedback = ""
            for cycle in range(args.attempts):
                if cycle == 0:
                    findings = analysis.get("instances",[])
                    if len(findings) != 4:
                        raise ValueError(f"Image route identified {len(findings)} instances; four are required")
                    seeds = []
                    for item in findings:
                        x0,y0,x1,y1 = item["bounds"]
                        seeds.append({"id":item["id"],"roi":[max(0,x0),max(0,y0),min(size[0],x1),min(size[1],y1)],
                                      "yaw":item["yaw"],"description":item["facing"]})
                    tool_args = {"job":job,"scale_mm":600,"instances":seeds}
                    seeded = dispatch(store,"seed_scene",tool_args)
                    main.event({"event":"tool_result","name":"seed_scene","args":tool_args,"result":seeded})
                    scene = read(frozen/"revisions"/seeded["revision"])
                    if route=="hybrid" and args.hybrid_crop:
                        started = time.monotonic()
                        try:
                            review = inspect_hybrid_crop(store,job,vision,seeds,deadline,seed)
                            data["crop_review"] = review
                            if review["status"]=="passed":
                                context += "\nSupplementary model observation in original pixels:\n"+json.dumps(review)
                        except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
                            data["crop_review"] = {"status":"failed","error":str(exc)}
                            vision.event({"event":"crop_review_error","error":str(exc)})
                        data["vision_seconds"] += time.monotonic()-started
                if cycle == 0 or not feedback or not feedback.get("cad_valid"):
                    if args.geometry_authoring=="draft":
                        hints = ("\nCall views3d_define_draft with a simple assembly. Use only numeric coordinates, no expressions. "
                                 "Place Z=0 at the common floor. X is width, Y points toward the front of the object. "
                                 "Each box origin gives its smallest X, Y and Z coordinates. Size is positive X length, Y depth, Z height. "
                                 "Give distinct components including those inferred from occlusions. Place adjacent boxes with touching faces "
                                 "and avoid all positive volume overlaps. Use width_mm=600 and assumed scale. "
                                 "Use 6 to 10 parts and keep the result concise. For every repeated landmark in the visual report, use its exact "
                                 "feature ID and a reasonable vertex anchor in [0,1] for the bounding box of the associated part. "
                                 'Example part: {"id":"base","kind":"box","origin":[-40,0,10],"size":[80,20,20]}. '
                                 'Example point: {"id":"base_top_left","part":"base","anchor":[0,0,1]}. '
                                 "An optional end anchor defines a visible line feature on the same part.")
                        name = "define_draft"
                    else:
                        hints = ("\n"+GEOMETRY_EXAMPLE+"\nDefine geometry only. Use separate named parametric editable components "
                                 "and visible semantic features named consistently with the visual landmarks. "
                                 "Keep the tool arguments under 2300 generated tokens.")
                        name = "define_geometry"
                    _,configured = ask(store,job,main,name,prompt,context+hints+
                                       ("\nPrevious CAD result: "+json.dumps(feedback) if feedback else ""),
                                       visual,deadline,seed)
                    geometry = read(frozen/"revisions"/configured["revision"])
                feature_names = {name:{"component": f["component"],"kind":"point" if f.get("point") else "curve"}
                                 for name,f in geometry["features"].items()}
                translated = []
                for item in analysis["instances"]:
                    for landmark in item["landmarks"]:
                        name = landmark["feature"]
                        feat = feature_names.get(name)
                        if feat and feat["kind"]=="point" and 0 <= landmark["x"] < size[0] and 0 <= landmark["y"] < size[1]:
                            translated.append({"image":"img1","instance":item["id"],"component":feat["component"],
                                               "feature":name,"kind":"point","pixels":[[landmark["x"],landmark["y"]]],
                                               "confidence":landmark.get("confidence",.7),"source":"vision_model"})
                if cycle==0 and len(translated)>=12 and len({row["instance"] for row in translated})==4:
                    tool_args = {"job":job,"observations":{"items":translated}}
                    result = dispatch(store,"set_observations",tool_args)
                    main.event({"event":"tool_result","name":"set_observations","args":tool_args,"result":result})
                else:
                    observations = ask(store,job,main,"set_observations",prompt,context+
                                   "\nUse this exact list of declared 3D feature names and components: "+json.dumps(feature_names)+
                                   "\nScene instance IDs: "+json.dumps([r["id"] for r in scene["instances"]])+
                                   "\nUse visible original pixels only. Record source vision_model. "
                                   "Include between three and eight good observations per instance. Use the same feature IDs across attempts. "
                                   "Keep the tool call under 2200 tokens. "
                                   + ("Previous result: "+json.dumps(feedback) if feedback else ""),
                                   visual,deadline,seed)[0]["observations"]
                remaining = deadline-time.monotonic()
                if remaining <= 1:
                    raise TimeoutError("Run reached its wall-clock limit before a fit")
                result = dispatch(store,"fit_geometry",{"job":job,"options":{"starts":2,"evaluations":100,"seed":seed}})
                main.event({"event":"tool_result","name":"fit_geometry","result":result})
                while (state := store.status(job))["active"] and time.monotonic() < deadline:
                    time.sleep(.5)
                if state["active"]:
                    store.cancel(job)
                    state = store.wait(job)
                feedback = state["history"][-1]
                main.event({"event":"tool_result","name":"job_status","result":state})
                if state["stop_reason"]:
                    break
            state = store.status(job)
            data["controller"] = state
            winner = state["best_attempt"]
            data["status"] = "valid_cad" if winner is not None else "failed"
            if winner is not None:
                selected = state["history"][winner]
                data["feedback_score"] = selected["score"]
                data["fit_rmse_px"] = selected["fit_rmse_px"]
                data["solid_count"] = selected["solid_count"]
        except (OSError,ValueError,KeyError,RuntimeError) as exc:
            data["error"] = str(exc)
            data["failure_type"] = type(exc).__name__
        finally:
            data["seconds"] = time.monotonic()-begin
            data["resources"] = monitor.peak
            data["controller"] = store.status(job)
            best = data["controller"]["best_attempt"]
            if best is not None:
                selected = data["controller"]["history"][best]
                data.update(status="valid_cad",feedback_score=selected["score"],fit_rmse_px=selected["fit_rmse_px"],
                            solid_count=selected["solid_count"])
            reason = data["controller"]["stop_reason"]
            if reason is None:
                if time.monotonic() >= deadline:
                    reason = "run_timeout"
                elif data.get("failure_type") == "TimeoutError":
                    reason = "provider_request_timeout"
                else:
                    reason = "configuration_or_tool_failure"
            data["stop_reason"] = reason
            for name in ("vision_annotations.json","calls.jsonl"):
                if (logdir/name).is_file():
                    shutil.copyfile(logdir/name,frozen/name)
            data["evidence"] = export(store,job,evidence_only=True)
    return data


def aggregate(rows, output):
    result = []
    for key in dict.fromkeys((r["route"],r["model"]) for r in rows):
        selected = [r for r in rows if (r["route"],r["model"]) == key]
        times = [r["seconds"] for r in selected if "seconds" in r]
        valid = [r for r in selected if r["status"]=="valid_cad"]
        result.append({"route":key[0],"model":key[1],"runs":len(selected),"valid_cad":len(valid),
                       "independently_valid":sum(bool(r.get("independent_pass")) for r in valid),
                       "median_seconds":statistics.median(times) if times else None,
                       "min_seconds":min(times) if times else None,"max_seconds":max(times) if times else None,
                       "failures":[r.get("error",r["status"]) for r in selected if r["status"]!="valid_cad"]})
    put(output/"matrix.json",{"runs":rows,"aggregate":result,
                             "host":{"platform":platform.platform(),"initial_resources":telemetry()}})
    with (output/"matrix.csv").open("w") as stream:
        fields = ["route","model","run","status","seconds","solid_count","feedback_score","error"]
        writer = csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama",default=os.environ.get("VIEWS3D_OLLAMA","http://localhost:11434"))
    parser.add_argument("--lemonade",default=os.environ.get("VIEWS3D_LEMONADE",os.environ.get("LAB_NPU_URL","http://localhost:13305").removesuffix("/v1")))
    parser.add_argument("--image",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--model",choices=(*MODELS,NPU))
    parser.add_argument("--strategy",choices=("gpu","hybrid","npu","compare","matrix"),default="matrix")
    parser.add_argument("--runs",type=int,default=3)
    parser.add_argument("--timeout",type=int,help="Override the catalog reconstruction-run deadline in seconds.")
    parser.add_argument("--request-timeout",type=int,help="Override the catalog per-inference HTTP deadline in seconds.")
    parser.add_argument("--attempts",type=int,default=4)
    parser.add_argument("--patience",type=int,default=3)
    parser.add_argument("--min-improvement",type=float,default=.10)
    parser.add_argument("--resume",action="store_true")
    parser.add_argument("--residency",choices=("mixed","cold","warm"),default="mixed",
                        help="Ollama load policy. Pre-existing resident models are kept.")
    parser.add_argument("--geometry-authoring",choices=("draft","full","seating"),default="seating")
    parser.add_argument("--hybrid-crop",action="store_true",help="Send a model-selected ROI crop to the NPU on hybrid routes.")
    args = parser.parse_args()
    if not 1 <= args.runs <= 20:
        parser.error("--runs must be between 1 and 20")
    if args.timeout is not None:
        bounded_seconds(args.timeout,"--timeout",minimum=10)
    if args.request_timeout is not None:
        bounded_seconds(args.request_timeout,"--request-timeout")
    Policy(patience=args.patience,min_improvement=args.min_improvement,max_attempts=args.attempts)
    args.image = args.image.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    gpu_catalog = read(ROOT/"model-config/models.gpu.json")
    npu_settings = model_settings(read(ROOT/"model-config/models.npu.json"),NPU)
    vision_context = npu_settings.context
    models = [args.model] if args.model and args.model!=NPU else list(MODELS)
    configurations = [(strategy,model) for model in models for strategy in ("gpu","hybrid")
                      if args.model != NPU and args.strategy in {strategy,"matrix","compare"}]
    if args.strategy in {"matrix","npu"} and args.model in {None,NPU}:
        configurations.append(("npu",NPU))
    rows = []
    for route,model in configurations:
        settings = npu_settings if route=="npu" else model_settings(gpu_catalog,model)
        limits = argparse.Namespace(**vars(args))
        limits.timeout = args.timeout if args.timeout is not None else settings.run_timeout_seconds
        limits.request_timeout = args.request_timeout if args.request_timeout is not None else settings.request_timeout_seconds
        limits.max_context = settings.max_context
        cold = None
        for number in range(1,args.runs+1):
            logdir = output/f"{route}-{model.replace(':','-')}-{number:02}"
            if args.resume and (logdir/"result.json").exists():
                rows.append(read(logdir/"result.json"))
                continue
            if args.resume and logdir.exists():
                logdir.rename(output/f"interrupted-{logdir.name}-{uuid4().hex[:8]}")
            logdir.mkdir()
            main = Provider(args.lemonade,FLM,vision_context,logdir/"calls.jsonl",flm=True,
                            request_timeout=limits.request_timeout) if route=="npu" else Provider(
                args.ollama,model,settings.context,logdir/"calls.jsonl",request_timeout=limits.request_timeout)
            vision = main if route!="hybrid" else Provider(args.lemonade,FLM,vision_context,logdir/"calls.jsonl",flm=True,
                                                             request_timeout=limits.request_timeout)
            data = {"route":route,"model":model,"run":number,"status":"blocked"}
            try:
                inventory = None
                npu_state = {}
                if route in {"npu","hybrid"}:
                    npu_state["before"] = vision.api("/api/v1/health",timeout=10)
                    inventory = vision.api("/api/v1/models",timeout=10)
                    npu_model = next((item for item in inventory["data"] if item["id"]==FLM and item.get("downloaded")),None)
                    if npu_model is None:
                        raise ValueError("Exact requested NPU weights are not installed")
                gpu = None
                if route != "npu":
                    tags = main.api("/api/tags",timeout=10)
                    entry = next((item for item in tags["models"] if item["name"]==model),None)
                    if entry is None:
                        raise ValueError("Exact requested Ollama weights are not installed")
                    show = main.api("/api/show",{"model":model},timeout=20)
                    ps = main.api("/api/ps",timeout=10)
                    resident = any(item["name"]==model or item.get("digest")==entry.get("digest")
                                   for item in ps["models"])
                    if cold is None:
                        cold = not resident
                    gpu = {"entry":entry,"details":show.get("details"),"capabilities":show.get("capabilities"),
                           "version":main.api("/api/version",timeout=10),"before":ps}
                    load = "resident" if resident else "cold"
                    if args.residency=="warm" and load=="cold":
                        started = time.monotonic()
                        options = {"num_ctx":main.context} if main.context is not None else {}
                        warmup = main.api("/api/generate",{"model":model,"keep_alive":"5m","options":options},
                                          timeout=limits.request_timeout)
                        gpu["warmup"] = {"seconds":time.monotonic()-started,"response":redact(warmup)}
                        load = "resident"
                else:
                    load = "resident" if npu_state["before"].get("model_loaded") else "cold"
                data = run(limits,route,model,number,logdir,main,vision,load)
                if gpu is not None:
                    gpu["after"] = main.api("/api/ps",timeout=10)
                    active = next((item for item in gpu["after"]["models"] if item["name"]==model),{})
                    data["actual_context"] = active.get("context_length")
                    data["size_vram"] = active.get("size_vram")
                    if active and active.get("size_vram")==0:
                        data["status"] = "unsupported_accelerator"
                        data["error"] = "Ollama reported zero GPU-resident bytes for this route."
                if inventory:
                    npu_state["after"] = vision.api("/api/v1/health",timeout=10)
                    device = next((r.get("device") for r in npu_state["after"].get("all_models_loaded",[])
                                  if r.get("model_name")==FLM),None)
                    if device is not None and device!="npu":
                        data["status"] = "unsupported_accelerator"
                        data["error"] = f"Expected an NPU backend, but Lemonade reported {device!r}."
                data["providers"] = {"gpu":gpu,"npu":inventory,"npu_runtime":npu_state or None}
            except (RuntimeError,ValueError,OSError) as exc:
                data["error"] = str(exc)
            put(logdir/"result.json",data)
            rows.append(data)
            aggregate(rows,output)
            print(route,model,number,data["status"],data.get("error",""),flush=True)
            if route!="npu" and cold and args.residency=="cold":
                try:
                    main.api("/api/generate",{"model":model,"keep_alive":0},timeout=40)
                except (RuntimeError,OSError) as exc:
                    print(f"Could not unload benchmark model {model}: {exc}",flush=True)
        if route != "npu" and cold and args.residency!="cold":
            try:
                main.api("/api/generate",{"model":model,"keep_alive":0},timeout=40)
            except (RuntimeError,OSError) as exc:
                print(f"Could not unload benchmark model {model}: {exc}",flush=True)
    aggregate(rows,output)


if __name__=="__main__":
    main()
