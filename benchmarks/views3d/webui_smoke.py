"""Authenticated pinned Open WebUI API smoke. Requires an isolated test instance."""

import argparse
import hashlib
import json
from pathlib import Path
import time
from uuid import uuid4

import httpx

from views3d.jobs import put, read


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url",required=True)
    parser.add_argument("--image",type=Path,required=True)
    parser.add_argument("--synthetic",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--model")
    parser.add_argument("--stage",choices=("signin","test"),default="test")
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    with httpx.Client(base_url=args.url,trust_env=False,timeout=20) as client:
        response = client.post("/api/v1/auths/signin",json={"email":"admin@localhost","password":"admin"})
        response.raise_for_status()
        if args.stage=="signin":
            print("Isolated WebUI test user ready")
            return
        client.headers["Authorization"] = "Bearer "+response.json()["token"]
        events = []
        prefix = "/api/v1/machines/3d_from_views"
        output = args.output/"webui-smoke.json"
        def record(event,**fields):
            events.append({"operation":event,**fields})
            put(output,events)
        def request(method,url,**kw):
            response = client.request(method,url,**kw)
            record(f"{method} {url}",status=response.status_code,content_type=response.headers.get("content-type"),
                   error=response.text[:1500] if response.is_error else None)
            response.raise_for_status()
            return response
        def call(name, body):
            data = request("POST",prefix+"/views3d/"+name,json=body).json()
            record("tool_response",tool=name,result=data)
            return data
        def upload(path):
            with path.open("rb") as stream:
                return request("POST",prefix+"/files/upload",params={"directory":"/sandbox/ui-smoke-"+nonce},
                               files={"file":(path.name,stream)}).json()["path"]

        nonce = uuid4().hex[:12]
        machines = request("GET","/api/v1/machines/").json()
        record("machine listing", machines=[{"id":m["id"],"name":m.get("name"),"config":m.get("config")} for m in machines])
        assert any(machine["id"]=="3d_from_views" and machine["config"]["chat_uploads"]=="filesystem"
                   for machine in machines)
        assert any(machine["id"] in {"sandbox","lab-sandbox"} for machine in machines)
        prompts = request("GET","/api/v1/prompts/").json()
        assert sum(p["command"]=="/3d_from_views" for p in prompts)==1
        spec = request("GET",prefix+"/openapi.json").json()
        paths = {v["operationId"]:p for p,methods in spec["paths"].items() for v in methods.values() if
                 isinstance(v,dict) and "operationId" in v}
        record("schema inventory",tools=sorted(paths))
        assert {"views3d_create_job","views3d_export","read_file","run_command"} <= paths.keys()
        uploaded = upload(args.image)
        raw = request("GET",prefix+paths["read_file"],params={"path":uploaded})
        assert raw.headers["content-type"].startswith("image/")
        assert hashlib.sha256(raw.content).digest()==hashlib.sha256(args.image.read_bytes()).digest()
        record("exact uploaded image",sha256=hashlib.sha256(raw.content).hexdigest(),bytes=len(raw.content))
        j = call("create_job",{"paths":[uploaded],"mode":"repeated"})["job"]
        cropped = call("crop_image",{"job":j,"image":"img1","box":[120,110,400,390]})
        assert request("GET",prefix+paths["read_file"],params={"path":cropped["view"]}).content.startswith(b"\x89PNG")

        synth = [upload(args.synthetic/f"img{i}.png") for i in (1,2)]
        known = call("create_job",{"paths":synth,"mode":"multi_view","policy":{"max_attempts":1}})["job"]
        attempt = next(args.synthetic.glob("jobs/*/attempts/000"))
        call("configure",{"job":known,**{kind:read(attempt/f"{kind}.json") for kind in ("scene","observations","geometry")}})
        call("fit_geometry",{"job":known})
        for i in range(90):
            status = call("job_status",{"job":known})
            if not status["active"]:
                break
            time.sleep(.5)
        assert status["best_attempt"]==0 and status["stop_reason"]=="max_attempts",status
        result = call("export",{"job":known})
        download = request("GET",prefix+"/files/view",params={"path":result["zip"]})
        assert hashlib.sha256(download.content).hexdigest()==result["sha256"]
        (args.output/"webui-downloaded.zip").write_bytes(download.content)
        record("download",sha256=result["sha256"],bytes=len(download.content))
        if args.model:
            # Native mode must produce a machine tool dispatch with actual image bytes returned.
            prompt = (f"Call the machine read_file tool on {cropped['view']} to inspect the image. "
                      f"Then call views3d_inspect_images for job {j}. "
                      "Report the original image width and height from the tool result. Use native tool calls.")
            request_id = str(uuid4())
            message_id = str(uuid4())
            message = {"role":"user","id":request_id,"content":prompt,
                       "files":[{"type":"file","name":args.image.name,"path":uploaded,"machine_id":"3d_from_views"}]}
            body = {"model":args.model,"machine_id":"3d_from_views","stream":True,
                    "parent_id":None,"id":message_id,"user_message":message,
                    "params":{"function_calling":"native","think":False,"max_tokens":500},
                    "messages":[message]}
            try:
                started = request("POST","/api/chat/completions",json=body,timeout=40)
                chat_id = started.json().get("chat_id") if "application/json" in started.headers["content-type"] else None
            except httpx.ReadTimeout:
                record("streaming client timed out; looking up saved chat")
                chat_id = None
            if chat_id is None:
                # The streaming API may continue saving the chat after an HTTP read timeout.
                index = request("GET","/api/v1/chats/").json()
                for chat in index[:15]:
                    saved = request("GET","/api/v1/chats/"+chat["id"]).json().get("chat",{})
                    if request_id in saved.get("history",{}).get("messages",{}):
                        chat_id = chat["id"]
                        break
                if chat_id is None:
                    raise RuntimeError("The submitted model chat was not found in the test user’s saved history")
            completed = {}
            for _ in range(125):
                response = client.get("/api/v1/chats/"+chat_id)
                response.raise_for_status()
                completed = response.json().get("chat",{}).get("history",{}).get("messages",{}).get(message_id,{})
                if completed.get("done"):
                    break
                time.sleep(1)
            tools_called = [{"name":item.get("name"),"status":item.get("status")} for item in completed.get("output",[])
                            if item.get("type")=="function_call"]
            visible = [part.get("text") for item in completed.get("output",[]) if item.get("type")=="message"
                       for part in item.get("content",[]) if part.get("type")=="output_text"]
            record("native chat response",visible=visible,tools=tools_called,done=completed.get("done"),
                   usage=completed.get("usage"),chat_id=chat_id)
            assert completed.get("done") and {"read_file","views3d_inspect_images"} <= {
                item["name"] for item in tools_called},tools_called
        print(json.dumps({"job":known,"download":str(args.output/"webui-downloaded.zip"),"events":len(events)}))


if __name__=="__main__":
    main()
