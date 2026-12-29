"""Supplementary six-solid regression on the supplied generated chair photo."""

import argparse
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from views3d.artifacts import export
from views3d.cameras import project
from views3d.jobs import JobStore, put, read
from views3d.render import raster
from views3d.schema import FitOptions, Geometry, Observations, Policy, Scene
from regression import FIXTURES, bounds


def run(target):
    target.mkdir(parents=True,exist_ok=True)
    source = target/"straight-chair.png"
    shutil.copyfile(FIXTURES/source.name,source)
    ann = read(FIXTURES/"straight-chair-observations.json")
    config = read(FIXTURES/"straight-chair-config.json")
    width,height = ann["image_size"]
    keys = ("depth","seat_height","height","leg","thickness","inset","back_height","back_thickness","gap",
            "azimuth","elevation","roll","zoom","cx","cy","persp")
    minima = (320,330,650,23,12,0,65,12,0,-1.35,.03,-.20,.2,0,0,.000002)
    maxima = (650,600,1100,85,80,65,330,65,100,1.35,.8,.20,3,width,height,.0012)
    sigmas = [n/1.5 for n in (100,100,150,20,20,20,70,20,20)]
    initial = config["initial_parameters"]
    params = {name:bounds(initial[i],minima[i],maxima[i],sigmas[i] if i<9 else None)
              for i,name in enumerate(keys)}
    derived = {"x0":"-width/2+inset","x1":"width/2-inset","yf":"-depth/2+inset",
               "yr":"depth/2-inset","seat_bottom":"seat_height-thickness"}
    boxes = {"seat":("-width/2","width/2","-depth/2","depth/2","seat_bottom","seat_height"),
             "front_left":("x0","x0+leg","yf","yf+leg",0,"seat_bottom"),
             "front_right":("x1-leg","x1","yf","yf+leg",0,"seat_bottom"),
             "rear_left":("x0","x0+leg","yr-leg","yr",0,"height"),
             "rear_right":("x1-leg","x1","yr-leg","yr",0,"height"),
             "back":("x0+leg","x1-leg","yr-leg","yr-leg+back_thickness","height-gap-back_height","height-gap")}
    nodes = {}
    for key,cell in boxes.items():
        nodes["raw_"+key] = {"op":"box","origin":list(cell[::2]),
                            "size":[f"({hi})-({lo})" for lo,hi in zip(cell[::2],cell[1::2])]}
    nodes["seat_left_notch"] = {"op":"subtract","left":"raw_seat","right":"raw_rear_left"}
    nodes["seat_final"] = {"op":"subtract","left":"seat_left_notch","right":"raw_rear_right"}
    features = {}
    observations = []
    for row in ann["landmarks"]:
        key, bits = row["ref"].split(":")
        label = f"{key}_{bits}"
        features[label] = {"component":key,"point":[boxes[key][2*i+int(bit)] for i,bit in enumerate(bits)]}
        observations.append({"image":"img1","instance":"Chair","component":key,"feature":label,"kind":"point",
                             "pixels":[row["used_pixel"]],"confidence":row.get("weight",1),"source":"manual",
                             "note":"Supplied landmark with local Harris refinement as recorded in original fixture."})
    geometry = Geometry.model_validate({"parameters":{k:params[k] for k in keys[:9]}|{"width":bounds(450,450,450)},
        "derived":derived,"scale":{"parameter":"width","kind":"assumed","note":"450 mm assumed seat width"},
        "front_axis":"negative_y",
        "frame":"X right, Y rear, Z up","nodes":nodes,
        "components":{k:"raw_"+k if k!="seat" else "seat_final" for k in boxes},"features":features})
    scene = Scene.model_validate({"parameters":{k:params[k] for k in keys[9:]},
        "starts":[{"persp":.00004},{"persp":.0005}],
        "instances":[{"image":"img1","id":"Chair"}],"cameras":{"img1":{
            "projection":"perspective","position":["sin(azimuth)*cos(elevation)/persp",
                                                   "-cos(azimuth)*cos(elevation)/persp","400+sin(elevation)/persp"],
            "yaw":"azimuth","elevation":"elevation","roll":"roll","focal":"zoom/persp","center":["cx","cy"]}}})
    store = JobStore(target/"jobs",target)
    job = store.create([str(source)],"single_view","Generated clean source chair, supplementary test",
                       Policy(max_attempts=1,timeout=300))["job"]
    store.configure(job,geometry=geometry,scene=scene,observations=Observations(items=observations))
    store.start(job,FitOptions(starts=3,evaluations=300,loss_scale_px=4))
    state = store.wait(job)
    existing = store.root(job)/"attempts"/"000"
    iou = None
    if state["best_attempt"] is not None:
        fit = read(existing/"fit.json")
        meshes = read(existing/"cad"/"mesh.json")
        parts = []
        for mesh in meshes:
            vertices = np.asarray(mesh["vertices"])
            xy,z = project(vertices,scene.cameras["img1"],(width,height),fit["parameters"])
            parts.append((vertices,xy,z,np.asarray(mesh["faces"])))
        _,mask = raster(parts,(width,height),True)
        ground = np.asarray(Image.open(FIXTURES/"straight-chair-mask.png").convert("L"))>0
        iou = float((mask & ground).sum()/(mask|ground).sum())
        Image.fromarray(mask).save(target/"rendered-mask.png")
    row = state["history"][-1]
    passed = row["valid"] and row["solid_count"]==6 and row["fit_rmse_px"]["point"]<=12 and iou>=.88
    result = {"passed":passed,"state":state,"silhouette_iou":iou,"evidence":export(store,job,evidence_only=True)}
    put(target/"straight-chair-result.json",result)
    print(json.dumps(result,indent=2))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args().output.resolve())
