"""Command line access to the same job engine."""

import argparse
import json
import os
from pathlib import Path

from .artifacts import replay
from .contract import TOOLS, dispatch
from .jobs import JobStore, read


def main():
    parser = argparse.ArgumentParser(prog="views3d",description=__doc__)
    parser.add_argument("--workspace",default=os.environ.get("VIEWS3D_WORKSPACE",os.getcwd()))
    parser.add_argument("--state",default=os.environ.get("VIEWS3D_STATE"))
    commands = parser.add_subparsers(dest="command",required=True)
    job = commands.add_parser("job")
    jobs = job.add_subparsers(dest="job_command",required=True)
    create = jobs.add_parser("create")
    create.add_argument("--images",nargs="+",required=True)
    create.add_argument("--mode",choices=("auto","repeated","multi_view","single_view"),default="auto")
    create.add_argument("--description",default="")
    create.add_argument("--policy",type=Path)
    mapping = {"status":"job_status","cancel":"cancel_job","inspect":"inspect_images","fit":"fit_geometry",
               "build":"build_cad","validate":"validate","render":"render_comparison","export":"export",
               "configure":"configure"}
    for command in mapping:
        child = commands.add_parser(command)
        child.add_argument("--job",required=True)
        if command in {"fit","configure"}:
            child.add_argument("--input",type=Path,required=command=="configure")
        if command == "fit":
            child.add_argument("--wait",action="store_true")
        if command in {"build","validate","render"}:
            child.add_argument("--attempt",type=int)
        if command == "export":
            child.add_argument("--evidence-only",action="store_true")
    raw = commands.add_parser("call",help="Call any typed tool from a JSON request file.")
    raw.add_argument("tool",choices=TOOLS)
    raw.add_argument("request",type=Path)
    schema = commands.add_parser("schema")
    schema.add_argument("tool",choices=TOOLS,nargs="?")
    frozen = commands.add_parser("replay")
    frozen.add_argument("directory",type=Path)
    frozen.add_argument("--output",required=True,type=Path)
    frozen.add_argument("--attempt",type=int)
    args = parser.parse_args()
    command = args.command
    try:
        if command == "replay":
            result = replay(args.directory,args.output,args.attempt)
        elif command == "schema":
            items = [args.tool] if args.tool else TOOLS
            result = {f"views3d_{name}":{"description":TOOLS[name][1],"input":TOOLS[name][0].model_json_schema()}
                      for name in items}
        else:
            workspace = Path(args.workspace).absolute()
            store = JobStore(args.state or workspace/".views3d",workspace)
            if command == "job":
                params = {"paths":args.images,"mode":args.mode,"description":args.description}
                if args.policy:
                    params["policy"] = read(args.policy)
                result = dispatch(store,"create_job",params)
            elif command == "call":
                result = dispatch(store,args.tool,read(args.request))
            else:
                params = {"job":args.job}
                if command == "configure":
                    params.update(read(args.input))
                if command == "fit" and args.input:
                    params["options"] = read(args.input)
                if command in {"build","validate","render"} and args.attempt is not None:
                    params["attempt"] = args.attempt
                if command == "export":
                    params["evidence_only"] = args.evidence_only
                result = dispatch(store,mapping[command],params)
                if command == "fit" and args.wait:
                    result = store.wait(args.job)
    except (ValueError,OSError,RuntimeError) as exc:
        parser.exit(2,f"views3d: {exc}\n")
    print(json.dumps(result,indent=2,allow_nan=False))
    if command == "replay" and not result["valid"]:
        parser.exit(1)
