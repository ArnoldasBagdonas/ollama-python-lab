"""Bounded joint fitting of observed points and traced curves."""

import math
from collections import defaultdict

import numpy as np
from scipy.optimize import least_squares

from .cameras import project
from .expressions import evaluate
from .geometry import derived_values, feature_points, transform


def closest(points, curve):
    a = curve[:-1]
    direction = curve[1:] - a
    delta = points[:, None] - a
    fraction = np.clip(np.sum(delta*direction, axis=-1) / np.maximum(np.sum(direction**2, axis=-1), 1e-12), 0, 1)
    candidates = a + fraction[..., None]*direction
    return candidates[np.arange(len(points)), np.argmin(np.sum((candidates-points[:, None])**2, axis=-1), axis=1)]


def prediction_rows(geometry, scene, observations, sizes, values, missing=False):
    """Fixed observations are matched by declared image, pose, component and feature IDs."""
    instances = {(i.image, i.id): i for i in scene.instances}
    feature_cache = {}
    projection_cache = {}
    for obs, pixels in observations:
        feature = geometry.features.get(obs.feature)
        instance = instances.get((obs.image, obs.instance))
        if feature is None or instance is None or feature.component != obs.component or (
                (feature.point is not None) != (obs.kind == "point")):
            if missing:
                yield obs, pixels, None, None, None
                continue
            raise ValueError(f"No matching {obs.kind} definition/pose for {obs.image}/{obs.instance}/{obs.feature}")
        key = (obs.image, obs.instance, obs.feature)
        if key not in projection_cache:
            if obs.feature not in feature_cache:
                feature_cache[obs.feature] = feature_points(feature, values)
            shape = transform(feature_cache[obs.feature], instance.pose, values)
            projection_cache[key] = project(shape, scene.cameras[obs.image], sizes[obs.image], values)
        uv, depth = projection_cache[key]
        predicted = uv if obs.kind == "point" else closest(pixels, uv)
        yield obs, pixels, predicted, uv, depth


def measured_rows(observations):
    return [(obs, np.asarray(obs.pixels)) for obs in observations.items if obs.visibility != "occluded"]


def measure(geometry, scene, observations, sizes, values):
    """Confidence-weighted RMS of per-image diagonal fractions, with 10% missing-sample penalty."""
    metrics = defaultdict(list)
    records = []
    normalized, weights = [], []
    missing_count = 0
    count = 0
    for obs, pixels, predicted, curve, depth in prediction_rows(
        geometry, scene, measured_rows(observations), sizes, values, missing=True
    ):
        diagonal = math.hypot(*sizes[obs.image])
        count += len(pixels)
        row = obs.model_dump(mode="json")
        if predicted is None or min(depth) <= 0:
            missing_count += len(pixels)
            normalized.extend([0.10**2]*len(pixels))
            weights.extend([obs.confidence]*len(pixels))
            records.append({**row, "missing": True})
            continue
        errors = np.linalg.norm(predicted-pixels, axis=1)
        normalized.extend((errors/diagonal)**2)
        weights.extend([obs.confidence]*len(pixels))
        for group in (obs.kind, f"image:{obs.image}", f"instance:{obs.image}/{obs.instance}", f"feature:{obs.feature}"):
            metrics[group].extend(errors**2)
        records.append({**row, "projected": predicted.tolist(), "curve": curve.tolist(),
                        "errors_px": errors.tolist(), "rmse_px": float(np.sqrt(np.mean(errors**2)))})
    return {"score": float(np.sqrt(np.average(normalized, weights=weights))) if count else None,
            "coverage": (count-missing_count)/count if count else 0,
            "missing_samples": missing_count, "samples": count,
            "rmse_px": {key: float(np.sqrt(np.mean(error))) for key, error in metrics.items()},
            "residuals": records}


