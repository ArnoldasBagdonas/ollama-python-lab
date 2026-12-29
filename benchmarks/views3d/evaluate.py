"""Evaluate blind candidates against the frozen host-only photo annotations."""

import argparse
from pathlib import Path
import math
import json
import re
import statistics

import numpy as np
from scipy.optimize import linear_sum_assignment

from views3d.artifacts import digest
from views3d.fitting import measure
from views3d.jobs import put, read
from views3d.schema import Geometry, Observations, Scene
from regression import FIXTURES

ALIASES = {
    "back_top": ("back_top","backrest_top","top_backrest","top_back","crest_top"),
    "back_bottom": ("back_bottom","backrest_bottom","lower_backrest","backrest_base"),
    "frame_front": ("frame_front","front_frame","seat_frame_front","front_rail_top"),
    "seat_rear": ("seat_rear","rear_seat","seat_back"),
    "front_foot": ("front_foot","foot_front","front_leg_base","front_leg_bottom"),
    "front_foot_outer": ("front_foot_outer","outer_front_foot","front_leg_outer_bottom"),
    "front_foot_inner": ("front_foot_inner","inner_front_foot","front_leg_inner_bottom"),
    "rear_foot": ("rear_foot","back_foot","foot_rear","rear_leg_base","rear_leg_bottom"),
    "arm_outer": ("arm_outer","outer_arm","outside_arm","armrest_outer","arm_outer_edge"),
    "arm_inner": ("arm_inner","inner_arm","inside_arm","armrest_inner","arm_inner_edge"),
    "arm_underside": ("arm_underside","underside_arm","arm_bottom","lower_arm","armrest_underside"),
}


def normalize(name):
    name = re.sub(r"(?<=[a-z])(?=[A-Z])","_",name).lower()
    return re.sub(r"[^a-z0-9]+","_",name).strip("_")


def matches_name(candidate, feature):
    ending = feature.rsplit("_",1)[1]
    semantic = feature.rsplit("_",1)[0]
    items = normalize(candidate).split("_")
    directions = {"left":{"left","l"},"right":{"right","r"}}
    if not directions[ending] & set(items):
        return False
    name = "_".join(p for p in items if p not in directions[ending] | {"edge","corner","center","point"})
    return name in ALIASES[semantic]


def match_poses(scene, ref, size):
    source = [item for item in scene.instances if item.image=="img1" and item.roi]
    if not source:
        return {}
    def center(box):
        x,y,a,b = box
        return np.array([(x+a)/2,(y+b)/2])
    refs = list(ref)
    distances = np.array([[np.linalg.norm(center(row.roi)-center(ref[key])) for key in refs] for row in source])
    selected, target = linear_sum_assignment(distances)
    diagonal = math.hypot(*size)
    return {refs[b]:source[a].id for a,b in zip(selected,target) if distances[a,b]/diagonal <= .2}


def held_out_observations(reference):
    rows = []
    for row in reference["landmarks"]:
        side = "left" if row["feature"][-1]=="-" else "right"
        rows.append({"image":"img1","instance":row["instance"],"component":"Reference",
                     "feature":f"{row['feature'][:-1]}_{side}","kind":"point","pixels":[row["used_pixel"]],
                     "confidence":row["weight"],"source":"manual"})
    for row in reference["traces"]:
        side = "left" if row["side"]<0 else "right"
        rows.append({"image":"img1","instance":row["instance"],"component":"Reference",
                     "feature":f"arm_{row['edge']}_{side}","kind":"curve","pixels":row["pixels"],
                     "confidence":row["weight"],"source":"manual"})
    return Observations(items=rows)


