"""Exercise the two-solid Step 2 contract with the existing views3d fitter."""

import argparse
from itertools import combinations
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation

from views3d.cad import build
from views3d.cameras import project
from views3d.fitting import fit, measure
from views3d.geometry import derived_values, feature_points, transform
from views3d.schema import FitOptions, Geometry, Observations, Parameter, Scene


def load(path):
    return json.loads(path.read_text())


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')


def planar_pose(points, pixels, center, focal):
    """Lift an oriented plane homography into the fitter's Z-up camera frame."""
    origin = points.mean(axis=0)
    _, singular, axes = np.linalg.svd(points - origin)
    if singular[1] < 1e-6 or singular[2] > singular[0] * 1e-5:
        raise ValueError('Pose initialization requires four noncollinear coplanar landmarks')
    x, y = axes[:2]
    basis = np.column_stack((x, y, np.cross(x, y)))
    extent = singular[0]
    planar = (points - origin) @ basis[:, :2] / extent
    normalized = (pixels - center) / focal
    system = []
    for (a, b), (u, v) in zip(planar, normalized, strict=True):
        system.extend(((a, b, 1, 0, 0, 0, -u*a, -u*b, -u),
                       (0, 0, 0, a, b, 1, -v*a, -v*b, -v)))
    _, _, directions = np.linalg.svd(system)
    h = directions[-1].reshape(3, 3)
    if h[2, 2] < 0:
        h = -h
    first, second, translation = h.T
    factor = 2 / (np.linalg.norm(first) + np.linalg.norm(second))
    first, second = factor*first, factor*second
    u, _, vt = np.linalg.svd(np.column_stack((first, second, np.cross(first, second))))
    cv_to_z_up = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])
    rotation = cv_to_z_up @ u @ vt @ basis.T
    position = cv_to_z_up @ (factor * extent * translation) - rotation @ origin
    return np.r_[position, Rotation.from_matrix(rotation).as_euler('xyz')]


def seed_scene(geometry, manifest, observations, sizes):
    cameras, instances, parameters = {}, [], {}
    values = derived_values(geometry, {k: v.initial for k, v in geometry.parameters.items()})
    anchor_sets = manifest.get('anchorFeatureSets', [manifest['anchorFeatures']])
    for row in manifest['instances']:
        image, instance = row['image'], row['id']
        focal = manifest['photos'][image]['focalPx']
        cameras[image] = {'projection': 'perspective', 'focal': focal}
        visible = {o.feature: o for o in observations.items if o.image == image and o.instance == instance
                   and o.kind == 'point' and o.visibility == 'visible'}
        face = next((features for features in anchor_sets
                     if len(features) == 4 and all(feature in visible for feature in features)), None)
        if face is None:
            raise ValueError(f'{image}/{instance} needs four verified anchor points on one physical face')
        anchors = [visible[feature] for feature in face]
        points = np.array([feature_points(geometry.features[o.feature], values)[0] for o in anchors])
        pixels = np.array([o.pixels[0] for o in anchors])
        seed = planar_pose(points, pixels, np.asarray(sizes[image])*0.5, focal)
        names = [f'{image}_{instance}_{axis}' for axis in ('x', 'y', 'z', 'rx', 'ry', 'rz')]
        for name, value, span in zip(names, seed, (500, 1400, 500, .55, .55, .55), strict=True):
            parameters[name] = {'initial': float(value), 'lower': float(value - span), 'upper': float(value + span)}
        instances.append({'image': image, 'id': instance, 'pose': {'translation': names[:3], 'angles': names[3:]}})
    return Scene.model_validate({'cameras': cameras, 'instances': instances, 'parameters': parameters,
                                 'assumptions': ['Camera-relative rigid poses; source-photo intrinsics fixed.']})


def lock(values, parameters):
    return {key: Parameter(initial=values[key], lower=values[key], upper=values[key]) for key in parameters}


