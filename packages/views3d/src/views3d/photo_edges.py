"""Refine a wood seating projection against observed photo edges and regions."""

import numpy as np
from scipy.ndimage import binary_closing, binary_erosion, binary_opening, distance_transform_edt, map_coordinates
from scipy.optimize import least_squares

from .cameras import project
from .geometry import derived_values, feature_points, transform


def wooden_foreground(pixels):
    red,green,blue = np.asarray(pixels,dtype=float).transpose(2,0,1)
    warm = (red-blue>29)&(red-green>10)&(green-blue>8)&(red>70)
    return binary_closing(binary_opening(warm),iterations=2)


def _sample(field, pixels):
    return map_coordinates(field,[pixels[:,1],pixels[:,0]],order=1,mode="constant",cval=65)


def _profile_samples(geometry, values):
    points = {name:feature_points(feature,values)[0] for name,feature in geometry.features.items() if feature.point is not None}
    curves = [feature_points(feature,values)[::7] for name,feature in geometry.features.items()
              if feature.curve and ("outer" in name or "underside" in name)]
    extent = np.vstack([np.asarray(list(points.values())),*curves])
    crosspieces = [np.linspace(points[f"{name}_left"],points[f"{name}_right"],13)
                   for name in ("back_top","back_bottom","seat_rear","frame_front")]
    return np.vstack([extent,*crosspieces]),extent


def fit_wood_photo_edges(geometry, scene, image, *, proposals=(), evaluations=95):
    """Use photo color boundaries and detected boxes without reference correspondences.

    Warm foreground is a weak observation. It can include other wood objects,
    so each chair's detected rectangle and parameter priors regularize the fit.
    """
    if set(geometry.parameters)&set(scene.parameters):
        raise ValueError("Geometry and scene parameter names must be distinct")
    images = {instance.image for instance in scene.instances}
    if len(images)!=1 or any(instance.roi is None for instance in scene.instances):
        raise ValueError("Photo-edge fitting requires one image and detected rectangles")
    camera = scene.cameras[next(iter(images))]
    width,height = image.shape[1],image.shape[0]
    foreground = wooden_foreground(image)
    if not foreground.any():
        raise ValueError("The photograph contains no usable warm-color foreground")
    edge = foreground&~binary_erosion(foreground)
    edge_field = distance_transform_edt(~edge)
    outside_field = distance_transform_edt(~foreground)

    prior = geometry.parameters|scene.parameters
    fixed = {name:value.initial for name,value in prior.items()}
    free = [name for name,value in prior.items() if value.lower<value.upper]
    initial = np.asarray([fixed[name] for name in free])
    low,high = ([getattr(prior[name],field) for name in free] for field in ("lower","upper"))
    sigma = np.asarray([prior[name].prior_sigma or 1 for name in free])
    targets = [np.asarray(instance.roi) for instance in scene.instances]
    history = []

    def parameter_values(vector):
        return derived_values(geometry,fixed|dict(zip(free,map(float,vector))))

    def residual(vector):
        values = parameter_values(vector)
        cloud,extent = _profile_samples(geometry,values)
        rows = []
        for instance,roi in zip(scene.instances,targets):
            uv,_ = project(transform(cloud,instance.pose,values),camera,(width,height),values)
            boundary,_ = project(transform(extent,instance.pose,values),camera,(width,height),values)
            envelope = np.concatenate((boundary.min(axis=0),boundary.max(axis=0)))
            rows.extend((.43*_sample(edge_field,uv),.53*_sample(outside_field,uv),.72*(envelope-roi)))
        rows.append(12*(vector-initial)/sigma)
        return np.concatenate(rows)

    def callback(intermediate_result):
        history.append({"iteration":len(history)+1,"robust_cost":float(intermediate_result.cost)})

    def cost(vector):
        value = residual(vector)/7
        return float(49*np.sum(np.sqrt(1+value*value)-1))

    starts = [("calibrated_pose",initial)]
    for label,values in proposals:
        vector = np.array([values.get(name,fixed[name]) for name in free])
        if np.all(np.isfinite(vector)):
            starts.append((label,np.clip(vector,low,high)))
    ranked = [(cost(vector),label,vector) for label,vector in starts]
    _,seed_name,start = min(ranked,key=lambda entry:entry[0])
    before = float(np.sqrt(np.mean(residual(start)**2)))
    if free:
        solution = least_squares(residual,start,bounds=(low,high),loss="soft_l1",f_scale=7,
                                 x_scale="jac",max_nfev=evaluations,ftol=1e-5,callback=callback)
        chosen = solution.x if solution.cost <= cost(start) else start
        outcome = {"converged":bool(solution.success),"evaluations":solution.nfev,"iterations":history}
    else:
        chosen = start
        outcome = {"converged":True,"evaluations":0,"iterations":history}
    values = parameter_values(chosen)
    outcome.update(parameters={key:values[key] for key in prior},initial_residual_rms=before,
                   final_residual_rms=float(np.sqrt(np.mean(residual(chosen)**2))),seed=seed_name,
                   proposal_costs={label:value for value,label,_ in ranked},final_robust_cost=cost(chosen))
    return outcome,foreground
