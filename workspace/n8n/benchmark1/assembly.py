"""Describe the assembly for photo fitting and rebuild it in FreeCAD."""

import argparse
import json
from math import isclose, pi
from pathlib import Path

from views3d.cad import build as build_cad
from views3d.geometry import derived_values
from views3d.jobs import put
from views3d.schema import Geometry, Parameter

from drawing import create_drawing_source, render_build


SOLIDS = Path(__file__).with_name("solids.json")
DERIVED = {
    "half_width": "seat_width/2",
    "half_depth": "seat_depth/2",
    "support_rake_rad": f"support_rake_deg*{pi}/180",
    "support_slope": "sin(support_rake_rad)/cos(support_rake_rad)",
    "rail_top_setback": "rail_end_setback-rail_height*support_slope",
    "gusset_tip_offset": "gusset_drop*support_slope",
}
SHAPES = {
    "plate": {"op": "box", "size": ["seat_width", "seat_depth", "seat_thickness"]},
    "rail": {
        "op": "extrude",
        "outline": [[0, "rail_top_setback", 0], [0, "seat_depth-rail_top_setback", 0],
                    [0, "seat_depth-rail_end_setback", "-rail_height"], [0, "rail_end_setback", "-rail_height"]],
        "vector": ["rail_width", 0, 0],
    },
    "apron": {"op": "box", "size": ["seat_width", "apron_depth", "rail_height-seat_thickness"]},
    "gusset": {
        "op": "extrude",
        "outline": [[0, 0, 0], [0, "gusset_length", 0], [0, "gusset_tip_offset", "-gusset_drop"]],
        "vector": ["rail_width", 0, 0],
    },
}
PLACEMENTS = {
    "SeatPlate": ("-half_width", "-half_depth", "-seat_thickness"),
    "LeftRail": ("-half_width-rail_width", "-half_depth", 0),
    "FrontApron": ("-half_width", "half_depth-apron_depth", "-rail_height"),
    "LeftRearGusset": ("-half_width-rail_width", "-half_depth+rail_end_setback", "-rail_height"),
}
MIRRORS = {
    "RightRail": ("LeftRail", (1, 0, 0)),
    "RearApron": ("FrontApron", (0, 1, 0)),
    "RightRearGusset": ("LeftRearGusset", (1, 0, 0)),
    "LeftFrontGusset": ("LeftRearGusset", (0, 1, 0)),
    "RightFrontGusset": ("RightRearGusset", (0, 1, 0)),
}
CONTACTS = [
    ("SeatPlate", "LeftRail"), ("SeatPlate", "RightRail"), ("SeatPlate", "FrontApron"), ("SeatPlate", "RearApron"),
    ("FrontApron", "LeftRail"), ("FrontApron", "RightRail"), ("RearApron", "LeftRail"), ("RearApron", "RightRail"),
    ("LeftRearGusset", "LeftRail"), ("RightRearGusset", "RightRail"),
    ("LeftFrontGusset", "LeftRail"), ("RightFrontGusset", "RightRail"),
]


def line(start, end):
    return {"kind": "line", "points": [start, end]}


def translate(point, offset):
    return [d if p == 0 else p if d == 0 else f"({p})+({d})" for p, d in zip(point, offset, strict=True)]


def solid_nodes(name, shape, placement):
    if shape["op"] == "box":
        return {name: {"op": "box", "origin": placement, "size": shape["size"]}}
    if shape["op"] == "extrude":
        profile = name + "Profile"
        points = [translate(p, placement) for p in shape["outline"]]
        segments = [line(a, b) for a, b in zip(points, points[1:] + points[:1])]
        return {profile: {"op": "profile", "segments": segments},
                name: {"op": "extrude", "profile": profile, "vector": shape["vector"]}}
    raise ValueError(f"Unsupported primitive {shape['op']!r} in solid {name!r}")