def supported_span(geometry, observations, secondary, packet, images):
    """Release a box span when two reviewed parallel edges measure its separation."""
    catalog = packet.parent / 'component-catalog.json'
    target = images / 'shared-geometry.md'
    if not catalog.is_file() or not target.is_file() or 'second_support_span' in geometry.parameters:
        return geometry
    labels = {row['id']: row['label'].strip().lower() for row in load(catalog)['components']}
    section = re.search(r'^\x60\x60\x60seed-priors[^\S\n]*\n([\s\S]*?)\n\x60\x60\x60', target.read_text(), re.M)
    if not section:
        return geometry
    placements = json.loads(section[1]).get('relativePlacements', [])
    labels_of_anchors = {labels.get(key) for key in geometry.components if key != secondary}
    ranges = next((p.get('toSpanRatios', {}) for p in placements if p.get('to') == labels.get(secondary)
                   and p.get('from') in labels_of_anchors), {})
    box = geometry.nodes[geometry.components[secondary]]
    if not ranges or box.op != 'box' or not geometry.scale or geometry.scale.parameter not in geometry.parameters:
        return geometry
    values = derived_values(geometry, {key: value.initial for key, value in geometry.parameters.items()})
    edges = [o for o in observations.items if o.component == secondary and o.kind == 'curve'
             and o.visibility in ('visible', 'partial')]
    axes = set()
    for left, right in combinations(edges, 2):
        if (left.image, left.instance) != (right.image, right.instance):
            continue
        a = feature_points(geometry.features[left.feature], values)[[0, -1]]
        b = feature_points(geometry.features[right.feature], values)[[0, -1]]
        line_a, line_b = a[1] - a[0], b[1] - b[0]
        changed = np.flatnonzero(np.abs(a.mean(axis=0) - b.mean(axis=0)) > 1e-6)
        if len(changed) == 1 and np.linalg.norm(np.cross(line_a, line_b)) < 1e-6:
            axes.add(int(changed[0]))
    if len(axes) != 1:
        return geometry
    axis = axes.pop()
    bounds = ranges.get('xyz'[axis])
    span = box.size[axis]
    if not bounds or not isinstance(span, (int, float)):
        return geometry
    low, high = (ratio * values[geometry.scale.parameter] for ratio in bounds)
    if not low <= span <= high:
        return geometry
    updated = geometry.model_dump(mode='json', exclude_none=True)
    key = 'second_support_span'
    updated['parameters'][key] = {'initial': span, 'lower': low, 'upper': high}
    updated['nodes'][geometry.components[secondary]]['size'][axis] = key
    previous = f"({box.origin[axis]})+({span})"
    replacement = f"({box.origin[axis]})+({key})"
    moved = False
    for feature in updated['features'].values():
        if feature['component'] != secondary:
            continue
        points = [feature['point']] if 'point' in feature else [
            point for segment in feature['curve'] for point in segment['points']]
        for point in points:
            if point[axis] == previous:
                point[axis] = replacement
                moved = True
    return Geometry.model_validate(updated) if moved else geometry


def render(geometry, scene, paths, sizes, manifest, project_root, observations, holdout, result, destination):
    values = result['parameters']
    colors = dict(zip(geometry.components, ('#00e5ff', '#ff64c9'), strict=True))
    for image_id, path in paths.items():
        rows = [row for row in manifest['instances'] if row['image'] == image_id]
        prepared = [row for row in rows if row.get('preparedCrop')]
        prepared_views = [(row['id'], project_root / row['preparedCrop']['path'], row) for row in prepared]
        views = prepared_views if len(prepared) == len(rows) else [*prepared_views, (None, path, None)]
        for instance_id, view_path, view in views:
            with Image.open(view_path) as source:
                image = source.convert('RGB')
            origin, scale = np.zeros(2), np.ones(2)
            if view:
                if image.size != tuple(view['preparedCrop']['size']):
                    raise ValueError(f'Prepared crop size changed for {view["cropId"]}')
                rect = view['cropRectangle']
                origin = np.array([rect['x'], rect['y']])
                scale = (np.array(image.size) - 1) / np.maximum(1, np.array([rect['width'], rect['height']]) - 1)
            draw = ImageDraw.Draw(image)
            for row in scene.instances:
                if row.image != image_id or (instance_id and row.id != instance_id):
                    continue
                for feature in geometry.features.values():
                    points = transform(feature_points(feature, values), row.pose, values)
                    xy, depth = project(points, scene.cameras[image_id], sizes[image_id], values)
                    if min(depth) <= 0:
                        continue
                    xy = (xy - origin) * scale
                    if feature.curve is not None:
                        draw.line([tuple(p) for p in xy], fill=colors[feature.component], width=2)
                    else:
                        x, y = xy[0]
                        draw.ellipse((x-2, y-2, x+2, y+2), fill=colors[feature.component])
            for measurements, color in ((observations.items, '#ffff00'), (holdout.items, '#ff7824')):
                for row in measurements:
                    if row.image != image_id or (instance_id and row.instance != instance_id):
                        continue
                    for x, y in (np.array(row.pixels) - origin) * scale:
                        draw.ellipse((x-3, y-3, x+3, y+3), outline=color, width=2)
            name = f'{image_id}-{instance_id}' if instance_id else image_id
            image.save(destination / f'{name}-projection.png')


