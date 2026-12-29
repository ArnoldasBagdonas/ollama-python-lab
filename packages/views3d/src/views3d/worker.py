"""Run a frozen attempt with a subprocess watchdog and an atomic commit."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

from .cad import build
from .feedback import decision
from .fitting import fit, measure
from .jobs import JobStore, lock, put, read, tree_bytes, MAX_JOB_BYTES
from .render import render
from .schema import FitOptions, Geometry, Observations, Policy, Scene


def run_attempt(directory, staging):
    active = read(directory/"active.json")
    job = read(directory/"job.json")
    sizes = {i["id"]: (i["width"],i["height"]) for i in job["images"]}
    sources = {i["id"]: directory/i["normalized"] for i in job["images"]}
    geometry = Geometry.model_validate(read(staging/"geometry.json"))
    scene = Scene.model_validate(read(staging/"scene.json"))
    observations = Observations.model_validate(read(staging/"observations.json"))
    fixed = Observations.model_validate(read(directory/"fixed_observations.json"))
    options = FitOptions.model_validate(active["options"])
    result = {"valid": False, "cad_valid": False, "score": None, "stage_seconds": {}}
    started = time.monotonic()
    try:
        fitted = fit(geometry,scene,observations,sizes,options)
        put(staging/"fit.json", fitted)
        result["stage_seconds"]["fit"] = time.monotonic()-started
        result["fit_converged"] = fitted["success"]
        started = time.monotonic()
        metrics = measure(geometry,scene,fixed,sizes,fitted["parameters"])
        put(staging/"fixed_metrics.json",metrics)
        result.update(score=metrics["score"], coverage=metrics["coverage"], rmse_px=metrics["rmse_px"],
                      fit_rmse_px=fitted["metrics"]["rmse_px"])
        cad = build(geometry,fitted["parameters"],staging/"cad")
        result["stage_seconds"]["cad"] = time.monotonic()-started
        result["cad_valid"] = cad["valid"]
        result["solid_count"] = cad.get("solid_count")
        if cad["valid"]:
            started = time.monotonic()
            render(read(staging/"cad"/"mesh.json"),scene,fitted["parameters"],sources,fitted["metrics"],
                   staging/"renders",front_axis=geometry.front_axis)
            result["stage_seconds"]["render"] = time.monotonic()-started
            result["valid"] = metrics["coverage"] == 1 and fitted["metrics"]["coverage"] == 1
            if not result["valid"]:
                result["error"] = "One or more visible features lack valid projections"
        else:
            result["error"] = cad.get("error","CAD validation failed; see cad/cad_report.json")
    except Exception as exc:
        traceback.print_exc()
        result["error"] = str(exc)
    put(staging/"outcome.json",result)


def supervise(directory):
    active = read(directory/"active.json")
    job = read(directory/"job.json")
    policy = Policy.model_validate(job["policy"])
    staging = directory/f".running-{active['index']:03}"
    outcome = {"valid": False, "cad_valid": False, "score": None}
    staging.mkdir()
    try:
        for kind, name in active["revisions"].items():
            put(staging/f"{kind}.json",read(directory/"revisions"/name))
        put(staging/"fit_options.json",active["options"])
        with (staging/"run.log").open("w") as log:
            process = subprocess.Popen([sys.executable,"-m","views3d.worker",str(directory),str(staging)],
                                       start_new_session=True, stdout=log, stderr=log,
                                       env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
            while process.poll() is None:
                if (directory/"cancel").exists():
                    outcome["error"] = "cancelled"
                elif JobStore.elapsed(job) >= policy.timeout:
                    outcome["error"] = "timeout"
                elif tree_bytes(directory) > MAX_JOB_BYTES:
                    outcome["error"] = "job_storage_limit"
                if "error" in outcome:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    break
                time.sleep(.4)
            if "error" not in outcome:
                if (staging/"outcome.json").is_file() and not process.returncode:
                    outcome = read(staging/"outcome.json")
                else:
                    outcome["error"] = f"Worker exited with code {process.returncode}"
    except Exception as exc:
        outcome["error"] = str(exc)
        traceback.print_exc()
    finally:
        with lock(directory/".lock"):
            history = JobStore.history(directory)
            outcome.update(attempt=active["index"], seconds=time.time()-active["started"],
                           revisions=active["revisions"])
            status = decision(history+[outcome],policy,JobStore.elapsed(job),(directory/"cancel").exists())
            put(staging/"result.json",outcome | status)
            staging.rename(directory/"attempts"/f"{active['index']:03}")
            (directory/"active.json").unlink()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        supervise(Path(sys.argv[1]))
    else:
        run_attempt(Path(sys.argv[1]), Path(sys.argv[2]))
