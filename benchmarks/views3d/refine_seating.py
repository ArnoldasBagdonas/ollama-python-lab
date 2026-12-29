"""Refit a recorded seating candidate after reconciling visual side labels."""

import argparse
import math
from pathlib import Path
import shutil

import numpy as np
from scipy.optimize import least_squares

from views3d.artifacts import export
from views3d.cameras import project
from views3d.fitting import closest
from views3d.geometry import derived_values, feature_points, transform
from views3d.jobs import JobStore, put, read
from views3d.schema import FitOptions, Geometry, Observations, Policy, Scene


def inward_scene(scene):
    parameters = dict(scene.parameters)
    for instance in scene.instances:
        yaw = instance.pose.angles[2]
        original = parameters[yaw]
        parameters[yaw] = original.model_copy(update={
            "lower":original.initial-.68,"upper":original.initial+.68,"prior_sigma":.24,
        })
    starts = [{"scene_elevation":.83},{"scene_elevation":.53}]
    return scene.model_copy(update={"parameters":parameters,"starts":starts})


def calibrate_boxes(geometry, scene, size):
    """Seed camera and poses using only the detected silhouettes' rectangles."""
    prior = dict(scene.parameters)
    keys = list(prior)
    start = np.array([prior[key].initial for key in keys])
    spread = np.array([prior[key].prior_sigma or 1 for key in keys])
    lower = [prior[key].lower for key in keys]
    upper = [prior[key].upper for key in keys]
    shape_values = derived_values(geometry,{key:value.initial for key,value in geometry.parameters.items()})
    cloud = np.vstack([feature_points(feature,shape_values) for feature in geometry.features.values()])

    def residual(parameters):
        values = dict(zip(keys,parameters))
        rows = []
        for instance in scene.instances:
            world = transform(cloud,instance.pose,values)
            uv,depth = project(world,scene.cameras[instance.image],size,values)
            envelope = np.concatenate((uv.min(axis=0),uv.max(axis=0)))
            rows.extend((envelope-np.asarray(instance.roi))/8)
            rows.append(max(0,20-float(np.min(depth)))/8)
        rows.extend((parameters-start)/spread)
        return rows

    result = least_squares(residual,start,bounds=(lower,upper),loss="soft_l1",max_nfev=100,x_scale="jac")
    parameters = {}
    for key,value in zip(keys,result.x):
        old = prior[key]
        radius = .28 if key.endswith("_yaw") else .45*(old.upper-old.lower)
        low,high = max(old.lower,value-radius),min(old.upper,value+radius)
        parameters[key] = old.model_copy(update={"initial":float(value),"lower":float(low),"upper":float(high),
                                                "prior_sigma":min(old.prior_sigma or radius,radius*.55)})
    return scene.model_copy(update={"parameters":parameters,"starts":[]})


def consistent_labels(geometry, scene, observations, size):
    """Use projected pair direction to detect image-side labels on turned chairs."""
    values = derived_values(geometry,{key:parameter.initial for key,parameter in
                                      (geometry.parameters|scene.parameters).items()})
    output = []
    changes = []
    for instance in scene.instances:
        selected = {row.feature:row for row in observations.items if row.instance==instance.id}
        centers = {}
        for name in selected:
            points = transform(feature_points(geometry.features[name],values),instance.pose,values)
            projected,_ = project(points,scene.cameras[instance.image],size,values)
            centers[name] = projected.mean(axis=0)
        for name in tuple(selected):
            if not name.endswith("_left"):
                continue
            other = name.removesuffix("_left")+"_right"
            if other not in selected:
                continue
            a,b = selected[name],selected[other]
            projected_direction = centers[other]-centers[name]
            observed_direction = np.mean(b.pixels,axis=0)-np.mean(a.pixels,axis=0)
            if np.linalg.norm(observed_direction)>8 and np.dot(projected_direction,observed_direction)<0:
                selected[name] = b.model_copy(update={"feature":name,"component":geometry.features[name].component})
                selected[other] = a.model_copy(update={"feature":other,"component":geometry.features[other].component})
                changes.append({"instance":instance.id,"swapped":[name,other]})

        # A model occasionally calls one pixel both a back/seat landmark and a foot.
        # Demote repeated pixels when their semantic points would project far apart.
        points = [row for row in selected.values() if row.kind=="point"]
        collisions = set()
        for i,a in enumerate(points):
            for b in points[i+1:]:
                if math.dist(a.pixels[0],b.pixels[0])<7 and np.linalg.norm(centers[a.feature]-centers[b.feature])>20:
                    collisions.update((a.feature,b.feature))
        for name,row in selected.items():
            if name in collisions:
                row = row.model_copy(update={"confidence":min(row.confidence,.18)})
            output.append(row)
        if collisions:
            changes.append({"instance":instance.id,"downweighted_duplicates":sorted(collisions)})
    return Observations(items=output),changes