def verify(packet, images, destination):
    if packet.is_file():
        handoff = load(packet)
        if handoff.get('status') != 'ready':
            raise ValueError(f"Step 2 needs review: {handoff.get('reason', 'review status unavailable')}")
        manifest = handoff['manifest']
        geometry = Geometry.model_validate(handoff['geometry'])
        observations = Observations.model_validate(handoff['observations'])
        holdout = Observations.model_validate(handoff['validationObservations'])
    else:
        manifest = load(packet / 'crop-manifest.json')
        geometry = Geometry.model_validate(load(packet / 'assembly-seed.json'))
        observations = Observations.model_validate(load(packet / 'observations.json'))
        holdout = Observations.model_validate(load(packet / 'validation-observations.json'))
    if len(manifest['instances']) < 2:
        raise ValueError('The fit needs at least two independently reviewed occurrences')
    if any(row.source != 'manual' for row in [*observations.items, *holdout.items]):
        raise ValueError('Fit and validation pixels must be independently reviewed')
    train_keys = {(o.image, o.instance, o.feature) for o in observations.items}
    if any((o.image, o.instance, o.feature) in train_keys for o in holdout.items):
        raise ValueError('Fit and validation overlap')
    if len(geometry.components) != 2 or not {o.component for o in observations.items} == set(geometry.components):
        raise ValueError('The pilot needs actual observations of both solids')
    anchor_component = geometry.features[manifest['anchorFeatures'][0]].component
    secondary = next(component for component in geometry.components if component != anchor_component)
    if sum(row.component == secondary for row in observations.items) < 2 or not any(
        row.component == secondary for row in holdout.items
    ):
        raise ValueError('The second solid needs two fitting observations and a separate held-out observation')
    geometry = supported_span(geometry, observations, secondary, packet, images)
    paths = {k: images / v['fileName'] for k, v in manifest['photos'].items()}
    sizes = {k: Image.open(path).size for k, path in paths.items()}
    for image, size in sizes.items():
        if tuple(manifest['photos'][image]['size']) != size:
            raise ValueError(f'Source photo size changed for {image}')
    scene = seed_scene(geometry, manifest, observations, sizes)
    initial_geometry = {k: v.initial for k, v in geometry.parameters.items()}
    rigid = geometry.model_copy(update={'parameters': lock(initial_geometry, geometry.parameters)})
    anchors = Observations(items=[o for o in observations.items if o.feature in manifest['anchorFeatures']])
    pose_fit = fit(rigid, scene, anchors, sizes, FitOptions(starts=3))
    joint = None
    geometry_start = geometry
    pose_values = pose_fit['parameters']
    if any(row.component == secondary and row.kind == 'curve' for row in observations.items):
        parameters = scene.parameters.copy()
        # A shallow anchor face can fit both sides of a tilted pose. Give the
        # independently traced off-plane edges room to resolve that ambiguity.
        for key in parameters:
            if key.endswith(('_rx', '_ry', '_rz')):
                angle = pose_fit['parameters'][key]
                parameters[key] = Parameter(initial=angle, lower=angle - 1.7, upper=angle + 1.7)
        seeded = scene.model_copy(update={'parameters': parameters})
        joint = fit(geometry, seeded, observations, sizes, FitOptions(starts=4))
        pose_values = joint['parameters']
        geometry_start = geometry.model_copy(update={'parameters': {
            key: value.model_copy(update={'initial': joint['parameters'][key]})
            for key, value in geometry.parameters.items()
        }})
    registered = scene.model_copy(update={'parameters': lock(pose_values, scene.parameters)})
    before = measure(geometry, registered, holdout, sizes, pose_values | initial_geometry)
    result = fit(geometry_start, registered, observations, sizes, FitOptions(starts=3))
    after = measure(geometry, registered, holdout, sizes, result['parameters'])
    destination.mkdir(parents=True, exist_ok=True)
    save(destination / 'scene.json', registered.model_dump(mode='json'))
    save(destination / 'fit.json', result)
    project_root = images.parent
    if images.name == 'inputs' and images.parent.parent.name == 'step1':
        project_root = images.parent.parent.parent
    render(geometry, registered, paths, sizes, manifest, project_root, observations, holdout, result, destination)
    native = build(geometry, result['parameters'], destination / 'cad')
    checks = {
        'poseRank': [pose_fit['rank'], pose_fit['unknowns']],
        'shapeRank': [result['rank'], result['unknowns']],
        'shapeAtBounds': result['active_limits'],
        'holdoutBeforePx': before['rmse_px'], 'holdoutAfterPx': after['rmse_px'],
        'heldOutSamples': after['samples'], 'heldOutCoverage': after['coverage'],
        'shapeParameters': {k: result['parameters'][k] for k in geometry.parameters},
        'nativeCad': native,
        'passed': bool(native['valid'] and native['solid_count'] == 2 and pose_fit['success'] and result['success']
                       and pose_fit['rank'] == pose_fit['unknowns'] and result['rank'] == result['unknowns']
                       and not result['active_limits'] and after['coverage'] == 1 and after['score'] < before['score']),
    }
    if joint is not None:
        checks['jointRank'] = [joint['rank'], joint['unknowns']]
        checks['jointAtBounds'] = joint['active_limits']
        edge_error = measure(geometry, registered, observations, sizes, result['parameters'])
        checks['trainingEdgeRmsPx'] = edge_error['rmse_px'].get('curve')
        checks['passed'] = bool(checks['passed'] and joint['success'] and
                                joint['rank'] == joint['unknowns'] and not joint['active_limits'])
    save(destination / 'handoff-report.json', checks)
    return checks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('packet', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    report = verify(args.packet, args.images, args.destination)
    print(json.dumps({k: v for k, v in report.items() if k != 'nativeCad'}, indent=2))
    raise SystemExit(0 if report['passed'] else 2)
