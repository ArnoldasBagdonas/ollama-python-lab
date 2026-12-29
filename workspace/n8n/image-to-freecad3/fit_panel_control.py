"""Fit the clearly visible upper backrest boards using inspection-picked pixels."""

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'image-to-freecad1'))
from compare_fit import IMAGE, PHOTO, outline_pixels, proxy, write_json
from views3d.fitting import fit
from views3d.geometry import feature_points
from views3d.schema import FitOptions, Geometry, Observations, Scene


NAMES = ['back_top_left', 'back_top_right', 'back_bottom_left', 'back_bottom_right']
# Approximate corners read off grids on the original JPEG. Left/right are seated
# sides, so they reverse for these front-facing boards in the photograph.
PIXELS = {
    'far_left': [[224, 177], [125, 213], [231, 204], [135, 246]],
    'far_right': [[603, 220], [502, 185], [594, 249], [494, 214]],
}
FOCALS = [704, 820]
BOARD_HEIGHT = 129
BOARD_CENTER = [0, -234, 861 - BOARD_HEIGHT/2]
CAMERA_AXES = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])


def upper_board():
    geometry = proxy('panel', True).model_dump(mode='json', exclude_defaults=True)
    geometry['nodes']['panel'].update(origin=[-236, -256, 861-BOARD_HEIGHT], size=[472, 22, BOARD_HEIGHT])
    for name, feature in geometry['features'].items():
        if not name.startswith('back_'):
            continue
        points = [feature['point']] if 'point' in feature else feature['curve'][0]['points']
        for point in points:
            if point[2] == 657:
                point[2] = 861-BOARD_HEIGHT
    return Geometry.model_validate(geometry)


def plane_seed(model, pixels, focal, size):
    points = np.array([feature_points(model.features[name], {})[0] for name in NAMES])
    xy = ((points - BOARD_CENTER) / 472)[:, [0, 2]]
    uv = (np.array(pixels)-np.array(size)/2) / focal
    system = []
    for (x, y), (u, v) in zip(xy, uv, strict=True):
        system.extend(([x, y, 1, 0, 0, 0, -u*x, -u*y, -u], [0, 0, 0, x, y, 1, -v*x, -v*y, -v]))
    _, _, eigen = np.linalg.svd(system)
    homography = eigen[-1].reshape(3, 3)
    if homography[2, 2] < 0:
        homography *= -1
    x, z, center = homography.T
    scale = 2/(np.linalg.norm(x)+np.linalg.norm(z))
    x, z = scale*x, scale*z
    candidate = np.column_stack((x, np.cross(z, x), z))
    u, _, vt = np.linalg.svd(candidate)
    rotation = CAMERA_AXES.T @ u @ vt
    translation = CAMERA_AXES.T @ (scale*center*472) - rotation @ BOARD_CENTER
    return dict(zip(('x', 'y', 'z', 'roll', 'pitch', 'yaw'), [*translation, *Rotation.from_matrix(rotation).as_euler('xyz')], strict=True))


def solve(model, instance, rows, focal, size):
    seed = plane_seed(model, PIXELS[instance], focal, size)
    params = {name: {'initial': value, 'lower': value-radius, 'upper': value+radius}
              for (name, value), radius in zip(seed.items(), [600, 1100, 600, .8, .8, .8], strict=True)}
    scene = Scene.model_validate({
        'cameras': {IMAGE: {'projection': 'perspective', 'focal': focal}},
        'instances': [{'id': instance, 'image': IMAGE, 'pose': {'translation': ['x', 'y', 'z'], 'angles': ['roll', 'pitch', 'yaw']}}],
        'parameters': params,
        'assumptions': ['Camera-relative panel pose with fixed assumed focal length, plate dimensions and principal point at image center.'],
    })
    result = fit(model, scene, Observations.model_validate({'items': rows}), {IMAGE: size}, FitOptions(starts=5))
    return scene, result


def main():
    photo = Image.open(PHOTO).convert('RGB')
    model = upper_board()
    write_json(HERE / 'control-geometry.json', model.model_dump(mode='json', exclude_defaults=True))
    draw = ImageDraw.Draw(photo)
    summary, fits, evidence = {}, {}, []
    for instance, pixels in PIXELS.items():
        rows = [{'image': IMAGE, 'instance': instance, 'component': 'BackrestProxy', 'feature': name, 'kind': 'point',
                 'pixels': [xy], 'source': 'vision_model', 'note': 'Independently inspection-picked from original JPEG pixel grid.'}
                for name, xy in zip(NAMES, pixels, strict=True)]
        evidence.extend(rows)
        (scene, result), (_, alt) = [solve(model, instance, rows, focal, photo.size) for focal in FOCALS]
        rmses = [fit_result['metrics']['rmse_px'][f'image:{IMAGE}'] for fit_result in (result, alt)]
        aa, bb = [Rotation.from_euler('xyz', [r['parameters'][key] for key in ('roll','pitch','yaw')]) for r in (result, alt)]
        rotations = math.degrees((aa.inv()*bb).magnitude())
        depth_span = abs(result['parameters']['y']-alt['parameters']['y'])
        summary[instance] = {'focalAssumptionsPx': FOCALS, 'rmsePx': rmses, 'rank': result['rank'],
                             'unknowns': result['unknowns'], 'rotationSensitivityDeg': rotations,
                             'cameraRelativeTranslationYChangeMm': depth_span}
        fits[instance] = {'scene': scene.model_dump(mode='json'), 'fit': result}
        for feature, points in outline_pixels(model, scene, result, photo.size):
            draw.line(points, fill='#00b8e3' if feature.startswith('back_') else '#cb60ff', width=2)
        for x, y in pixels:
            draw.ellipse((x-3, y-3, x+3, y+3), outline='#ffb52e', width=2)
    draw.rectangle((0, 0, photo.width, 51), fill='#fff')
    draw.text((12, 12), 'Upper-backrest control | yellow: inspected pixels | cyan: panel fit | purple: predicted seat', fill='#181818')
    photo.save(HERE / 'control-overlay.png')
    write_json(HERE / 'control-observations.json', {'version': 1, 'items': evidence})
    write_json(HERE / 'control-fit.json', {'summary': summary, 'fits': fits})
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
