"""Render a validated assembly with its configured views and callouts."""

import argparse
import json
from functools import lru_cache
from hashlib import file_digest
from math import radians
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

from views3d.cameras import project
from views3d.jobs import put
from views3d.render import raster
from views3d.schema import Camera, Geometry


INK = "#172b39"
LINE = "#516572"
FIT = "#006b61"
RAKE = "#245a81"
FILL = "#e5edf0"
PANEL_SIZE = (766, 405)
VIEW_SIZE = (718, 320)
CAD_INPUTS = ("design.FCStd", "mesh.json", "cad_request.json", "fit-geometry.json")
DRAWING_FILES = ("design-annotated.png", "design-preview.png")


@lru_cache(maxsize=12)
def font(size, bold=False):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def label(draw, point, text, *, size=19, bold=False, fill=INK, anchor="lt"):
    draw.text(tuple(point), text, font=font(size, bold), fill=fill, anchor=anchor)


def panel(title):
    image = Image.new("RGB", PANEL_SIZE, "white")
    draw = ImageDraw.Draw(image)
    label(draw, (24, 21), title, size=27, bold=True)
    return image, draw


def outline(draw, points):
    draw.polygon(points, fill=FILL, outline=INK, width=2)


def dimension(draw, start, end, offset, caption, *, color=LINE, text_at=None):
    """Draw perpendicular extension lines, a dimension line, and its label."""
    a, b = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    axis = b - a
    span = float(np.linalg.norm(axis))
    along = axis / span if span > 0 else np.array([1., 0.])
    across = np.array([-along[1], along[0]])
    shift = across * offset
    p, q = a + shift, b + shift
    extension = across * (5 if offset >= 0 else -5)
    for source, target in ((a, p), (b, q)):
        draw.line([tuple(source), tuple(target + extension)], fill=color, width=1)
    short = span < 32
    overrun = 13 if short else 0
    draw.line([tuple(p - overrun * along), tuple(q + overrun * along)], fill=color, width=2)
    if span:
        for tip, direction in ((p, along), (q, -along)):
            base = tip + direction * (-8 if short else 8)
            draw.polygon([tuple(tip), tuple(base + 3.5 * across), tuple(base - 3.5 * across)], fill=color)
    if text_at is not None:
        label(draw, text_at, caption, fill=color)
    elif abs(along[0]) > abs(along[1]):
        label(draw, (p+q)/2 + [0, -8], caption, fill=color, anchor="mb")
    else:
        label(draw, (p+q)/2 + [12, 0], caption, fill=color, anchor="lm")


def badge(draw, at, number):
    x, y = at
    radius = 15
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill="white", outline=INK, width=2)
    label(draw, (x, y), str(number), size=16, bold=True, anchor="mm")


def rake_mark(draw, start, end, caption, text_at):
    a, b = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    offset = b - a
    vertical = 90 if offset[1] > 0 else -90
    angle = float(np.degrees(np.arctan2(offset[1], offset[0])))
    radius = np.linalg.norm(offset) * .78
    draw.line([tuple(a), (a[0], b[1])], fill="#96a6af", width=1)
    draw.line([tuple(a), tuple(b)], fill=RAKE, width=2)
    draw.arc((a[0]-radius, a[1]-radius, a[0]+radius, a[1]+radius),
             *sorted((vertical, angle)), fill=RAKE, width=2)
    label(draw, text_at, caption, fill=RAKE)


