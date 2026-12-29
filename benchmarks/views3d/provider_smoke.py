"""Check installed checkpoints with a synthetic vision and structured tool call."""

import argparse
import io
import base64
import os
from pathlib import Path
import time

from PIL import Image, ImageDraw

from benchmark import FLM, MODELS, NPU, ROOT, Provider, redact
from views3d.jobs import put, read
from views3d.catalog import model_settings

TOOL = {"type":"object","properties":{"color":{"type":"string"}},"required":["color"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama",default=os.environ.get("VIEWS3D_OLLAMA","http://localhost:11434"))
    parser.add_argument("--lemonade",default=os.environ.get("VIEWS3D_LEMONADE",os.environ.get("LAB_NPU_URL","http://localhost:13305").removesuffix("/v1")))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--model",choices=(*MODELS,NPU))
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    picture = Image.new("RGB",(256,256),"white")
    ImageDraw.Draw(picture).rectangle((48,48,208,208),fill="blue")
    data = io.BytesIO()
    picture.save(data,format="PNG")
    encoded = base64.b64encode(data.getvalue()).decode()
    gpu_catalog = read(ROOT/"model-config/models.gpu.json")
    npu_contexts = read(ROOT/"model-config/models.npu.json")["context"]
    for model in [args.model] if args.model else (*MODELS,NPU):
        label = model.replace(":","-")
        flm = model==NPU
        context = npu_contexts[model] if flm else model_settings(gpu_catalog,model).context
        provider = Provider(args.lemonade if flm else args.ollama,FLM if flm else model,
                            context,args.output/f"{label}.jsonl",flm=flm)
        result = {"model":model,"requested_context":context,"status":"blocked"}
        started = time.monotonic()
        unload = False
        try:
            if flm:
                inventory = provider.api("/api/v1/models",timeout=10)
                if not any(item["id"]==FLM and item.get("downloaded") for item in inventory["data"]):
                    raise ValueError("Exact requested checkpoint is missing")
                result["inventory"] = inventory
                result["before"] = provider.api("/api/v1/health",timeout=10)
            else:
                inventory = provider.api("/api/tags",timeout=10)
                if not any(item["name"]==model for item in inventory["models"]):
                    raise ValueError("Exact requested checkpoint is missing")
                result["before"] = provider.api("/api/ps",timeout=10)
                unload = not any(item["name"]==model for item in result["before"]["models"])
                result["show"] = redact(provider.api("/api/show",{"model":model},timeout=12))
                for key in ("template","parameters","license","modelfile"):
                    result["show"].pop(key,None)
                result["version"] = provider.api("/api/version",timeout=10)
            result["reply"] = provider.query("Look at the image. Call report_color once with the English fill color of the square.",
                                            "report_color",TOOL,"Report the square fill color",
                                            [encoded],max_tokens=260,timeout=140)
            result["active"] = provider.api("/api/v1/health" if flm else "/api/ps",timeout=10)
            result["status"] = "passed" if result["reply"]["color"].lower()=="blue" else "failed"
        except (OSError,ValueError,RuntimeError,KeyError) as exc:
            result["error"] = str(exc)
        finally:
            result["seconds"] = time.monotonic()-started
            if unload:
                try:
                    provider.api("/api/generate",{"model":model,"keep_alive":0},timeout=35)
                except (OSError,RuntimeError) as exc:
                    result["unload_error"] = str(exc)
        put(args.output/f"{label}.json",result)
        print(model,result["status"],result.get("error",""),flush=True)


if __name__=="__main__":
    main()
