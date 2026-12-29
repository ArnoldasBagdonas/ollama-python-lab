"""Benchmark the fitter separately on a verified armchair design and known observations."""

import argparse
from collections import defaultdict
import math
from pathlib import Path
import shutil

from evaluate import held_out_observations
from views3d.artifacts import digest, export
from views3d.fitting import measure
from views3d.geometry import derived_values
from views3d.initialization import seed_ground_scene
from views3d.jobs import JobStore, put, read
from views3d.schema import FitOptions, Geometry, Observations, Parameter, Policy
from views3d.contract import GroundInstance


def freeze(model, values):
    return model.model_copy(update={"parameters":{
        name:Parameter(initial=values[name],lower=values[name],upper=values[name]) for name in model.parameters}})


def split_observations(reference, geometry):
    groups = defaultdict(list)
    for row in held_out_observations(reference).items:
        groups[row.instance,row.kind].append(row.model_copy(update={"component":geometry.features[row.feature].component}))
    training,check = [],[]
    for _,rows in sorted(groups.items()):
        ordered = sorted(rows,key=lambda row:row.feature)
        if len(ordered)>2:
            check.append(ordered.pop(len(ordered)//2))
        training.extend(ordered)
    return Observations(items=training),Observations(items=check)


def seed_scene(reference):
    regions = reference["crop_bounds_xyxy"]
    centers = {key:((a+c)/2,(b+d)/2) for key,(a,b,c,d) in regions.items()}
    cx,cy = (sum(axis)/len(centers) for axis in zip(*centers.values()))
    seeds = [GroundInstance(id=key,roi=tuple(round(v) for v in bounds),
                            yaw=math.atan2(x-cx,(y-cy)/.65),description="Initial inward orientation")
             for (key,bounds),(x,y) in zip(regions.items(),centers.values())]
    return seed_ground_scene(seeds,tuple(reference["size"]),600)


def outcome_summary(result):
    return {"score":result["score"],"rmse_px":{key:result["rmse_px"].get(key) for key in ("point","curve")},
            "samples":result["samples"],"coverage":result["coverage"]}


def run_case(store, photo, geometry, scene, training, check, size, label):
    initial = derived_values(geometry,{key:value.initial for key,value in (geometry.parameters|scene.parameters).items()})
    before = measure(geometry,scene,check,{"img1":size},initial)
    job = store.create([str(photo)],"repeated",label,Policy(max_attempts=1,timeout=240))["job"]
    store.configure(job,geometry=geometry,scene=scene,observations=training)
    store.start(job,FitOptions(starts=4,evaluations=220),fixed=check)
    status = store.wait(job)
    attempt = store.root(job)/"attempts/000"
    fitted = read(attempt/"fit.json")
    after = measure(geometry,scene,check,{"img1":size},fitted["parameters"])
    native = read(attempt/"cad/cad_report.json")
    record = {"case":label,"free_geometry":[key for key,v in geometry.parameters.items() if v.lower<v.upper],
              "free_scene":[key for key,v in scene.parameters.items() if v.lower<v.upper],
              "held_out_before":outcome_summary(before),"held_out_after":outcome_summary(after),
              "fit_seconds":status["history"][0]["stage_seconds"]["fit"],
              "native_cad_valid":native["valid"],"solid_count":native.get("solid_count"),
              "fitted_dimensions":{key:fitted["parameters"][key] for key in geometry.parameters},
              "input_geometry_dimensions":{key:value.initial for key,value in geometry.parameters.items()},
              "evidence":export(store,job,evidence_only=True)}
    return record,fitted["parameters"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--known-attempt",type=Path,required=True,help="Verified historical-template fit and its geometry revision.")
    parser.add_argument("--image",type=Path,required=True)
    parser.add_argument("--reference",type=Path,required=True,help="Trusted 2D annotations for this controlled test only.")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    photo = (args.output/args.image.name).resolve()
    shutil.copyfile(args.image,photo)
    reference = read(args.reference)
    if reference.get("registration",{}).get("target_image_sha256") not in {None,digest(photo)}:
        raise ValueError("The controlled observations were prepared for a different image")
    template = Geometry.model_validate(read(args.known_attempt/"geometry.json"))
    accurate = read(args.known_attempt/"fit.json")["parameters"]
    locked = freeze(template,accurate)
    training,check = split_observations(reference,locked)
    put(args.output/"control-training.json",training.model_dump(mode="json"))
    put(args.output/"control-holdout.json",check.model_dump(mode="json"))
    seed = seed_scene(reference)
    store = JobStore(args.output/"jobs",args.output)
    camera_case,fit_parameters = run_case(store,photo,locked,seed,training,check,tuple(reference["size"]),"Known shape / camera and poses only")

    parameters = dict(locked.parameters)
    for name,factor in {"seat_depth":1.10,"seat_height":.92,"arm_peak_z":1.07}.items():
        value = accurate[name]
        parameters[name] = Parameter(initial=value*factor,lower=value*.86,upper=value*1.14,prior_sigma=value*.09)
    selective_shape = locked.model_copy(update={"parameters":parameters})
    locked_scene = freeze(seed,fit_parameters).model_copy(update={"starts":[]})
    shape_case,_ = run_case(store,photo,selective_shape,locked_scene,training,check,tuple(reference["size"]),
                           "Fixed camera and poses / three perturbed shape dimensions")
    put(args.output/"optimizer-control.json",{"source_geometry":str(args.known_attempt),"image_sha256":digest(photo),
        "observations":"Trusted same-image annotations. Held-out observations are excluded from the optimizer residuals.",
        "cases":[camera_case,shape_case]})
    for case in (camera_case,shape_case):
        print(case["case"],case["held_out_before"],"->",case["held_out_after"],"CAD valid:",case["native_cad_valid"],flush=True)


if __name__=="__main__":
    main()