def assembly_view(meshes, yaw, elevation, *, scale=None, numbers=None, size=VIEW_SIZE):
    vertices = [np.asarray(mesh["vertices"]) for mesh in meshes]
    whole = np.concatenate(vertices)
    center = (whole.max(axis=0) + whole.min(axis=0)) / 2
    direction = np.array([-np.sin(yaw)*np.cos(elevation), np.cos(yaw)*np.cos(elevation), -np.sin(elevation)])
    distance = 3 * np.max(np.ptp(whole, axis=0))
    camera = Camera(projection="orthographic", position=tuple(center-direction*distance),
                    yaw=yaw, elevation=elevation, focal=1, center=(0, 0))
    bounds, _ = project(whole, camera, size, {})
    if scale is None:
        scale = min((width-55)/span for width, span in zip(size, np.ptp(bounds, axis=0)))
    screen_center = np.asarray(size)/2 - scale*(bounds.max(axis=0) + bounds.min(axis=0))/2
    camera = camera.model_copy(update={"focal": scale, "center": tuple(screen_center)})
    parts = []
    for mesh, points in zip(meshes, vertices):
        pixels, depth = project(points, camera, size, {})
        parts.append((points, pixels, depth, np.asarray(mesh["faces"])))
    rendered, mask = raster(parts, size)
    result = Image.composite(rendered, Image.new("RGB", size, "white"), Image.fromarray(mask))
    if numbers is None:
        return result

    # Omit each solid once to locate only pixels where it is visible. Keeping its
    # entry in the list preserves the renderer's colors on all the other solids.
    pixels = np.asarray(rendered)
    spots = []
    for i, mesh in enumerate(meshes):
        without = parts.copy()
        without[i] = (*parts[i][:3], parts[i][3][:0])
        other, other_mask = raster(without, size)
        visible = np.argwhere((mask != other_mask) | np.any(pixels != np.asarray(other), axis=2))
        if visible.size:
            visible_center = visible.mean(axis=0)
            point = visible[np.argmin(np.sum((visible-visible_center)**2, axis=1))]
            spots.append((numbers[mesh["part"]], *point[::-1]))
    if elevation < 0:
        draw = ImageDraw.Draw(result)
        for number, x, y in spots:
            badge(draw, (x, y), number)
        return result

    draw = ImageDraw.Draw(result)
    for left in (True, False):
        group = sorted((entry for entry in spots if (entry[1] < size[0]/2) == left), key=lambda entry: entry[2])
        previous = -16
        for index, (number, x, y) in enumerate(group):
            label_x = 24 if left else size[0]-24
            label_y = min(max(y, previous+34), size[1]-18-34*(len(group)-1-index))
            draw.line((x, y, label_x, label_y), fill=LINE, width=1)
            draw.ellipse((x-2, y-2, x+2, y+2), fill=INK)
            badge(draw, (label_x, label_y), number)
            previous = label_y
    return result


def view_panel(view, meshes, numbers, scale):
    image, _ = panel(view["label"])
    projected = assembly_view(meshes, radians(view["yaw_deg"]), radians(view["elevation_deg"]),
                              scale=scale if view["common_scale"] else None, numbers=numbers)
    image.paste(projected, (24, 62))
    return image


def plate_detail(draw, v, caption, notes, color):
    w, d, t = (v[k] for k in ("width", "depth", "thickness"))
    scale = min(335/w, 220/d)
    left, top = 88, 125
    right, bottom = left+w*scale, top+d*scale
    x, y = 484, 208
    height = max(t*scale, 7)

    outline(draw, [(left, top), (right, top), (right, bottom), (left, bottom)])
    dimension(draw, (left, top), (right, top), -23, caption("width"), color=color("width"))
    dimension(draw, (right, top), (right, bottom), -28, caption("depth"), color=color("depth"))
    label(draw, (left, bottom+12), notes["plan"], size=15)
    outline(draw, [(x, y), (x+114, y), (x+114, y+height), (x, y+height)])
    dimension(draw, (x+114, y), (x+114, y+height), -16, caption("thickness"), color=color("thickness"))
    label(draw, (x, y+height+13), notes["section"], size=15)


