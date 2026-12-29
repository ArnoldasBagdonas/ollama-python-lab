"""Compare anchor fits on the same photo and the same two assumed cameras."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from views3d.cameras import project
from views3d.fitting import fit, measure
from views3d.geometry import feature_points, transform
from views3d.schema import FitOptions, Geometry, Observations, Scene


PHOTO = Path(__file__).resolve().parents[1] / 'image-to-freecad' / 'input001.jpeg'
IMAGE = 'input001'
CAMERAS = (
    dict(projection='perspective', position=(0, 0, 1369), elevation=.72, focal=704),
    dict(projection='perspective', position=(0, 0, 1550), elevation=.80, focal=820),
)
TABLE_CENTER = np.array([402, 360])
MAX_POSE_YAW_DELTA = 30


def line(component, start, end):
    return {'component': component, 'curve': [{'kind': 'line', 'points': [start, end]}]}


def proxy(mode, include_seat):
    nodes, components, features = {}, {}, {}
    if mode == 'panel':
        part = 'BackrestProxy'
        nodes['panel'] = {'op': 'box', 'origin': [-236, -256, 657], 'size': [472, 22, 204]}
        components[part] = 'panel'
        corners = {f'back_{level}_{side}': [width, -234, height]
                   for level, height in [('top', 861), ('bottom', 657)]
                   for side, width in [('left', -236), ('right', 236)]}
        features.update({key: {'component': part, 'point': point} for key, point in corners.items()})
        for name, a, b in [('top', 'top_left', 'top_right'), ('bottom', 'bottom_left', 'bottom_right'),
                           ('left', 'top_left', 'bottom_left'), ('right', 'top_right', 'bottom_right')]:
            features[f'back_{name}'] = line(part, corners[f'back_{a}'], corners[f'back_{b}'])
    else:
        part = 'LowerFrameProxy'
        for end, y in [('front', 282), ('rear', -282)]:
            for side, x in [('left', -266), ('right', 266)]:
                location = f'{end}_{side}'
                at_floor = [x, y, 0]
                nodes[location] = {'op': 'box', 'origin': [x-18, y-18, 0], 'size': [36, 36, 300]}
                features[f'foot_{location}'] = {'component': part, 'point': at_floor}
                features[f'leg_{location}'] = line(part, at_floor, [x, y, 300])
        parts = list(nodes)
        merged = parts[0]
        for index, name in enumerate(parts[1:], 1):
            key = f'frame_{index}'
            nodes[key] = {'op': 'union', 'left': merged, 'right': name}
            merged = key
        components[part] = merged
    if include_seat:
        nodes['seat'] = {'op': 'box', 'origin': [-236, -244, 422], 'size': [472, 488, 28]}
        components['SeatPlate'] = 'seat'
        fl, fr, rl, rr = [-236, 244, 450], [236, 244, 450], [-236, -244, 450], [236, -244, 450]
        for name, a, b in [('front', fl, fr), ('rear', rl, rr), ('left', fl, rl), ('right', fr, rr)]:
            features[f'{name}_edge'] = line('SeatPlate', a, b)
    return Geometry.model_validate({
        'frame': 'Chair-local X across, +Y toward the table, Z up from floor.',
        'parameters': {'width_scale': {'initial': 472, 'lower': 472, 'upper': 472}},
        'scale': {'parameter': 'width_scale', 'kind': 'assumed', 'note': 'Proxy dimensions are assumptions in mm.'},
        'nodes': nodes,
        'components': components,
        'features': features,
    })


def on_plane(pixel, camera, size, z):
    u, v = (np.array(pixel) - np.array(size)/2) / camera['focal']
    c, s = math.cos(camera['elevation']), math.sin(camera['elevation'])
    depth = (camera['position'][2] - z) / max(0.10, s + v*c)
    return u*depth, depth*(c-v*s)


def scene_for(model, camera, size, instance, rows):
    ref = rows[0]
    z = float(np.mean(feature_points(model.features[ref['feature']], {})[:, 2]))
    x, y = on_plane(np.mean(ref['pixels'], axis=0), camera, size, z)
    x = float(np.clip(x, -2900, 2900))
    y = float(np.clip(y, 50, 3900))
    toward_x, toward_y = on_plane(TABLE_CENTER, camera, size, 450)
    facing_table = math.atan2(-(toward_x-x), toward_y-y)
    seeds = [facing_table + shift for shift in (0, math.pi / 3, -math.pi / 3, 2 * math.pi / 3, -2 * math.pi / 3, math.pi)]
    return Scene.model_validate({
        'cameras': {IMAGE: camera},
        'instances': [{'id': instance, 'image': IMAGE, 'pose': {'translation': ['x', 'y', 0], 'angles': [0, 0, 'yaw']}}],
        'parameters': {
            'x': {'initial': x, 'lower': -4000, 'upper': 4000},
            'y': {'initial': y, 'lower': -1000, 'upper': 5000},
            'yaw': {'initial': seeds[0], 'lower': facing_table-math.pi-.05, 'upper': facing_table+math.pi+.05},
        },
        'starts': [{'x': x, 'y': y, 'yaw': angle} for angle in seeds[1:]],
        'assumptions': ['Fixed heuristic camera and proxy dimensions. Seat center faces the table in the source image.'],
    })


def solve(model, instance, rows, camera, size):
    scene = scene_for(model, camera, size, instance, rows)
    observations = Observations.model_validate({'items': rows})
    result = fit(model, scene, observations, {IMAGE: size}, FitOptions(starts=6))
    pose = scene.instances[0].pose
    projected, depth = project(transform(np.array([[0, 0, 450], [0, 244, 450]]), pose, result['parameters']),
                               scene.cameras[IMAGE], size, result['parameters'])
    inward = bool(np.min(depth) > 0 and np.dot(projected[1]-projected[0], TABLE_CENTER-projected[0]) > 0)
    return scene, result, inward


def image_evidence(geometry, instance, rows, size):
    scene, result, faces_table = solve(geometry, instance, rows, CAMERAS[0], size)
    _, alternative, alternative_inward = solve(geometry, instance, rows, CAMERAS[1], size)
    values = result['parameters']
    alt_values = alternative['parameters']
    radians = values['yaw'] - alt_values['yaw']
    yaw_delta = abs(math.degrees(math.atan2(math.sin(radians), math.cos(radians))))
    rmse = result['metrics']['rmse_px'].get(f'image:{IMAGE}')
    spread = result['near_best_start_spread'].get('yaw', 0)
    # Normalize a numerical wrap in near-best candidates before using the spread.
    same_cost = min(r['cost'] for r in result['starts'])
    finish_yaws = [r['finish']['yaw'] for r in result['starts'] if r['cost'] <= same_cost*1.1 + 1e-9]
    if len(finish_yaws) > 1:
        spread = max(abs(math.atan2(math.sin(a-b), math.cos(a-b))) for a in finish_yaws for b in finish_yaws)
    qualified = (result['rank'] == 3 and rmse is not None and rmse <= .02 * math.hypot(*size) and
                 result['metrics']['coverage'] == 1 and not result['active_limits'] and
                 faces_table and alternative_inward and abs(math.degrees(spread)) <= MAX_POSE_YAW_DELTA and
                 alternative['rank'] == 3 and yaw_delta <= MAX_POSE_YAW_DELTA)
    return scene, result, {'rank': result['rank'], 'unknowns': result['unknowns'], 'rmsePx': rmse,
                           'coverage': result['metrics']['coverage'], 'facesTable': faces_table,
                           'yawSensitivityDeg': yaw_delta, 'nearBestYawSpreadDeg': abs(math.degrees(spread)),
                           'qualifiedNumerically': bool(qualified)}


def outline_pixels(geometry, scene, result, size):
    values = result['parameters']
    for name, feature in geometry.features.items():
        if feature.curve is None:
            continue
        points = transform(feature_points(feature, values), scene.instances[0].pose, values)
        pixels, depths = project(points, scene.cameras[IMAGE], size, values)
        if np.min(depths) > 0:
            yield name, [tuple(p) for p in pixels]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def run(folder):
    trial = json.loads((folder / 'trial.json').read_text())
    reviewed = json.loads((folder / 'reviewed.json').read_text())
    model = proxy(trial['mode'], trial['withSeat'])
    write_json(folder / 'fit-geometry.json', model.model_dump(mode='json', exclude_defaults=True))
    image = Image.open(PHOTO).convert('RGB')
    draw = ImageDraw.Draw(image)
    sizes = {IMAGE: image.size}
    summary, poses = {}, {}
    for item in reviewed['final']:
        instance, rows = item['instanceId'], item['observations']
        if not rows:
            summary[instance] = {'accepted': [], 'qualifiedNumerically': False, 'reason': 'No accepted landmarks.'}
            continue
        scene, result, diagnostic = image_evidence(model, instance, rows, image.size)
        summary[instance] = {'accepted': [row['feature'] for row in rows], **diagnostic}
        if trial['withSeat']:
            anchor = [row for row in rows if row['component'] != 'SeatPlate']
            seat = [row for row in rows if row['component'] == 'SeatPlate']
            if anchor and seat:
                anchor_scene, anchor_result, _ = solve(model, instance, anchor, CAMERAS[0], image.size)
                if anchor_result['rank'] == 3:
                    seat_observations = Observations.model_validate({'items': seat})
                    summary[instance]['seatHoldoutRmsePx'] = measure(model, anchor_scene, seat_observations, sizes, anchor_result['parameters'])['rmse_px'].get(f'image:{IMAGE}')
                    summary[instance]['seatJointFitRmsePx'] = measure(model, scene, seat_observations, sizes, result['parameters'])['rmse_px'].get(f'image:{IMAGE}')
            if not anchor:
                summary[instance].update(qualifiedNumerically=False, reason='The seat evidence has no primary anchor on this chair.')
        for _, pixels in outline_pixels(model, scene, result, image.size):
            draw.line(pixels, fill='#00e0ff' if summary[instance]['qualifiedNumerically'] else '#d675ff', width=2)
        for row in rows:
            pixels = [tuple(xy) for xy in row['pixels']]
            if row['kind'] == 'curve':
                draw.line(pixels, fill='#ffb52e', width=2)
            for x, y in pixels:
                draw.ellipse((x-3, y-3, x+3, y+3), outline='#ffb52e', width=2)
        poses[instance] = {'scene': scene.model_dump(mode='json'), 'fit': result}
    draw.rectangle((0, 0, image.width, 51), fill='#fff')
    draw.text((12, 12), f"{folder.name} | yellow: reviewed marks | cyan: numeric pass | purple: rejected pose", fill='#181818')
    image.save(folder / 'fit-overlay.png')
    write_json(folder / 'fit-results.json', {'trial': trial, 'cameras': CAMERAS, 'summary': summary, 'poses': poses})
    print(json.dumps({key: value for key, value in summary.items()}))


if __name__ == '__main__':
    run(Path(sys.argv[1]))
