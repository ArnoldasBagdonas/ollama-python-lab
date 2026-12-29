"""Build native CAD from photo-edge-refined estimates of a model trial."""

import argparse
from pathlib import Path
import shutil
import time

import numpy as np
from PIL import Image

from views3d.artifacts import digest, export
from views3d.jobs import JobStore, put, read
from views3d.photo_edges import fit_wood_photo_edges
from views3d.schema import FitOptions, Geometry, Observations, Policy, Scene


def freeze(model, values):
    parameters = {name:parameter.model_copy(update={"initial":values[name],"lower":values[name],"upper":values[name]})
                  for name,parameter in model.parameters.items()}
    return model.model_copy(update={"parameters":parameters})


def refine_trial(trial, destination):
    source = read(trial/"result.json")
    result = {key:source[key] for key in ("route","model","run","seed","input_sha256","input_filename") if key in source}
    result.update(source_trial=str(trial),protocol="photo-edge refinement of model-authored seating",status="failed")
    output = destination/trial.name
    output.mkdir(parents=True,exist_ok=True)
    if "job" not in source:
        result["error"] = "The route did not create an image job"
        put(output/"result.json",result)
        return result
    started = time.monotonic()
    destination_job = None
    try:
        attempt = trial/"jobs"/source["job"]/"attempts/000"
        geometry = Geometry.model_validate(read(attempt/"geometry.json"))
        scene = Scene.model_validate(read(attempt/"scene.json"))
        observations = Observations.model_validate(read(attempt/"observations.json"))
        photo = trial/"input"/source["input_filename"]
        if digest(photo)!=source["input_sha256"]:
            raise ValueError("The source photograph does not match the recorded input digest")
        with Image.open(photo) as image:
            pixels = np.asarray(image.convert("RGB"))
        proposals = []
        for item in source.get("controller",{}).get("history",[]):
            number = item["attempt"]
            fit_path = attempt.parent/f"{number:03}"/"fit.json"
            if item.get("cad_valid") and fit_path.is_file():
                proposals.append((f"landmark_fit_{number+1}",read(fit_path)["parameters"]))
        refined,foreground = fit_wood_photo_edges(geometry,scene,pixels,proposals=proposals)
        values = refined["parameters"]
        result["photo_edge_fit"] = refined
        photo_copy = output/photo.name
        shutil.copyfile(photo,photo_copy)
        store = JobStore(output/"jobs",output)
        job = store.create([str(photo_copy.resolve())],"repeated","Native rebuild after automatic photo-edge refinement",
                           Policy(max_attempts=1,timeout=240))["job"]
        destination_job = job
        put(store.root(job)/"photo_edge_fit.json",refined)
        Image.fromarray(np.uint8(foreground)*255).save(store.root(job)/"photo_foreground_mask.png")
        store.configure(job,geometry=freeze(geometry,values),scene=freeze(scene,values),observations=observations)
        store.start(job,FitOptions(starts=1,evaluations=10))
        state = store.wait(job)
        result.update(controller=state,job=job,stop_reason=state["stop_reason"])
        selected = state["best_attempt"]
        if selected is not None:
            result.update(status="valid_cad",solid_count=state["history"][selected]["solid_count"])
        result["evidence"] = export(store,job,evidence_only=True)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        result["error"] = str(exc)
        if destination_job:
            result["job"] = destination_job
    result["seconds"] = time.monotonic()-started
    put(output/"result.json",result)
    print(trial.name,result["status"],result.get("error",""),flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials",type=Path,required=True,help="Directory containing completed local model trials.")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--resume",action="store_true",help="Skip trials that already have a result in the refinement directory.")
    parser.add_argument("--wait-routes",type=int,default=0,help="Process trials as they finish until this many routes are recorded.")
    parser.add_argument("--wait-timeout",type=int,default=5400,help="Maximum wait for an in-progress matrix in seconds.")
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    completed = {}
    deadline = time.monotonic()+args.wait_timeout
    while True:
        for path in sorted(args.trials.glob("*/result.json")):
            name = path.parent.name
            if name in completed:
                continue
            target = args.output/name/"result.json"
            completed[name] = read(target) if args.resume and target.exists() else refine_trial(path.parent,args.output)
            put(args.output/"matrix.json",{"runs":list(completed.values())})
        if len(completed)>=args.wait_routes:
            put(args.output/"matrix.json",{"runs":list(completed.values())})
            break
        if time.monotonic()>=deadline:
            raise TimeoutError(f"Refined {len(completed)} of {args.wait_routes} expected routes")
        time.sleep(8)


if __name__=="__main__":
    main()