def rail_detail(draw, v, caption, notes, color):
    d, w, h = (v[k] for k in ("depth", "width", "height"))
    rear_top, end = (v[k] for k in ("top_setback", "end_setback"))
    scale = min(484/d, 82/h)
    left, top = 111, 157
    bottom = top+h*scale
    front_datum = left+d*scale
    back_top, back_bottom = left+rear_top*scale, left+end*scale
    front_top, front_bottom = front_datum-rear_top*scale, front_datum-end*scale
    x, y, section_scale = 235, 280, min(116/w, 82/h)

    outline(draw, [(back_top, top), (front_top, top), (front_bottom, bottom), (back_bottom, bottom)])
    for datum in (left, front_datum):
        draw.line((datum, top-7, datum, bottom+25), fill="#96a6af", width=1)
    rake_mark(draw, (back_bottom, bottom), (back_top, top), caption("rake"), (back_bottom+16, top-26))
    dimension(draw, (front_bottom, bottom), (front_datum, bottom), 28, caption("end_setback"),
              color=color("end_setback"), text_at=(front_bottom-148, bottom+43))
    dimension(draw, (front_bottom, top), (front_bottom, bottom), -55, caption("height"), color=color("height"))
    label(draw, (left, bottom+10), notes["rear"], size=15)
    label(draw, (front_datum, top-28), notes["front"], size=15, anchor="mt")
    outline(draw, [(x, y), (x+w*section_scale, y), (x+w*section_scale, y+h*section_scale), (x, y+h*section_scale)])
    dimension(draw, (x, y+h*section_scale), (x+w*section_scale, y+h*section_scale), 24, caption("width"),
              color=color("width"), text_at=(x+w*section_scale+12, y+h*section_scale+13))
    label(draw, (x, y-21), notes["section"], size=15)


def apron_detail(draw, v, caption, notes, color):
    w, d = v["width"], v["depth"]
    scale = min(440/w, 108/d)
    left, top = 95, 140
    right, bottom = left+w*scale, top+d*scale

    outline(draw, [(left, top), (right, top), (right, bottom), (left, bottom)])
    dimension(draw, (right, top), (right, bottom), -27, caption("depth"), color=color("depth"))
    label(draw, (left, bottom+16), notes["plan"], size=16)


def gusset_detail(draw, v, caption, notes, color):
    length, drop, tip = (v[k] for k in ("length", "drop", "tip_offset"))
    width = v["width"]
    scale = min(290/length, 180/drop)
    left, top = 94, 139
    right, bottom, tip_x = left+length*scale, top+drop*scale, left+tip*scale
    x, y = 524, 159
    cross = min(161/width, 135/(v["height"]+drop))
    end = x+width*cross
    joint = y+v["height"]*cross

    outline(draw, [(left, top), (right, top), (tip_x, bottom)])
    dimension(draw, (left, top), (right, top), -24, caption("length"), color=color("length"))
    dimension(draw, (tip_x, top), (tip_x, bottom), tip_x-left+43, caption("drop"),
              color=color("drop"), text_at=(72, bottom+38))
    rake_mark(draw, (left, top), (tip_x, bottom), caption("rake"), (tip_x+20, bottom+15))
    outline(draw, [(x, y), (end, y), (end, joint), (x, joint)])
    draw.rectangle((x, joint, end, joint+drop*cross), outline=INK, width=2)
    dimension(draw, (x, y), (end, y), -23, caption("width"), color=color("width"))
    label(draw, (x, joint+drop*cross+15), notes["section"], size=15)


DETAIL_LAYOUTS = {"plate": plate_detail, "rail": rail_detail, "apron": apron_detail, "gusset": gusset_detail}


def detail_panel(detail, values, adjustable):
    image, draw = panel(detail["label"])
    references = detail["values"]
    local_values = {name: values[parameter] for name, parameter in references.items()}

    def caption(name):
        return detail["captions"][name].format(value=local_values[name])

    def color(name):
        return FIT if references[name] in adjustable else LINE

    DETAIL_LAYOUTS[detail["layout"]](draw, local_values, caption, detail["notes"], color)
    return image