def fit(geometry, scene, observations, sizes, options):
    if (set(geometry.parameters) | set(geometry.derived)) & set(scene.parameters):
        raise ValueError("Geometry and scene parameter names must be distinct")
    bounds = geometry.parameters | scene.parameters
    start = {key: b.initial for key, b in bounds.items()}
    active = {key: b for key, b in bounds.items() if b.lower < b.upper}
    keys = list(active)
    low = np.array([b.lower for b in active.values()])
    high = np.array([b.upper for b in active.values()])
    data = measured_rows(observations)
    if not data:
        raise ValueError("Fitting requires visible or partial observations")
    for obs, pixels in data:
        if obs.image not in sizes or np.any(pixels < 0) or np.any(pixels >= sizes[obs.image]):
            raise ValueError(f"Pixels outside image {obs.image}")
    list(prediction_rows(geometry, scene, data, sizes, derived_values(geometry,start)))

    def values(x):
        return start | dict(zip(keys, map(float, x)))

    n_data = sum(pixels.size + 1 for _, pixels in data)
    n_prior = sum(b.prior_sigma is not None for b in active.values())
    n_error = n_data + n_prior + len(geometry.constraints)

    def residual(x):
        pieces = []
        try:
            v = derived_values(geometry,values(x))
            for obs, pixels, predicted, _, depth in prediction_rows(geometry, scene, data, sizes, v):
                weight = np.sqrt(obs.confidence) * (0.75 if obs.kind == "curve" else 1)
                pieces.append(((predicted-pixels)*weight).ravel())
                pieces.append([min(0, min(depth)-0.01)*10])
            pieces.append([(v[key]-b.initial)/b.prior_sigma for key, b in active.items() if b.prior_sigma])
            pieces.append([max(0, evaluate(c.expression, v))*c.weight for c in geometry.constraints])
        except ValueError:
            return np.full(n_error, 1e5)
        return np.concatenate(pieces)

    runs = []
    rng = np.random.default_rng(options.seed)
    best = None
    for index in range(options.starts if keys else 1):
        chosen = start | (scene.starts[index-1] if 0 < index <= len(scene.starts) else {})
        x = np.array([chosen[k] for k in keys])
        if index > len(scene.starts):
            x += rng.normal(0, 0.075, len(keys))*(high-low)
        x = np.clip(x, low, high)
        if not keys:
            break
        result = least_squares(residual, x, bounds=(low, high), loss="soft_l1",
                               f_scale=options.loss_scale_px, x_scale="jac", max_nfev=options.evaluations,
                               ftol=1e-6, xtol=1e-6)
        runs.append({"start": values(x), "finish": values(result.x), "cost": float(result.cost),
                     "success": bool(result.success), "evaluations": result.nfev, "message": result.message})
        if best is None or result.cost < best.cost:
            best = result
    fitted = derived_values(geometry,values(best.x) if best is not None else start)
    singular = np.linalg.svd(best.jac[:n_data]*(high-low), compute_uv=False) if best is not None else np.array([])
    rank = int(np.sum(singular > max(1e-6, singular[0]*1e-6))) if singular.size else 0
    active_limits = [key for key, marker in zip(keys, best.active_mask) if marker] if best is not None else []
    warnings = [
        "Image-space error does not establish physical accuracy or hidden geometry.",
        "The model frame, scale and pose gauge must be fixed by constraints or measured camera metadata.",
    ]
    if geometry.scale.kind == "assumed":
        warnings.append("Absolute metric scale is assumed.")
    if rank < len(keys):
        warnings.append("Projection Jacobian is rank deficient. Some free dimensions or cameras are unidentifiable.")
    if active_limits:
        warnings.append("Some fitted values lie on parameter bounds.")
    solutions = [r["finish"] for r in runs if best is not None and r["cost"] <= best.cost*1.1 + 1e-9]
    # Spread is a local sensitivity indicator, not a confidence interval.
    spread = {key: max(s[key] for s in solutions)-min(s[key] for s in solutions) for key in keys} if solutions else {}
    metrics = measure(geometry, scene, observations, sizes, fitted)
    return {"parameters": fitted, "bounds": {k: b.model_dump() for k, b in bounds.items()}, "starts": runs,
            "scale": geometry.scale.model_dump(), "success": best is None or bool(best.success),
            "rank": rank, "unknowns": len(keys), "jacobian_singular_values": singular.tolist(),
            "near_best_start_spread": spread, "active_limits": active_limits, "warnings": warnings,
            "low_confidence": [o.feature for o, _ in data if o.confidence < 0.5],
            "metrics": metrics}