def compile_geometry(solids, overrides=None, *, lock_dimensions=False):
    definitions = solids["solids"]
    assembled = PLACEMENTS.keys() | MIRRORS.keys()
    if definitions.keys() != assembled or PLACEMENTS.keys() & MIRRORS.keys():
        raise ValueError("Place or mirror each named solid exactly once in assembly.py")
    parameters = {name: Parameter(initial=p["initial"], lower=p["min"], upper=p["max"])
                  for name, p in solids["parameters"].items()}
    for name, value in (overrides or {}).items():
        if name not in parameters or parameters[name].lower == parameters[name].upper:
            raise ValueError(f"{name!r} is not an adjustable dimension")
        if type(value) not in (int, float):
            raise ValueError(f"{name!r} requires a numeric value in {solids['parameters'][name]['unit']}")
        parameters[name] = Parameter.model_validate({**parameters[name].model_dump(), "initial": value})
    if lock_dimensions:
        parameters = {name: Parameter(initial=p.initial, lower=p.initial, upper=p.initial)
                      for name, p in parameters.items()}

    nodes = {}
    for name, solid in definitions.items():
        shape = solid["shape"]
        if name in MIRRORS:
            source, normal = MIRRORS[name]
            if source not in definitions or definitions[source]["shape"] != shape:
                raise ValueError(f"Mirror {name!r} requires a solid of the same shape")
            nodes[name] = {"op": "mirror", "source": source, "normal": normal}
        else:
            nodes.update(solid_nodes(name, SHAPES[shape], PLACEMENTS[name]))

    features = {}
    for name, group in solids.get("features", {}).items():
        if name not in PLACEMENTS:
            raise ValueError(f"Define fitting features on a translated source solid, such as the source for {name!r}")
        points = {key: translate(p, PLACEMENTS[name]) for key, p in group["points"].items()}
        for key, point in points.items():
            if key in features:
                raise ValueError(f"Duplicate fitting feature {key!r}")
            features[key] = {"component": name, "point": point}
        for key, (start, end) in group["edges"].items():
            if key in features:
                raise ValueError(f"Duplicate fitting feature {key!r}")
            features[key] = {"component": name, "curve": [line(points[start], points[end])]}

    return Geometry.model_validate({
        "frame": solids["frame"], "scale": solids["scale"], "parameters": parameters,
        "derived": DERIVED, "nodes": nodes,
        "components": {name: name for name in definitions},
        "features": features, "expected_contacts": CONTACTS,
    })


def geometry(overrides=None, *, lock_dimensions=False, solids=None):
    """Return the bounded design, optionally at a new seed or with shape frozen."""
    if solids is None:
        solids = json.loads(SOLIDS.read_bytes())
    return compile_geometry(solids, overrides, lock_dimensions=lock_dimensions)


def fitted_dimensions(result, parameters):
    """Extract the shared shape values from a fit that also includes cameras and poses."""
    if not isinstance(result, dict) or not isinstance(result.get("parameters"), dict):
        raise ValueError("The fit result must contain an object of parameter values")
    values = result["parameters"]
    overrides = {}
    for name, spec in parameters.items():
        value = values.get(name)
        if type(value) not in (int, float):
            raise ValueError(f"Fit result is missing a numeric value for {name!r}")
        if spec["min"] < spec["max"]:
            overrides[name] = value
        elif not isclose(value, spec["initial"], rel_tol=0, abs_tol=1e-8):
            raise ValueError(f"Fixed dimension {name!r} differs from solids.json. Use the same solids file as the fit.")
    return overrides


def build(output, overrides=None, *, fit_result=None):
    """Generate validated CAD files and an annotated drawing in a new directory."""
    solids = json.loads(SOLIDS.read_bytes())
    if fit_result is not None:
        if overrides is not None:
            raise ValueError("Supply either dimension overrides or a fit result")
        overrides = fitted_dimensions(fit_result, solids["parameters"])
    design = geometry(overrides, solids=solids)
    values = derived_values(design, {name: p.initial for name, p in design.parameters.items()})
    report = build_cad(design, values, output)
    if not report["valid"]:
        raise ValueError(f"FreeCAD validation failed. See {output / 'cad_report.json'}.")
    put(output / "fit-geometry.json", design.model_dump(mode="json", exclude_defaults=True))
    create_drawing_source(output, solids)
    render_build(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    spec = commands.add_parser("geometry", help="Print the compiled views3d geometry as JSON.")
    spec.add_argument("--lock-dimensions", action="store_true", help="Freeze all shape parameters for pose registration.")
    spec.add_argument("--output", type=Path, help="Write the generated geometry to this file.")
    native = commands.add_parser("build", help="Build editable CAD and render the annotated drawing.")
    native.add_argument("--output", type=Path, required=True, help="New output directory.")
    build_inputs = native.add_mutually_exclusive_group()
    build_inputs.add_argument("--fit-result", type=Path, help="A views3d fit.json file from the selected fit.")
    for command in (spec, build_inputs):
        command.add_argument("--dimensions", type=Path, help="JSON object of adjustable parameter names and values.")
    args = parser.parse_args()
    try:
        overrides = json.loads(args.dimensions.read_bytes()) if args.dimensions else {}
        if not isinstance(overrides, dict):
            raise ValueError("Dimensions must be a JSON object.")
        if args.command == "geometry":
            design = geometry(overrides, lock_dimensions=args.lock_dimensions)
            if args.output:
                if args.output.resolve() == SOLIDS.resolve():
                    raise ValueError("Write compiled geometry to a separate destination, such as fit-geometry.json")
                put(args.output, design.model_dump(mode="json", exclude_defaults=True))
            else:
                print(design.model_dump_json(indent=2, exclude_defaults=True))
        else:
            result = json.loads(args.fit_result.read_bytes()) if args.fit_result else None
            if args.fit_result and result is None:
                raise ValueError("The fit result must contain an object of parameter values")
            report = build(args.output, overrides if args.dimensions else None, fit_result=result)
            print(json.dumps(report, indent=2, allow_nan=False))
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(2, f"assembly: {exc}\n")


if __name__ == "__main__":
    main()