def grid_position(index, top):
    return (42 + (index % 2)*790, top + (index//2)*429)


def render_drawing(meshes, values, solids, parameters):
    drawing = solids["drawing"]
    views = drawing["views"]
    details = drawing["details"]
    part_names = solids["solids"]
    numbers = {name: number for number, name in enumerate(part_names, 1)}
    legend_top = 125 + 429*((len(views)+1)//2)
    legend_rows = (len(numbers)+2)//3
    legend_height = 17 + 47*legend_rows
    detail_top = legend_top + legend_height + 24
    height = detail_top + 429*((len(details)+1)//2) + 18
    image = Image.new("RGB", (1640, height), "#eef2f4")
    draw = ImageDraw.Draw(image)
    label(draw, (42, 34), solids["title"], size=42, bold=True)
    bounds = parameters[drawing["range_parameter"]]
    subtitle = drawing["subtitle"].format(min=bounds.lower, max=bounds.upper)
    label(draw, (44, 87), subtitle, size=19)
    span = np.ptp(np.concatenate([m["vertices"] for m in meshes]), axis=0)
    scale = min((VIEW_SIZE[0]-140)/max(span[0], span[1]), (VIEW_SIZE[1]-45)/span[1])
    for index, view in enumerate(views):
        image.paste(view_panel(view, meshes, numbers, scale), grid_position(index, 125))

    draw.rectangle((42, legend_top, 1598, legend_top+legend_height), fill="white")
    for name, number in numbers.items():
        column, row = divmod(number-1, legend_rows)
        x, y = 77+column*518, legend_top+32+row*47
        badge(draw, (x, y), number)
        label(draw, (x+30, y), part_names[name]["label"], size=22, anchor="lm")
    adjustable = {name for name, p in parameters.items() if p.lower < p.upper}
    for index, detail in enumerate(details):
        image.paste(detail_panel(detail, values, adjustable), grid_position(index, detail_top))
    return image


def drawing_fingerprints(directory):
    fingerprints = {}
    for name in CAD_INPUTS:
        with (directory / name).open("rb") as artifact:
            fingerprints[name] = file_digest(artifact, "sha256").hexdigest()
    return fingerprints


def create_drawing_source(directory, solids):
    """Record the CAD and drawing inputs for this build only."""
    put(directory / "drawing-source.json", {
        "cad_inputs": drawing_fingerprints(directory),
        "layout": {key: solids[key] for key in ("title", "drawing", "solids")},
    })


def verify_drawing_source(directory, expected):
    if drawing_fingerprints(directory) != expected:
        raise ValueError("Build inputs changed. Rebuild the FreeCAD model and views together with assembly.py build.")


def render_build(directory):
    source_path = directory / "drawing-source.json"
    if not source_path.is_file():
        raise ValueError("This directory has no drawing source record. Regenerate it with assembly.py build in a new directory.")
    source = json.loads(source_path.read_bytes())
    expected = source["cad_inputs"]
    verify_drawing_source(directory, expected)
    values = json.loads((directory / "cad_request.json").read_bytes())["parameters"]
    geometry = Geometry.model_validate_json((directory / "fit-geometry.json").read_bytes())
    meshes = json.loads((directory / "mesh.json").read_bytes())
    layout = source["layout"]
    views = layout["drawing"]["views"]
    view = next((view for view in views if view.get("preview")), views[0])
    annotated = render_drawing(meshes, values, layout, geometry.parameters)
    preview = assembly_view(meshes, radians(view["yaw_deg"]), radians(view["elevation_deg"]), size=(640, 500))
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("FreeCAD SHA-256", expected["design.FCStd"])
    with TemporaryDirectory(dir=directory, prefix=".drawing-") as temporary:
        staging = Path(temporary)
        for name, image in zip(DRAWING_FILES, (annotated, preview), strict=True):
            image.save(staging / name, optimize=True, pnginfo=metadata)
        verify_drawing_source(directory, expected)
        for name in DRAWING_FILES:
            (staging / name).replace(directory / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path, help="Directory created by assembly.py build.")
    args = parser.parse_args()
    try:
        render_build(args.build)
        for name in DRAWING_FILES:
            print(args.build / name)
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f"drawing: {exc}\n")


if __name__ == "__main__":
    main()
