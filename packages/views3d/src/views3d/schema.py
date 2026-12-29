"""Version 1 of the units, reconstruction, and job contracts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints, model_validator

ID = Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,47}$")]
JobID = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
Text = Annotated[str, StringConstraints(max_length=4000)]
Expr = Annotated[str, StringConstraints(min_length=1, max_length=1024)] | FiniteFloat
Vec2 = tuple[Expr, Expr]
Vec3 = tuple[Expr, Expr, Expr]
Pixel = tuple[FiniteFloat, FiniteFloat]
Mode = Literal["auto", "repeated", "multi_view", "single_view"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_default=True)


class Parameter(Model):
    initial: FiniteFloat
    lower: FiniteFloat
    upper: FiniteFloat
    prior_sigma: Annotated[FiniteFloat, Field(gt=0)] | None = None

    @model_validator(mode="after")
    def bounds(self):
        if not -1e6 <= self.lower <= self.initial <= self.upper <= 1e6:
            raise ValueError("Parameter must be inside ordered finite bounds within ±1e6")
        return self


class Scale(Model):
    parameter: ID
    kind: Literal["measured", "assumed"]
    note: Annotated[Text, Field(min_length=1)]


class Segment(Model):
    kind: Literal["line", "arc", "bezier", "bspline"]
    points: Annotated[list[Vec3], Field(min_length=2, max_length=8)]

    @model_validator(mode="after")
    def count(self):
        required = {"line": 2, "arc": 3, "bezier": 4}
        if self.kind in required and len(self.points) != required[self.kind]:
            raise ValueError(f"{self.kind} requires {required[self.kind]} points")
        if self.kind == "bspline" and len(self.points) < 4:
            raise ValueError("bspline requires at least four cubic control points")
        return self


class Feature(Model):
    component: ID
    point: Vec3 | None = None
    curve: Annotated[list[Segment], Field(min_length=1, max_length=24)] | None = None

    @model_validator(mode="after")
    def single(self):
        if (self.point is None) == (self.curve is None):
            raise ValueError("Define exactly one point or curve")
        return self


class Rigidity(Model):
    translation: Vec3 = (0, 0, 0)
    angles: Vec3 = (0, 0, 0)


class Box(Model):
    op: Literal["box"]
    size: Vec3
    origin: Vec3 = (0, 0, 0)


class Cylinder(Model):
    op: Literal["cylinder"]
    radius: Expr
    height: Expr
    origin: Vec3 = (0, 0, 0)


class Profile(Model):
    op: Literal["profile", "path"]
    segments: Annotated[list[Segment], Field(min_length=1, max_length=36)]


class Extrude(Model):
    op: Literal["extrude"]
    profile: ID
    vector: Vec3


class Revolve(Model):
    op: Literal["revolve"]
    profile: ID
    origin: Vec3 = (0, 0, 0)
    axis: Vec3 = (0, 0, 1)
    angle: Expr = 360


class Loft(Model):
    op: Literal["loft"]
    profiles: Annotated[list[ID], Field(min_length=2, max_length=8)]


class Sweep(Model):
    op: Literal["sweep"]
    profile: ID
    path: ID


class Boolean(Model):
    op: Literal["union", "intersection", "subtract"]
    left: ID
    right: ID


class Transform(Model):
    op: Literal["transform"]
    source: ID
    pose: Rigidity


class Mirror(Model):
    op: Literal["mirror"]
    source: ID
    point: Vec3 = (0, 0, 0)
    normal: Vec3 = (1, 0, 0)


class Repeat(Model):
    op: Literal["repeat"]
    source: ID
    count: Annotated[int, Field(ge=2, le=12)]
    step: Vec3


Operation = Annotated[
    Box | Cylinder | Profile | Extrude | Revolve | Loft | Sweep | Boolean | Transform | Mirror | Repeat,
    Field(discriminator="op"),
]


class Constraint(Model):
    expression: Expr
    weight: Annotated[FiniteFloat, Field(gt=0, le=100)] = 1
    # Residual is zero when expression <= 0.


class Geometry(Model):
    version: Literal[1] = 1
    units: Literal["mm"] = "mm"
    parameters: Annotated[dict[ID, Parameter], Field(min_length=1, max_length=96)]
    derived: Annotated[dict[ID, Expr], Field(max_length=80)] = Field(default_factory=dict)
    scale: Scale
    frame: Annotated[Text, Field(min_length=1)]
    front_axis: Literal["positive_y","negative_y","positive_x","negative_x"] = "positive_y"
    nodes: Annotated[dict[ID, Operation], Field(min_length=1, max_length=96)]
    components: Annotated[dict[ID, ID], Field(min_length=1, max_length=36)]
    features: Annotated[dict[ID, Feature], Field(min_length=1, max_length=200)]
    constraints: Annotated[list[Constraint], Field(max_length=36)] = Field(default_factory=list)
    allowed_overlaps: Annotated[list[tuple[ID, ID]], Field(max_length=36)] = Field(default_factory=list)
    expected_contacts: Annotated[list[tuple[ID, ID]], Field(max_length=64)] = Field(default_factory=list)
    assumptions: Annotated[list[Text], Field(max_length=30)] = Field(default_factory=list)

    @model_validator(mode="after")
    def references(self):
        if set(self.parameters) & set(self.derived):
            raise ValueError("Derived names must be distinct from fitted parameters")
        scale = self.parameters.get(self.scale.parameter)
        if scale is None or scale.lower != scale.upper or scale.initial <= 0:
            raise ValueError("Scale must refer to a fixed positive parameter")
        available = {}
        complexity = {}
        for name, op in self.nodes.items():
            refs = {}
            if isinstance(op, (Extrude, Revolve, Sweep)):
                refs[op.profile] = {"profile"}
            if isinstance(op, Sweep):
                refs[op.path] = {"path"}
            if isinstance(op, Loft):
                refs.update({profile: {"profile"} for profile in op.profiles})
            if isinstance(op, Boolean):
                refs.update({op.left: {"solid"}, op.right: {"solid"}})
            if isinstance(op, (Transform, Mirror, Repeat)):
                refs[op.source] = {"solid"}
            for ref, kinds in refs.items():
                if available.get(ref) not in kinds:
                    raise ValueError(f"{name} requires earlier node {ref} of kind {sorted(kinds)}")
            cost = 1 + sum(complexity[ref] for ref in refs)
            if isinstance(op, Repeat):
                cost *= op.count
            complexity[name] = cost
            if cost > 200 or sum(complexity.values()) > 1200:
                raise ValueError("Solid construction exceeds the bounded operation complexity")
            available[name] = op.op if isinstance(op, Profile) else "solid"
        if len(set(self.components.values())) != len(self.components) or any(
            available.get(node) != "solid" for node in self.components.values()
        ):
            raise ValueError("Components must refer to distinct solid nodes")
        if any(feature.component not in self.components for feature in self.features.values()):
            raise ValueError("Every feature must refer to a declared component")
        for a, b in self.allowed_overlaps + self.expected_contacts:
            if a == b or a not in self.components or b not in self.components:
                raise ValueError("Component pair must identify two different components")
        return self


class Camera(Model):
    projection: Literal["perspective", "orthographic"]
    position: Vec3 = (0, 0, 0)
    yaw: Expr = 0
    elevation: Expr = 0
    roll: Expr = 0
    focal: Expr
    center: Vec2 | None = None


class Instance(Model):
    id: ID
    image: ID
    pose: Rigidity = Field(default_factory=Rigidity)
    roi: tuple[int, int, int, int] | None = None
    description: Text = ""
    visibility: Text = ""
    visible_mask: Annotated[list[Pixel],Field(min_length=3,max_length=256)] | None = None


class Scene(Model):
    version: Literal[1] = 1
    cameras: Annotated[dict[ID, Camera], Field(min_length=1, max_length=12)]
    instances: Annotated[list[Instance], Field(min_length=1, max_length=24)]
    parameters: Annotated[dict[ID, Parameter], Field(max_length=120)] = Field(default_factory=dict)
    starts: Annotated[list[dict[ID, FiniteFloat]], Field(max_length=5)] = Field(default_factory=list)
    assumptions: Annotated[list[Text], Field(max_length=30)] = Field(default_factory=list)

    @model_validator(mode="after")
    def references(self):
        if len({(i.image, i.id) for i in self.instances}) != len(self.instances):
            raise ValueError("Duplicate instance in an image")
        if {i.image for i in self.instances} != set(self.cameras):
            raise ValueError("Each image must have one camera and at least one instance")
        for start in self.starts:
            for name, value in start.items():
                bound = self.parameters.get(name)
                if bound is None or not bound.lower <= value <= bound.upper:
                    raise ValueError(f"Alternate scene start outside declared bounds: {name}")
        return self


class Observation(Model):
    image: ID
    instance: ID
    component: ID
    feature: ID
    kind: Literal["point", "curve"]
    pixels: Annotated[list[Pixel], Field(min_length=1, max_length=128)]
    confidence: Annotated[FiniteFloat, Field(gt=0, le=1)] = 1
    visibility: Literal["visible", "partial", "occluded"] = "visible"
    source: Literal["manual", "vision_model", "algorithm", "synthetic_projection"]
    note: Text = ""

    @model_validator(mode="before")
    @classmethod
    def point_shorthand(cls, value):
        if isinstance(value,dict) and value.get("kind")=="point":
            xy = value.get("pixels")
            if isinstance(xy,(list,tuple)) and len(xy)==2 and all(type(v) in (float,int) for v in xy):
                return {**value,"pixels":[xy]}
        return value

    @model_validator(mode="after")
    def samples(self):
        if (self.kind == "point" and len(self.pixels) != 1) or (self.kind == "curve" and len(self.pixels) < 2):
            raise ValueError("A point needs one pixel and a trace at least two")
        return self


class Observations(Model):
    version: Literal[1] = 1
    items: Annotated[list[Observation], Field(min_length=1, max_length=240)]


class PhotoAnnotation(Model):
    scene: Scene
    observations: Observations


class Policy(Model):
    patience: Annotated[int, Field(ge=1, le=20)] = 3
    min_improvement: Annotated[FiniteFloat, Field(ge=0, le=1)] = 0.10
    max_attempts: Annotated[int, Field(ge=1, le=40)] = 20
    timeout: Annotated[int, Field(ge=10, le=7200)] = 3600
    target: Annotated[FiniteFloat, Field(ge=0)] | None = None


class FitOptions(Model):
    starts: Annotated[int, Field(ge=1, le=6)] = 3
    evaluations: Annotated[int, Field(ge=10, le=350)] = 160
    loss_scale_px: Annotated[FiniteFloat, Field(gt=0, le=30)] = 6
    seed: Annotated[int, Field(ge=0, le=2**32-1)] = 42