def gate_by_projection(geometry, scene, observations, size):
    """Reduce the influence of landmarks inconsistent with the whole-chair pose."""
    values = derived_values(geometry,{key:parameter.initial for key,parameter in
                                      (geometry.parameters|scene.parameters).items()})
    instances = {instance.id:instance for instance in scene.instances}
    output = []
    changes = []
    for row in observations.items:
        instance = instances[row.instance]
        world = transform(feature_points(geometry.features[row.feature],values),instance.pose,values)
        uv,_ = project(world,scene.cameras[instance.image],size,values)
        pixels = np.asarray(row.pixels)
        predicted = closest(pixels,uv) if row.kind=="curve" else uv
        errors = np.linalg.norm(predicted-pixels,axis=1)
        x0,y0,x1,y1 = instance.roi
        tolerance = max(18,.12*math.hypot(x1-x0,y1-y0))
        if row.kind=="curve" and np.sum(errors<=tolerance)>=2:
            kept = [tuple(point) for point in pixels[errors<=tolerance].tolist()]
            output.append(row.model_copy(update={"pixels":kept}))
            if len(kept)<len(pixels):
                changes.append({"instance":row.instance,"feature":row.feature,"kept_curve_samples":len(kept)})
        else:
            relative = float(np.median(errors))/tolerance
            trust = max(.08,row.confidence/max(1.,relative**3))
            output.append(row.model_copy(update={"confidence":trust}))
            if trust < row.confidence:
                changes.append({"instance":row.instance,"feature":row.feature,"projection_confidence":trust})
    return Observations(items=output),changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    result = read(args.trial/"result.json")
    old_job = args.trial/"jobs"/result["job"]
    pointers = read(old_job/"current.json")
    revisions = {name:read(old_job/"revisions"/entry) for name,entry in pointers.items()}
    geometry = Geometry.model_validate(revisions["geometry"])
    scene = inward_scene(Scene.model_validate(revisions["scene"]))
    measurements = Observations.model_validate(revisions["observations"])
    photo = Path(result["input_filename"])
    shutil.copyfile(args.trial/"input"/photo,args.output/photo)
    store = JobStore(args.output/"jobs",args.output)
    meta = store.create([str((args.output/photo).resolve())],"repeated","Refit from recorded photo-only model observations",
                        Policy(max_attempts=1,timeout=240))
    job = meta["job"]
    image = meta["images"][0]
    size = image["width"],image["height"]
    scene = calibrate_boxes(geometry,scene,size)
    observations,changes = consistent_labels(geometry,scene,measurements,size)
    observations,gates = gate_by_projection(geometry,scene,observations,size)
    changes.extend(gates)
    store.configure(job,geometry=geometry,scene=scene,observations=observations)
    put(store.root(job)/"measurement_review.json",{"source_trial":str(args.trial),"changes":changes})
    store.start(job,FitOptions(starts=3,evaluations=155,loss_scale_px=10,seed=result["seed"]))
    state = store.wait(job)
    selection = state["best_attempt"]
    row = {key:result[key] for key in ("route","model","run","seed","input_sha256","input_filename")}
    row.update(status="valid_cad" if selection is not None else "failed",controller=state,job=job,
               protocol="deterministic visual side-label and pose refinement",source_trial=str(args.trial),
               seconds=state["elapsed_seconds"],evidence=export(store,job,evidence_only=True))
    put(args.output/"result.json",row)
    print(row["status"], len(changes),"measurement review decisions",flush=True)


if __name__=="__main__":
    main()
