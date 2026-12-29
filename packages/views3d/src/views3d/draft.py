"""A compact, typed authoring path for an editable box/cylinder assembly."""

from typing import Annotated, Literal

from pydantic import Field, FiniteFloat, model_validator

from .schema import Geometry, ID, Model, Text

ModelPoint = tuple[FiniteFloat,FiniteFloat,FiniteFloat]
Fraction = Annotated[FiniteFloat,Field(ge=0,le=1)]
Anchor = tuple[Fraction,Fraction,Fraction]


class DraftPart(Model):
    id: ID
    kind: Literal["box","cylinder"] = "box"
    origin: ModelPoint
    size: ModelPoint
    # Size is XYZ. Cylinders stand on Z. XY is the same diameter on both axes.
    adjustable: Literal["fixed","height"] = "fixed"

    @model_validator(mode="after")
    def validate_size(self):
        if any(not .1 <= dimension <= 100_000 for dimension in self.size):
            raise ValueError(f"{self.id} has nonpositive or excessive extents")
        if any(abs(v)>100_000 for v in self.origin):
            raise ValueError(f"{self.id} origin is too far from the model frame")
        if self.kind=="cylinder" and abs(self.size[0]-self.size[1])>1e-8:
            raise ValueError(f"{self.id} needs equal XY diameter")
        return self


class DraftFeature(Model):
    id: ID
    part: ID
    anchor: Anchor
    end: Anchor | None = None


def make_draft(parts, landmarks, width_mm, scale_kind, note):
    origins = {part.id:part.origin for part in parts}
    if len(origins)!=len(parts) or len({feature.id for feature in landmarks})!=len(landmarks):
        raise ValueError("Duplicate part or feature ID in the draft")
    left = min(p.origin[0] for p in parts)
    right = max(p.origin[0]+p.size[0] for p in parts)
    if right <= left:
        raise ValueError("Draft requires positive X extent")
    params = {"overall_width":{"initial":width_mm,"lower":width_mm,"upper":width_mm}}
    nodes = {}
    anchors = {}
    scale = width_mm/(right-left)
    for i,part in enumerate(parts):
        # Quantize below validation tolerance so coincident declared faces remain coincident.
        origin = [round(v*scale,8) for v in part.origin]
        size = [round(v*scale,8) for v in part.size]
        values = [f"{v/width_mm:.14g}*overall_width" for v in size]
        if part.adjustable=="height":
            name = f"height_{i+1}"
            params[name] = {"initial":size[2],"lower":size[2]*.82,"upper":size[2]*1.18,"prior_sigma":size[2]*.05}
            values[2] = name
        values_origin = [f"{v/width_mm:.14g}*overall_width" for v in origin]
        solid = ({"op":"box","origin":values_origin,"size":values} if part.kind=="box" else
                 {"op":"cylinder","origin":[f"({a})+({b})/2" for a,b in zip(values_origin[:2],values[:2])]+values_origin[2:],
                  "radius":f"({values[0]})/2","height":values[2]})
        nodes[part.id] = solid
        anchors[part.id] = (values_origin,values)
    features = {}
    for feature in landmarks:
        if feature.part not in anchors:
            raise ValueError(f"Unknown part for draft feature {feature.id}")
        origin, size = anchors[feature.part]
        p = [f"({a})+{t}*({b})" for a,b,t in zip(origin,size,feature.anchor)]
        item = {"component":feature.part}
        if feature.end is None:
            item["point"] = p
        else:
            q = [f"({a})+{t}*({b})" for a,b,t in zip(origin,size,feature.end)]
            item["curve"] = [{"kind":"line","points":[p,q]}]
        features[feature.id] = item
    return Geometry.model_validate({"parameters":params,"nodes":nodes,"components":{p.id:p.id for p in parts},
                                    "features":features,"frame":"Z up. X overall width, Y forward, model origin as authored.",
                                    "scale":{"parameter":"overall_width","kind":scale_kind,"note":note},
                                    "assumptions":["Draft primitives approximate visible components. CAD volumes remain separate."]})