def evaluate(path, reference=FIXTURES/"reference-observations.json"):
    attempt = int(path.name)
    summary = read(path/"result.json")
    if not summary["cad_valid"] or not (path/"fit.json").exists():
        return {"attempt":attempt,"independent_pass":False,"reason":"invalid_cad"}
    geometry = Geometry.model_validate(read(path/"geometry.json"))
    scene = Scene.model_validate(read(path/"scene.json"))
    refs = read(reference)
    heldout = held_out_observations(refs)
    mapping = match_poses(scene,refs["crop_bounds_xyxy"],refs["size"])
    features = {}
    for key in dict.fromkeys(row.feature for row in heldout.items):
        options = [name for name in geometry.features if matches_name(name,key)]
        if len(options)==1:
            features[key]=options[0]
    rows = []
    for row in heldout.items:
        candidate = features.get(row.feature)
        rows.append(row.model_copy(update={"instance":mapping.get(row.instance,"UnmatchedInstance"),
                                          "feature":candidate or "UnmatchedFeature",
                                          "component":geometry.features[candidate].component if candidate else "UnmatchedComponent"}))
    result = measure(geometry,scene,Observations(items=rows),{"img1":tuple(refs["size"])},
                     read(path/"fit.json")["parameters"])
    # Minimum semantics for a chair assembly: a seat and a back, front/arm and rear support,
    # four estimated poses, original held-out points and curves, and valid CAD.
    required = (("seat",),("back","backrest"),("arm","armrest","front"),("rear","backleg","rearpost"))
    names = [normalize(name).replace("_","") for name in geometry.components]
    semantic = all(any(any(term in name for term in group) for name in names) for group in required)
    passed = (len(mapping)==4 and semantic and result["coverage"]>=.75 and result["score"]<=.028
              and result["rmse_px"].get("point") is not None and result["rmse_px"].get("curve") is not None)
    return {"attempt":attempt,"independent_pass":passed,"semantic_completeness":semantic,
            "pose_map":mapping,"feature_map":features,**result}


def timing_breakdown(row, location):
    values = {"route":row["route"],"model":row["model"],"run":row["run"],
              "end_to_end_seconds":row.get("seconds"),"load_at_start":row.get("load_at_start"),
              "vision_wall_seconds":0.0,"orchestration_model_wall_seconds":0.0,
              "cpu_fit_seconds":0.0,"cpu_cad_seconds":0.0,"cpu_render_seconds":0.0,
              "model_load_seconds_ollama":0.0,"model_load_seconds_lemonade":0.0,
              "vision_image_base64_bytes":0,"prompt_tokens":0,"generation_tokens":0}
    values["vision_serialization_seconds"] = 0.0
    values["orchestration_serialization_seconds"] = 0.0
    calls = location/"calls.jsonl"
    if calls.exists():
        for line in calls.read_text().splitlines():
            item = json.loads(line)
            if item.get("event")!="provider_response":
                continue
            response = item["reply"]
            if item["tool"] in {"record_image","record_crop"}:
                values["vision_wall_seconds"] += item["seconds"]
                values["vision_image_base64_bytes"] += item.get("image_bytes",0)
                values["vision_serialization_seconds"] += item.get("local_serialization_seconds",0)
            else:
                values["orchestration_model_wall_seconds"] += item["seconds"]
                values["orchestration_serialization_seconds"] += item.get("local_serialization_seconds",0)
            if item["model"].endswith("-FLM"):
                usage = response.get("usage") or {}
                values["model_load_seconds_lemonade"] += usage.get("load_duration") or 0
                values["prompt_tokens"] += usage.get("prompt_tokens") or 0
                values["generation_tokens"] += usage.get("completion_tokens") or 0
            else:
                values["model_load_seconds_ollama"] += (response.get("load_duration") or 0)*1e-9
                values["prompt_tokens"] += response.get("prompt_eval_count") or 0
                values["generation_tokens"] += response.get("eval_count") or 0
        values["provider_calls_observed"] = True
    else:
        values["provider_calls_observed"] = False
    for attempt in row.get("controller",{}).get("history",[]):
        for stage,seconds in attempt.get("stage_seconds",{}).items():
            values[f"cpu_{stage}_seconds"] += seconds
    values["wire_transfer_seconds"] = None
    return values


