"""Trusted FreeCAD console program. Reads numeric data, never user programs."""

import itertools
import json
import math
import os
from pathlib import Path
import traceback

import FreeCAD as App
import Mesh
import MeshPart
import Part
import Sketcher  # Registers Sketcher::SketchObject in the headless console.

V = App.Vector


def curve(kind, points):
    if kind == "line":
        return Part.LineSegment(*points)
    if kind == "arc":
        return Part.Arc(*points)
    if kind == "bezier":
        obj = Part.BezierCurve()
        obj.setPoles(points)
        return obj.toBSpline()
    obj = Part.BSplineCurve()
    interior = len(points)-4
    obj.buildFromPolesMultsKnots(points, [4]+[1]*interior+[4],
                                [i/(interior+1) for i in range(interior+2)], False, 3)
    return obj


def sketch(doc, name, segments):
    points = [V(*p) for segment in segments for p in segment["points"]]
    origin = points[0]
    axis = next((p-origin for p in points[1:] if (p-origin).Length > 1e-8), None)
    if axis is None:
        raise ValueError(f"{name} has no extent")
    cross = next((axis.cross(p-origin) for p in points[1:] if axis.cross(p-origin).Length > 1e-8), None)
    if cross is None:
        raise ValueError(f"{name} has no plane")
    rotation = App.Rotation(axis, cross.cross(axis), cross, "ZXY")
    inv = rotation.inverted()
    sk = doc.addObject("Sketcher::SketchObject", name)
    sk.Placement = App.Placement(origin, rotation)
    for segment in segments:
        positions = [inv.multVec(V(*p)-origin) for p in segment["points"]]
        if any(abs(p.z) > 1e-6 for p in positions):
            raise ValueError(f"{name} is not planar")
        sk.addGeometry(curve(segment["kind"], [V(p.x, p.y, 0) for p in positions]), False)
    return sk


def solid_report(shape):
    solids = shape.Solids
    return {"valid": not shape.isNull() and bool(shape.isValid()), "solid_count": len(solids),
            "closed": bool(solids) and all(s.isClosed() and s.isValid() and s.Volume > 1e-7 for s in solids),
            "volume_mm3": float(shape.Volume)}


def make_object(doc, name, entry, objects):
    op = entry["op"]
    if op in {"box", "cylinder"}:
        obj = doc.addObject("Part::Box" if op == "box" else "Part::Cylinder", name)
        if op == "box":
            obj.Length, obj.Width, obj.Height = entry["size"]
        else:
            obj.Radius, obj.Height = entry["radius"], entry["height"]
        obj.Placement = App.Placement(V(*entry["origin"]), App.Rotation())
        return obj
    if op == "profile":
        return sketch(doc, name, entry["segments"])
    if op == "path":
        # Planar path remains editable as a sketch, spatial path has a frozen wire.
        try:
            return sketch(doc, name, entry["segments"])
        except ValueError:
            partial = doc.getObject(name)
            if partial is not None:
                doc.removeObject(partial.Name)
            obj = doc.addObject("Part::Feature", name)
            obj.Shape = Part.Wire([curve(s["kind"], [V(*p) for p in s["points"]]).toShape()
                                   for s in entry["segments"]])
            return obj
    if op == "extrude":
        obj = doc.addObject("Part::Extrusion", name)
        obj.Base = objects[entry["profile"]]
        obj.Dir = V(*entry["vector"])
        obj.Solid = True
        return obj
    if op == "revolve":
        obj = doc.addObject("Part::Revolution", name)
        obj.Source = objects[entry["profile"]]
        obj.Axis = V(*entry["axis"])
        obj.Base = V(*entry["origin"])
        obj.Angle = entry["angle"]
        obj.Solid = True
        return obj
    if op == "loft":
        obj = doc.addObject("Part::Loft", name)
        obj.Sections = [objects[source] for source in entry["profiles"]]
        obj.Solid = True
        return obj
    if op == "sweep":
        obj = doc.addObject("Part::Sweep", name)
        obj.Sections = [objects[entry["profile"]]]
        obj.Spine = (objects[entry["path"]], [])
        obj.Solid = True
        return obj
    if op in {"union", "intersection", "subtract"}:
        obj = doc.addObject({"union": "Part::Fuse", "intersection": "Part::Common", "subtract": "Part::Cut"}[op], name)
        obj.Base, obj.Tool = objects[entry["left"]], objects[entry["right"]]
        obj.Refine = True
        return obj
    if op == "mirror":
        obj = doc.addObject("Part::Mirroring", name)
        obj.Source = objects[entry["source"]]
        obj.Base, obj.Normal = V(*entry["point"]), V(*entry["normal"])
        return obj
    if op in {"transform", "repeat"}:
        source = objects[entry["source"]]
        if op == "transform":
            x, y, z = (math.degrees(v) for v in entry["pose"]["angles"])
            rotation = App.Rotation(V(0,0,1), z)*App.Rotation(V(0,1,0), y)*App.Rotation(V(1,0,0), x)
            delta = App.Placement(V(*entry["pose"]["translation"]), rotation)
            linked = doc.addObject("App::Link", name)
            linked.setLink(source)
            linked.LinkPlacement = delta.multiply(source.Placement)
            return linked
        links = []
        for i in range(entry["count"]):
            linked = doc.addObject("App::Link", f"{name}_copy")
            linked.setLink(source)
            linked.LinkPlacement = App.Placement(V(*entry["step"])*i, App.Rotation()).multiply(source.Placement)
            links.append(linked)
        obj = doc.addObject("Part::Compound", name)
        obj.Links = links
        return obj
    raise ValueError(f"Unknown operation {op}")


