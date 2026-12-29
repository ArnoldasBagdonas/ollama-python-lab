"""Shared model coordinates, feature curves and numeric CAD primitives."""

import numpy as np
from scipy.interpolate import BSpline
from scipy.spatial.transform import Rotation

from .expressions import evaluate, vector
from .schema import Box, Cylinder, Extrude, Mirror, Profile, Repeat, Revolve, Transform



def derived_values(geometry, parameters):
    values = dict(parameters)
    for name, expression in geometry.derived.items():
        values[name] = evaluate(expression, values)
    return values


def identity(pose):
    return not any(pose.angles) and not any(pose.translation)


def transform(points, pose, values):
    if identity(pose):
        return points
    rotation = Rotation.from_euler("xyz", vector(pose.angles, values)).as_matrix()
    return np.asarray(points) @ rotation.T + vector(pose.translation, values)


def segment_points(kind, points, count=32):
    p = np.asarray(points)
    t = np.linspace(0, 1, count)[:, None]
    if kind == "line":
        return p[:1] * (1-t) + p[1:] * t
    if kind == "bezier":
        return (1-t)**3*p[0] + 3*(1-t)**2*t*p[1] + 3*(1-t)*t*t*p[2] + t**3*p[3]
    if kind == "bspline":
        knots = np.r_[np.zeros(4), np.linspace(0, 1, len(p)-2)[1:-1], np.ones(4)]
        return BSpline(knots, p, 3)(t[:, 0])
    a, b, c = p
    u, v = b-a, c-a
    cross = np.cross(u, v)
    normal_square = np.dot(cross, cross)
    if normal_square < 1e-14:
        raise ValueError("Arc control points must be noncollinear")
    center = a + (np.dot(u, u)*np.cross(v, cross) + np.dot(v, v)*np.cross(cross, u))/(2*normal_square)
    x = a-center
    y = np.cross(cross / np.sqrt(normal_square), x)
    angles = np.mod(np.arctan2((p-center) @ y, (p-center) @ x), 2*np.pi)
    end = angles[2] if angles[1] <= angles[2] else angles[2] - 2*np.pi
    return center + np.cos(t*end)*x + np.sin(t*end)*y


def feature_points(feature, values):
    if feature.point is not None:
        return np.array([vector(feature.point, values)])
    segments = [segment_points(s.kind, [vector(p, values) for p in s.points]) for s in feature.curve]
    if any(not np.allclose(a[-1], b[0], atol=1e-5) for a, b in zip(segments, segments[1:])):
        raise ValueError("Feature curve segments must be continuous")
    return np.concatenate([segments[0], *(s[1:] for s in segments[1:])])


def numeric_nodes(geometry, values):
    nodes = {}
    for key, op in geometry.nodes.items():
        data = op.model_dump()
        vectors = {
            Box: ("size", "origin"), Cylinder: ("origin",), Extrude: ("vector",),
            Revolve: ("origin", "axis"), Mirror: ("point", "normal"), Repeat: ("step",),
        }
        for field in vectors.get(type(op), ()):
            data[field] = vector(getattr(op, field), values)
        if isinstance(op, Cylinder):
            for field in ("radius", "height"):
                data[field] = evaluate(getattr(op, field), values)
            if min(data["radius"], data["height"]) <= 0:
                raise ValueError(f"Cylinder {key} has nonpositive dimensions")
        if isinstance(op, Box) and min(data["size"]) <= 0:
            raise ValueError(f"Box {key} has nonpositive dimensions")
        if isinstance(op, Revolve):
            data["angle"] = evaluate(op.angle, values)
            if not 0 < data["angle"] <= 360:
                raise ValueError(f"Revolution {key} must have angle in (0, 360]")
        if isinstance(op, Profile):
            for segment, result in zip(op.segments, data["segments"]):
                result["points"] = [vector(p, values) for p in segment.points]
            segments = data["segments"]
            following = segments[1:] + (segments[:1] if op.op == "profile" else [])
            if any(not np.allclose(a["points"][-1], b["points"][0], atol=1e-6) for a, b in zip(segments, following)):
                raise ValueError(f"Disconnected segments in {key}")
        if isinstance(op, Transform):
            data["pose"] = {name: vector(getattr(op.pose, name), values) for name in ("angles", "translation")}
        nodes[key] = data
    return nodes
