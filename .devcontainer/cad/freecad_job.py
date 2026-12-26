"""Executed by the in-container FreeCAD Python console with one validated job."""

import json
import os

import FreeCAD as App
import Import
import Part


def load_shapes(filename, doc):
    if filename.lower().endswith(".fcstd"):
        loaded = App.openDocument(filename)
        loaded.recompute()
        return loaded.RootObjects
    before = {item.Name for item in doc.Objects}
    Import.insert(filename, doc.Name)
    doc.recompute()
    return [item for item in doc.RootObjects if item.Name not in before]


def shape_for(filename, doc, name=""):
    objects = load_shapes(filename, doc)
    if name:
        objects = [item for item in objects if name in (item.Name, item.Label)]
        if len(objects) != 1:
            raise ValueError(f"Object {name!r} must identify exactly one root object")
    def collect(item):
        if hasattr(item, "Shape") and not item.Shape.isNull():
            shape = item.Shape.copy()
            if hasattr(item, "getGlobalPlacement") and hasattr(item, "Placement"):
                shape.Placement = item.getGlobalPlacement().multiply(item.Placement.inverse()).multiply(shape.Placement)
            return [shape]
        return [shape for child in getattr(item, "Group", []) for shape in collect(child)]

    shapes = [shape for item in objects for shape in collect(item)]
    if not shapes:
        raise ValueError("The document has no measurable root geometry")
    return shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)


def dimensions(shape):
    bounds = shape.BoundBox
    return {
        "min_mm": [bounds.XMin, bounds.YMin, bounds.ZMin],
        "max_mm": [bounds.XMax, bounds.YMax, bounds.ZMax],
        "size_mm": [bounds.XLength, bounds.YLength, bounds.ZLength],
        "valid": shape.isValid(),
        "volume_mm3": shape.Volume,
    }


def tray(job):
    source = App.newDocument("BoardReference")
    bounds = shape_for(job["input"], source).BoundBox
    if not bounds.isValid() or min(bounds.XLength, bounds.YLength) <= 0:
        raise ValueError("Board reference must have nonzero length and width")
    doc = App.newDocument("Enclosure")
    outer = doc.addObject("Part::Box", "Outer")
    pocket = doc.addObject("Part::Box", "Pocket")
    config = doc.addObject("App::FeaturePython", "Parameters")
    for name in ("Wall", "Floor", "Clearance", "Height", "BoardLength", "BoardWidth"):
        config.addProperty("App::PropertyLength", name, "Geometry")
    config.Wall, config.Floor = job["wall"], job["floor"]
    config.Clearance, config.Height = job["clearance"], job["height"]
    config.BoardLength, config.BoardWidth = bounds.XLength, bounds.YLength
    outer.setExpression("Length", "Parameters.BoardLength + 2 * (Parameters.Wall + Parameters.Clearance)")
    outer.setExpression("Width", "Parameters.BoardWidth + 2 * (Parameters.Wall + Parameters.Clearance)")
    outer.setExpression("Height", "Parameters.Height + Parameters.Floor")
    pocket.setExpression("Length", "Parameters.BoardLength + 2 * Parameters.Clearance")
    pocket.setExpression("Width", "Parameters.BoardWidth + 2 * Parameters.Clearance")
    pocket.setExpression("Height", "Parameters.Height + 1 mm")
    placement = pocket.Placement
    placement.Base = App.Vector(0, 0, bounds.ZMin)
    pocket.Placement = placement
    for box, margin in ((outer, "Parameters.Clearance + Parameters.Wall"), (pocket, "Parameters.Clearance")):
        box.setExpression("Placement.Base.x", f"({bounds.XMin} mm) - ({margin})")
        box.setExpression("Placement.Base.y", f"({bounds.YMin} mm) - ({margin})")
    outer.setExpression("Placement.Base.z", f"({bounds.ZMin} mm) - Parameters.Floor")
    cut = doc.addObject("Part::Cut", "Enclosure")
    cut.Base, cut.Tool = outer, pocket
    doc.recompute()
    if cut.Shape.isNull() or not cut.Shape.isValid():
        raise ValueError("FreeCAD could not create a valid enclosure")
    doc.saveAs(job["output"])
    return dimensions(cut.Shape)


def run(job):
    if job["operation"] == "tray":
        return tray(job)
    first = shape_for(job["input"], App.newDocument("MeasureFirst"), job["object"])
    result = dimensions(first)
    if job["reference"]:
        second = shape_for(job["reference"], App.newDocument("MeasureSecond"))
        result["clearance_mm"] = first.distToShape(second)[0]
        result["interference_mm3"] = first.common(second).Volume
    return result


try:
    with open(os.environ["LAB_CAD_JOB"], encoding="utf-8") as file:
        result = run(json.load(file))
except Exception as error:
    result = {"error": str(error)}

with open(os.environ["LAB_CAD_RESULT"], "w", encoding="utf-8") as file:
    json.dump(result, file)
