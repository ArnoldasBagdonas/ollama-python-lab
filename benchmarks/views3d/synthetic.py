"""Controlled multi-view test generated from independent real CAD geometry."""

import argparse
import json
from pathlib import Path

import numpy as np

from views3d.artifacts import export
from views3d.cad import build
from views3d.cameras import project
from views3d.fitting import measure
from views3d.geometry import feature_points, transform
from views3d.jobs import JobStore, put, read
from views3d.render import raster
from views3d.schema import Camera, Geometry, Instance, Observations, Policy, Rigidity, Scene

SIZE = (700,550)


def bracket():
    return Geometry.model_validate({
        "parameters":{
            "width":{"initial":160,"lower":160,"upper":160},
            "depth":{"initial":74,"lower":58,"upper":115},
            "plate":{"initial":22,"lower":12,"upper":45},
            "boss_radius":{"initial":23,"lower":15,"upper":36},
            "boss_height":{"initial":43,"lower":28,"upper":80}},
        "scale":{"parameter":"width","kind":"measured","note":"Base width measured as 160 mm"},
        "front_axis":"negative_y",
        "frame":"X right and Y across depth, origin at lower front left of the plate, Z up",
        "nodes":{
            "plate":{"op":"box","size":["width","depth","plate"]},
            "boss":{"op":"cylinder","radius":"boss_radius","height":"boss_height","origin":["width/2","depth/2","plate"]}},
        "components":{"MountingPlate":"plate","RoundBoss":"boss"},
        "expected_contacts":[["MountingPlate","RoundBoss"]],
        "features":{
            "front_left":{"component":"MountingPlate","point":[0,0,"plate"]},
            "front_right":{"component":"MountingPlate","point":["width",0,"plate"]},
            "rear_left":{"component":"MountingPlate","point":[0,"depth","plate"]},
            "rear_right":{"component":"MountingPlate","point":["width","depth","plate"]},
            "low_left":{"component":"MountingPlate","point":[0,0,0]},
            "boss_left":{"component":"RoundBoss","point":["width/2-boss_radius","depth/2","plate+boss_height"]},
            "boss_right":{"component":"RoundBoss","point":["width/2+boss_radius","depth/2","plate+boss_height"]},
            "boss_front":{"component":"RoundBoss","point":["width/2","depth/2-boss_radius","plate+boss_height"]},
            "boss_back":{"component":"RoundBoss","point":["width/2","depth/2+boss_radius","plate+boss_height"]}},
    })


def camera(yaw,elevation,projection):
    center = np.array([80,45,20])
    direction = np.array([-np.sin(yaw)*np.cos(elevation),np.cos(yaw)*np.cos(elevation),-np.sin(elevation)])
    return Camera(projection=projection,position=tuple(center-390*direction),yaw=yaw,elevation=elevation,
                  focal=960 if projection=="perspective" else 2.95)


def run(target):
    target.mkdir(parents=True,exist_ok=True)
    truth = {"width":160,"depth":94,"plate":32,"boss_radius":30,"boss_height":61}
    geometry = bracket()
    truth_report = build(geometry,truth,target/"truth_cad")
    if not truth_report["valid"]:
        raise RuntimeError(f"Synthetic source is invalid: {truth_report}")
    meshes = read(target/"truth_cad"/"mesh.json")
    cameras = {"img1":camera(-.58,.51,"perspective"),"img2":camera(.84,.60,"orthographic"),
               "img3":camera(1.63,.40,"perspective")}
    true_poses = {"img1":Rigidity(),"img2":Rigidity(translation=(13,-7,0),angles=(0,0,-.17)), "img3":Rigidity()}
    estimated = {"img1":true_poses["img1"],
                 "img2":Rigidity(translation=("tx","ty",0),angles=(0,0,"angle")), "img3":true_poses["img3"]}
    observations = []
    rng = np.random.default_rng(16)
    pictures = {}
    for image_id, calibrated in cameras.items():
        parts = []
        for mesh in meshes:
            vertices = transform(np.asarray(mesh["vertices"]),true_poses[image_id],{})
            xy,z = project(vertices,calibrated,SIZE,{})
            parts.append((vertices,xy,z,np.asarray(mesh["faces"])))
        image = raster(parts,SIZE,calibrated.projection=="perspective")[0]
        if image_id=="img2":
            array = np.asarray(image).astype(float)+rng.normal(0,1.3,(*image.size[::-1],3))
            from PIL import Image
            image = Image.fromarray(np.uint8(np.clip(array,0,255)))
        path = target/f"{image_id}.png"
        image.save(path)
        pictures[image_id] = path
        for name,feature in geometry.features.items():
            if image_id in {"img2","img3"} and name in {"rear_left","low_left"}:
                continue
            vertices = transform(feature_points(feature,truth),true_poses[image_id],{})
            uv,_ = project(vertices,calibrated,SIZE,{})
            if image_id=="img2":
                uv += rng.normal(0,.15,uv.shape)
            observations.append(dict(image=image_id,instance="part",feature=name,component=feature.component,
                                     kind="point",pixels=uv.tolist(),source="synthetic_projection",
                                     note="Controlled CAD correspondence; image 2 has noise and missing annotations."))
    store = JobStore(target/"jobs",target)
    job = store.create([str(pictures[i]) for i in ("img1","img2")],"multi_view",
                       "Independent calibrated views of a mounting plate and separate cylindrical boss.",
                       Policy(max_attempts=1))["job"]
    scene = Scene(cameras={i:cameras[i] for i in ("img1","img2")},
                  instances=[Instance(id="part",image=i,pose=estimated[i]) for i in ("img1","img2")],
                  parameters={"tx":{"initial":0,"lower":-30,"upper":30},
                              "ty":{"initial":0,"lower":-30,"upper":30},
                              "angle":{"initial":0,"lower":-.4,"upper":.4}},
                  assumptions=["Measured camera positions/angles/intrinsics. First pose fixed at model origin."])
    store.configure(job,geometry=geometry,scene=scene,observations=Observations(
        items=[row for row in observations if row["image"]!="img3"]))
    store.start(job)
    status = store.wait(job)
    frozen = store.root(job)
    fit_path = frozen/"attempts"/"000"/"fit.json"
    if not fit_path.is_file():
        raise RuntimeError(status)
    result = read(fit_path)
    params = result["parameters"]
    errors = {key:abs(params[key]-value) for key,value in truth.items()}
    pose_errors = {key:abs(params[key]-value) for key,value in (("tx",13),("ty",-7),("angle",-.17))}
    held_out = measure(geometry,Scene(cameras={"img3":cameras["img3"]},
                        instances=[Instance(id="part",image="img3")]),
                        Observations(items=[row for row in observations if row["image"]=="img3"]),{"img3":SIZE},params)
    passed = (status["best_attempt"]==0 and max(errors.values())<.6 and max(pose_errors.values())<.6
              and held_out["rmse_px"]["point"]<.8 and result["rank"]==result["unknowns"])
    record = {"passed":passed,"truth_mm":truth,"absolute_errors_mm":errors,"pose_errors_mm_or_rad":pose_errors,
              "held_out_rmse_px":held_out["rmse_px"],"observability_rank":result["rank"],"status":status,
              "evidence":export(store,job,evidence_only=True)}
    put(target/"synthetic-result.json",record)
    put(target/"heldout-evaluation.json",held_out)
    print(json.dumps(record,indent=2))
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args().output.resolve())
