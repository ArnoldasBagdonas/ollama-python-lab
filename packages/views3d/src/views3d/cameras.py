"""Z-up model space. Camera yaw/elevation/roll and pose Euler angles are radians."""

import numpy as np

from .expressions import evaluate, vector


def project(points, camera, size, values):
    yaw, elevation, roll = (evaluate(getattr(camera, angle), values) for angle in ("yaw", "elevation", "roll"))
    cy, sy = np.cos(yaw), np.sin(yaw)
    ce, se = np.cos(elevation), np.sin(elevation)
    cr, sr = np.cos(roll), np.sin(roll)
    shifted = np.asarray(points) - vector(camera.position, values)
    right = shifted @ np.array([cy, sy, 0])
    forward = shifted @ np.array([-sy, cy, 0])
    up = se*forward + ce*shifted[..., 2]
    depth = ce*forward - se*shifted[..., 2]
    dx = cr*right + sr*up
    dy = -sr*right + cr*up
    focal = evaluate(camera.focal, values)
    if focal <= 0:
        raise ValueError("Camera focal or orthographic pixels/mm must be positive")
    center = vector(camera.center, values) if camera.center is not None else np.asarray(size)*0.5
    scale = focal / np.maximum(depth, 1e-3) if camera.projection == "perspective" else focal
    return np.stack((center[0]+scale*dx, center[1]-scale*dy), axis=-1), depth
