"""CPU Z-buffer renders of final CAD tessellation."""

from collections import defaultdict
import math

import numpy as np
from PIL import Image, ImageDraw

from .cameras import project
from .geometry import transform
from .schema import Camera

PALETTE = [(170,110,65), (77,123,150), (142,148,94), (149,105,126), (178,149,95)]


def raster(parts, size, perspective=False):
    width, height = size
    depth = np.full((height, width), np.inf)
    image = np.full((height, width, 3), (245, 246, 248), dtype=np.uint8)
    for index, (vertices, xy, z, triangles) in enumerate(parts):
        color = np.array(PALETTE[index % len(PALETTE)])
        for tri in triangles:
            coords = xy[tri]
            depths = z[tri]
            if min(depths) <= 0 or not np.all(np.isfinite(coords)):
                continue
            lo = np.maximum(0, np.floor(coords.min(axis=0))).astype(int)
            hi = np.minimum([width-1, height-1], np.ceil(coords.max(axis=0))).astype(int)
            x0, y0 = lo
            x1, y1 = hi + 1
            if x1 <= x0 or y1 <= y0:
                continue
            a, b = coords[1:] - coords[0]
            determinant = a[0]*b[1]-a[1]*b[0]
            if abs(determinant) < 1e-8:
                continue
            gy, gx = np.ogrid[y0:y1, x0:x1]
            dx, dy = gx+0.5-coords[0,0], gy+0.5-coords[0,1]
            u = (dx*b[1]-dy*b[0])/determinant
            v = (dy*a[0]-dx*a[1])/determinant
            if perspective:
                inverse = (1-u-v)/depths[0] + u/depths[1] + v/depths[2]
                zi = 1/np.maximum(inverse, 1e-12)
            else:
                zi = depths[0] + u*(depths[1]-depths[0]) + v*(depths[2]-depths[0])
            region = depth[y0:y1, x0:x1]
            visible = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1+1e-6) & (zi < region)
            region[visible] = zi[visible]
            plane = vertices[tri]
            normal = np.cross(plane[1]-plane[0], plane[2]-plane[0])
            light = abs(normal @ np.array([-.36, -.57, .74]))/max(np.linalg.norm(normal), 1e-12)
            image[y0:y1, x0:x1][visible] = np.clip(color*(.57+.43*light),0,255).astype(np.uint8)
    return Image.fromarray(image), np.isfinite(depth)


def render(meshes, scene, parameters, sources, metrics, output, *, front_axis="positive_y"):
    output.mkdir()
    meshes = [(np.asarray(m["vertices"]), np.asarray(m["faces"])) for m in meshes]
    points = np.concatenate([vertices for vertices, _ in meshes])
    center = (points.max(axis=0)+points.min(axis=0))/2
    radius = max(np.linalg.norm(points-center, axis=1))
    size = (700, 600)
    front = {"positive_y":np.pi,"negative_y":0,"positive_x":np.pi/2,"negative_x":-np.pi/2}[front_axis]
    for name, yaw, elevation in (("front",front,0), ("side",front+np.pi/2,0), ("rear",front+np.pi,0),
                                 ("isometric",front-.69,.58)):
        direction = np.array([-np.sin(yaw)*np.cos(elevation), np.cos(yaw)*np.cos(elevation), -np.sin(elevation)])
        camera = Camera(projection="orthographic", position=tuple(center-direction*radius*3),
                        yaw=yaw, elevation=elevation, focal=260/max(radius,1e-6))
        parts = []
        for vertices, triangles in meshes:
            xy,z = project(vertices,camera,size,{})
            parts.append((vertices,xy,z,triangles))
        raster(parts,size)[0].save(output/f"{name}.png")

    residuals = defaultdict(list)
    for item in metrics["residuals"]:
        if not item.get("missing"):
            residuals[item["image"]].append(item)
    for image_id, camera in scene.cameras.items():
        with Image.open(sources[image_id]) as source:
            original = source.convert("RGB")
        size = original.size
        scale = min(1.,1400/max(size))
        small = tuple(max(1,round(n*scale)) for n in size)
        parts = []
        for instance in scene.instances:
            if instance.image != image_id:
                continue
            for vertices, triangles in meshes:
                world = transform(vertices, instance.pose, parameters)
                xy,z = project(world,camera,size,parameters)
                parts.append((world,xy*scale,z,triangles))
        scene_render, mask = raster(parts,small,camera.projection=="perspective")
        scene_render.save(output/f"{image_id}_matched.png")
        overlay = original.resize(small)
        overlay.paste(Image.blend(overlay,scene_render,0.28), mask=Image.fromarray(mask))
        overlay.save(output/f"{image_id}_overlay.png")
        draw = ImageDraw.Draw(overlay)
        for instance in scene.instances:
            if instance.image == image_id and instance.visible_mask:
                points = [tuple(p*scale for p in xy) for xy in instance.visible_mask]
                draw.line(points+points[:1],fill="#75bf74",width=2)
        for row in residuals[image_id]:
            if row["kind"] == "curve":
                draw.line([tuple(p*scale for p in xy) for xy in row["curve"]], fill="#54e4e6", width=2)
            for before, after in zip(row["pixels"],row["projected"]):
                x,y = np.asarray(before)*scale
                x2,y2 = np.asarray(after)*scale
                if all(math.isfinite(v) and abs(v) < 1e6 for v in (x,y,x2,y2)):
                    draw.line((x,y,x2,y2),fill="#f14157")
                    draw.ellipse((x-2,y-2,x+2,y+2),fill="#f7b134")
                    draw.ellipse((x2-2,y2-2,x2+2,y2+2),fill="#54e4e6")
        overlay.save(output/f"{image_id}_comparison.png")
