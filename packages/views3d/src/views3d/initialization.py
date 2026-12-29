"""A ground-plane seed for repeated objects with a known or assumed scene scale."""

import math

from .schema import Camera, Instance, Model, Parameter, Rigidity, Scene


def seed_ground_scene(instances, size, scale, elevation=.65):
    """Use ROI center rays at 0.6 object widths above a common floor.

    This is only an initialization. The ROI centers do not become 3D correspondences.
    """
    if not 0.25 <= elevation <= 1.15 or not 1 <= scale <= 100_000:
        raise ValueError("Ground-plane seed requires a positive scale and downward elevation")
    width, height = size
    focal = max(size)*.88
    camera_height = 2.9*scale
    parameters = {
        "scene_focal":Parameter(initial=focal,lower=focal*.55,upper=focal*1.95,prior_sigma=focal*.32),
        "scene_height":Parameter(initial=camera_height,lower=scale*1.5,upper=scale*5.2,prior_sigma=scale*.7),
        "scene_elevation":Parameter(initial=elevation,lower=.25,upper=1.15,prior_sigma=.18),
        "scene_roll":Parameter(initial=0,lower=-.18,upper=.18,prior_sigma=.06),
    }
    poses = []
    ce,se = math.cos(elevation),math.sin(elevation)
    for instance in instances:
        x0,y0,x1,y1 = instance.roi
        u = ((x0+x1)/2-width/2)/focal
        v = (height/2-(y0+y1)/2)/focal
        distance = (camera_height-.6*scale)/max(.11,se-v*ce)
        x = distance*u
        y = distance*(ce+v*se)
        px,py,angle = (f"pose_{len(poses)+1}_{axis}" for axis in ("x","y","yaw"))
        parameters[px] = Parameter(initial=x,lower=x-3*scale,upper=x+3*scale,prior_sigma=scale)
        parameters[py] = Parameter(initial=y,lower=y-3*scale,upper=y+3*scale,prior_sigma=scale)
        parameters[angle] = Parameter(initial=instance.yaw,lower=instance.yaw-math.pi,upper=instance.yaw+math.pi,
                                      prior_sigma=.62)
        poses.append(Instance(id=instance.id,image="img1",roi=instance.roi,description=instance.description,
                              visibility=instance.visibility,
                              pose=Rigidity(translation=(px,py,0),angles=(0,0,angle))))
    return Scene(cameras={"img1":Camera(projection="perspective",position=(0,0,"scene_height"),
                                        focal="scene_focal",elevation="scene_elevation",roll="scene_roll")},
                 instances=poses,parameters=parameters,
                 assumptions=["Floor Z=0, vertical poses, centered principal point, fixed camera horizontal origin and yaw.",
                              "Perspective focal length and scene height are initial heuristic estimates."])
