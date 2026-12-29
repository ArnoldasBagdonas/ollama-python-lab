"""Tool requests, descriptions, and dispatch independent of HTTP and inference."""

import json
from typing import Annotated, Literal
from pydantic import BeforeValidator, Field, FiniteFloat, StringConstraints

from .initialization import seed_ground_scene
from .draft import DraftFeature, DraftPart, make_draft
from .seating import SeatingEstimate, seating_frame

from .artifacts import export
from .schema import FitOptions, Geometry, ID, JobID, Mode, Model, Observations, Policy, Scene, Text

PathString = Annotated[str, StringConstraints(min_length=1,max_length=512)]


def structured_object(value):
    """Accept an object or an exact JSON object encoded by a provider as one string."""
    if isinstance(value,str):
        if len(value)>512_000:
            raise ValueError("Encoded tool object exceeds size limit")
        try:
            return json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Object contains invalid JSON at column {exc.colno}. Quote scalar expressions.") from exc
    return value


GeometryBody = Annotated[Geometry,BeforeValidator(structured_object)]
SceneBody = Annotated[Scene,BeforeValidator(structured_object)]
ObservationBody = Annotated[Observations,BeforeValidator(structured_object)]


class Create(Model):
    paths: Annotated[list[PathString],Field(min_length=1,max_length=12)]
    mode: Mode = "auto"
    description: Text = ""
    policy: Policy = Field(default_factory=Policy)


class Job(Model):
    job: JobID


class Crop(Job):
    image: ID
    box: tuple[int,int,int,int] | None = None


class GroundInstance(Model):
    id: ID
    roi: tuple[int,int,int,int]
    yaw: Annotated[FiniteFloat, Field(ge=-6.29,le=6.29)]
    description: Text = ""
    visibility: Text = ""


class SeedScene(Job):
    scale_mm: Annotated[FiniteFloat, Field(ge=1,le=100000)]
    elevation: Annotated[FiniteFloat, Field(ge=.25,le=1.15)] = .65
    instances: Annotated[list[GroundInstance],Field(min_length=2,max_length=24)]


class SetScene(Job):
    scene: SceneBody


class SetObservations(Job):
    observations: ObservationBody


class SetGeometry(Job):
    geometry: GeometryBody


class DefineDraft(Job):
    width_mm: Annotated[FiniteFloat,Field(ge=1,le=100_000)]
    scale_kind: Literal["measured","assumed"]
    note: Annotated[Text,Field(min_length=1)]
    parts: Annotated[list[DraftPart],Field(min_length=1,max_length=24)]
    features: Annotated[list[DraftFeature],Field(min_length=1,max_length=50)]


class DefineSeating(Job, SeatingEstimate):
    scale_kind: Literal["measured","assumed"]


class Configure(Job):
    scene: SceneBody
    observations: ObservationBody
    geometry: GeometryBody


class Fit(Job):
    options: FitOptions = Field(default_factory=FitOptions)


class Attempt(Job):
    attempt: Annotated[int,Field(ge=0,lt=40)] | None = None


class Export(Job):
    evidence_only: bool = False


TOOLS = {
    "create_job": (Create, "Create a job from image paths inside the machine workspace. Use once per task."),
    "inspect_images": (Job, "List exact image metadata plus normalized image paths. Use read_file on a view path to see the image."),
    "crop_image": (Crop, "Crop an image by original pixel box [left,top,right,bottom]. Use read_file on the returned view."),
    "extract_features": (Crop, "Produce Sobel edge image and Harris corner candidates for an optional crop. Candidates are not 3D correspondences."),
    "seed_scene": (SeedScene, "Initialize a shared camera and upright planar instances from rough original-pixel ROIs and yaw hints. Use when objects share a ground plane."),
    "set_instances": (SetScene, "Save shared scene cameras and rigid poses, IDs, ROIs, and visibility. Angles are radians."),
    "set_observations": (SetObservations, "Save pixel point or trace correspondences. Use original pixels and label the annotation source."),
    "define_geometry": (SetGeometry, "Save the shared geometry with millimeter scale, parametric native operations, and semantic 3D features."),
    "define_draft": (DefineDraft, "Save an editable draft with box or vertical cylinder components. Each XYZ origin is the minimum corner and size is the XYZ extent. Feature anchor is an XYZ fraction [0..1] of its part bounds. Overall X width is scaled to width_mm."),
    "define_seating_frame": (DefineSeating, "Save an editable seating frame with paired curved arms that continue to the floor. Use width-normalized photo estimates and declare the scale. The solver checks the required face contacts."),
    "configure": (Configure, "Save cameras, observations and geometry. Equivalent to using the three separate configuration tools."),
    "fit_geometry": (Fit, "Start a frozen attempt with robust fit, native build, render and fixed validation. Poll views3d_job_status."),
    "build_cad": (Attempt, "Get validated native CAD, STEP and STL paths from the selected completed fit cycle."),
    "render_comparison": (Attempt, "Get rendered views and source overlays from a completed attempt. Use read_file on any PNG."),
    "validate": (Attempt, "Get the frozen CAD and fixed evaluation reports for a completed attempt."),
    "job_status": (Job, "Check current progress, rolling improvement, stop reason and best valid attempt."),
    "cancel_job": (Job, "Cancel this job and preserve completed attempts and partial evidence."),
    "export": (Export, "Bundle best candidate, all attempts, exact inputs, replay source and checksums. Set evidence_only after failed reconstruction."),
}


def dispatch(store, name, request):
    data = TOOLS[name][0].model_validate(request)
    if name == "create_job":
        return store.create(data.paths,data.mode,data.description,data.policy)
    job = data.job
    if name == "inspect_images":
        return store.inspect(job)
    if name in ("crop_image","extract_features"):
        return store.crop(job,data.image,data.box,name=="extract_features")
    if name == "seed_scene":
        meta = store.inspect(job)["images"]
        if len(meta) != 1:
            raise ValueError("Ground-plane seed applies to one image")
        scene = seed_ground_scene(data.instances,(meta[0]["width"],meta[0]["height"]),data.scale_mm,data.elevation)
        return store.set(job,"scene",scene) | {"instances":[i.id for i in scene.instances]}
    if name == "set_instances":
        return store.set(job,"scene",data.scene)
    if name == "set_observations":
        return store.set(job,"observations",data.observations)
    if name == "define_geometry":
        return store.set(job,"geometry",data.geometry)
    if name == "define_draft":
        geometry = make_draft(data.parts,data.features,data.width_mm,data.scale_kind,data.note)
        return store.set(job,"geometry",geometry)
    if name == "define_seating_frame":
        return store.set(job,"geometry",seating_frame(data,data.scale_kind))
    if name == "configure":
        return store.configure(job,scene=data.scene,observations=data.observations,geometry=data.geometry)
    if name == "fit_geometry":
        return store.start(job,data.options)
    if name in ("build_cad","render_comparison","validate"):
        return store.artifacts(job,{"build_cad":"build","render_comparison":"render","validate":"validate"}[name],data.attempt)
    if name == "job_status":
        return store.status(job)
    if name == "cancel_job":
        return store.cancel(job)
    return export(store,job,evidence_only=data.evidence_only)