def compare_routes(groups, min_repeats, min_success, material_latency=.10, material_quality=.05):
    by_route = {(r["route"],r["model"]):r for r in groups}
    comparisons = []
    for model in dict.fromkeys(r["model"] for r in groups if r["route"]=="gpu"):
        gpu = by_route["gpu",model]
        hybrid = by_route.get(("hybrid",model))
        item = {"model":model,"comparable":False}
        if hybrid and all(r["runs"]>=min_repeats and r["success_rate"]>=min_success and
                          r["median_seconds"] is not None and r["median_score"] is not None for r in (gpu,hybrid)):
            speed = (gpu["median_seconds"]-hybrid["median_seconds"])/max(gpu["median_seconds"],1e-12)
            quality = (gpu["median_score"]-hybrid["median_score"])/max(gpu["median_score"],1e-12)
            item.update(comparable=True,relative_speed_gain=speed,relative_quality_gain=quality,
                        material=((speed>=material_latency and quality>=-material_quality) or
                                  (quality>=material_quality and speed>=-material_latency)))
        comparisons.append(item)
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--reference",type=Path,default=FIXTURES/"reference-observations.json")
    parser.add_argument("--quality-tolerance",type=float,default=.05)
    parser.add_argument("--min-success",type=float,default=2/3)
    parser.add_argument("--min-repeats",type=int,default=3)
    parser.add_argument("--material-latency",type=float,default=.10)
    parser.add_argument("--material-quality",type=float,default=.05)
    args = parser.parse_args()
    chosen = []
    timings = []
    totals = {}
    for file in sorted(args.output.glob("*/result.json")):
        row = read(file)
        timings.append(timing_breakdown(row,file.parent))
        root = file.parent/"jobs"/row.get("job","missing")/"attempts"
        expected = read(args.reference).get("registration",{}).get("target_image_sha256")
        if expected and row.get("input_sha256") not in {expected,None}:
            raise ValueError(f"Reference image digest differs from the trial input in {file.parent}")
        results = [evaluate(attempt,args.reference) for attempt in sorted(root.glob("[0-9][0-9][0-9]"))]
        best = row.get("controller",{}).get("best_attempt")
        selected = next((r for r in results if r["attempt"]==best),{})
        item = {key:row.get(key) for key in ("route","model","run","status","seconds","load_at_start")}
        item.update(independent_pass=selected.get("independent_pass",False),score=selected.get("score"),
                    coverage=selected.get("coverage"),run_path=str(file.parent))
        totals.setdefault((row["route"],row["model"]),[]).append(item)
        chosen.append(item)
        if results:
            put(file.parent/"independent-evaluation.json",results)
    groups = []
    for (route,model),rows in totals.items():
        valid = [r for r in rows if r["independent_pass"]]
        groups.append({"route":route,"model":model,"runs":len(rows),"valid":len(valid),
                       "success_rate":len(valid)/len(rows),
                       "median_score":statistics.median(r["score"] for r in valid) if valid else None,
                       "median_seconds":statistics.median(r["seconds"] for r in valid) if valid else None,
                       "median_cold_seconds":statistics.median([r["seconds"] for r in valid if r["load_at_start"]=="cold"]) if
                           any(r["load_at_start"]=="cold" for r in valid) else None,
                       "median_resident_seconds":statistics.median([r["seconds"] for r in valid if r["load_at_start"]=="resident"]) if
                           any(r["load_at_start"]=="resident" for r in valid) else None})
    eligible = [r for r in groups if r["runs"]>=args.min_repeats and r["valid"] and r["success_rate"]>=args.min_success]
    best = min((r["median_score"] for r in eligible),default=None)
    comparable = [r for r in eligible if r["median_score"]<=best*(1+args.quality_tolerance)]
    winner = min(comparable,key=lambda r:r["median_seconds"],default=None)
    comparisons = compare_routes(groups,args.min_repeats,args.min_success,args.material_latency,args.material_quality)
    put(args.output/"independent-evaluation.json",{"runs":chosen,"aggregate":groups,"winner":winner,
                                                "hybrid_comparisons":comparisons,
                                                "fixed_source_sha256":digest(args.reference),
                                                "criteria":{"coverage_min":.75,"score_max":.028,"min_repeats":args.min_repeats,
                                                            "quality_tolerance":args.quality_tolerance,"min_success":args.min_success,
                                                            "material_latency":args.material_latency,
                                                            "material_quality":args.material_quality}})
    put(args.output/"timing-breakdown.json",timings)
    print("Winner:",winner)


if __name__=="__main__":
    main()