def build(request, directory):
    doc = App.newDocument("Reconstruction")
    design = doc.addObject("App::Part", "Design")
    design.Label = "Shared reconstructed design"
    info = doc.addObject("App::FeaturePython", "FitMetadata")
    info.addProperty("App::PropertyString", "ScaleAssumption")
    info.ScaleAssumption = request["scale"]["note"]
    info.addProperty("App::PropertyString", "ModelFrame")
    info.ModelFrame = request["frame"]
    info.addProperty("App::PropertyString", "FittedDimensions")
    info.FittedDimensions = json.dumps(request["parameters"], sort_keys=True)
    objects = {}
    counts = {}
    for name, entry in request["nodes"].items():
        obj = make_object(doc, "Node_" + name, entry, objects)
        objects[name] = obj
        op = entry["op"]
        if op != "transform":
            design.addObject(obj)
        doc.recompute()
        if op in {"profile", "path"}:
            if obj.Shape.isNull() or len(obj.Shape.Wires) != 1 or (op == "profile" and not obj.Shape.Wires[0].isClosed()):
                raise ValueError(f"{name} did not create one valid {'closed ' if op == 'profile' else ''}wire")
        else:
            expected = (entry["count"]*counts[entry["source"]] if op == "repeat" else
                        counts[entry["source"]] if op in {"transform", "mirror"} else 1)
            report = solid_report(obj.Shape)
            if not report["valid"] or not report["closed"] or report["solid_count"] != expected:
                raise ValueError(f"{name} ({op}) did not create {expected} valid solid(s): {report}")
            counts[name] = expected

    parts = {label: objects[node] for label, node in request["components"].items()}
    ideal_counts = {label: counts[node] for label, node in request["components"].items()}
    names = {label: obj.Name for label, obj in parts.items()}
    for label, obj in parts.items():
        obj.Label = label
    doc.recompute()
    for obj in doc.Objects:
        if obj.TypeId != "App::Part":
            obj.Visibility = obj.Name in names.values()

    shapes = {name: obj.Shape for name, obj in parts.items()}
    report = {name: solid_report(shape) for name, shape in shapes.items()}
    declared = {frozenset(pair) for pair in request["allowed_overlaps"]}
    contacts, overlaps = [], []
    for (a, shape_a), (b, shape_b) in itertools.combinations(shapes.items(), 2):
        if shape_a.BoundBox.intersect(shape_b.BoundBox):
            common = float(shape_a.common(shape_b).Volume)
            if common > 0.01:
                overlaps.append({"parts": [a,b], "volume_mm3": common, "allowed": frozenset((a,b)) in declared})
        distance = float(shape_a.distToShape(shape_b)[0])
        if distance <= 0.1:
            contacts.append({"parts": [a,b], "gap_mm": distance})
    for name, shape in shapes.items():
        for a, b in itertools.combinations(shape.Solids, 2):
            common = float(a.common(b).Volume)
            if common > 0.01:
                overlaps.append({"parts": [name,name], "volume_mm3": common, "allowed": False})
    contact_pairs = {frozenset(item["parts"]) for item in contacts}
    missing_contacts = [pair for pair in request["expected_contacts"] if frozenset(pair) not in contact_pairs]
    compound = Part.Compound(list(shapes.values()))
    native = directory/"design.FCStd"
    step = directory/"design.step"
    stl = directory/"design.stl"
    doc.saveAs(str(native))
    Part.export(list(parts.values()), str(step))
    mesh = MeshPart.meshFromShape(Shape=compound, LinearDeflection=0.35, AngularDeflection=0.15, Relative=False)
    mesh.write(str(stl))
    meshes = []
    total_triangles = 0
    for name, shape in shapes.items():
        vertices, faces = shape.tessellate(0.35)
        total_triangles += len(faces)
        if total_triangles > 320_000:
            raise ValueError("CAD tessellation exceeds triangle limit")
        meshes.append({"part": name, "vertices": [[v.x,v.y,v.z] for v in vertices], "faces": faces})

    App.closeDocument(doc.Name)
    reopened = App.openDocument(str(native))
    reopened.recompute()
    reread = {label: solid_report(reopened.getObject(name).Shape) for label, name in names.items()}
    App.closeDocument(reopened.Name)
    native_valid = all(data["valid"] and data["closed"] and data["solid_count"] == ideal_counts[name]
                       and math.isclose(data["volume_mm3"], report[name]["volume_mm3"], rel_tol=1e-6)
                       for name, data in reread.items())
    step_shape = Part.Shape()
    step_shape.read(str(step))
    step_report = solid_report(step_shape)
    count = sum(ideal_counts.values())
    step_valid = (step_report["valid"] and step_report["closed"] and step_report["solid_count"] == count
                  and math.isclose(step_report["volume_mm3"], compound.Volume, rel_tol=1e-5))
    facets = Mesh.Mesh(str(stl)).CountFacets
    bbox = compound.BoundBox
    valid = native_valid and step_valid and facets > 0 and not missing_contacts and all(
        item["allowed"] for item in overlaps)
    (directory/"mesh.json").write_text(json.dumps(meshes))
    return {"valid": bool(valid), "freecad": list(App.Version()), "occt": Part.OCC_VERSION,
            "components": report, "solid_count": count, "native_reopen_valid": bool(native_valid),
            "native_components": reread, "step_valid": bool(step_valid), "step": step_report,
            "stl_facets": facets, "contacts": contacts, "missing_contacts": missing_contacts,
            "overlaps": overlaps, "bounds_mm": [bbox.XLength,bbox.YLength,bbox.ZLength],
            "mesh_kind": "compound tessellation of separate solids",
            "contact_tolerance_mm": 0.1, "overlap_tolerance_mm3": 0.01,
            "editability": "Native operation properties and editable planar sketches. Fitted dimensions stored as metadata. Spatial sweep wires are frozen."}


if __name__ == "__main__":
    output = Path(os.environ["VIEWS3D_CAD_OUTPUT"])
    try:
        job = json.loads((output/"cad_request.json").read_text())
        record = build(job, output)
    except Exception as exc:
        traceback.print_exc()
        record = {"valid": False, "error": str(exc)}
    (output/"cad_report.json").write_text(json.dumps(record, indent=2))
