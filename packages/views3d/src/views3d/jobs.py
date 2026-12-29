"""Disk-backed job API shared by the OpenAPI service, CLI and agent harness."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

from PIL import Image

from .expressions import evaluate, vector
from .feedback import decision
from .geometry import derived_values, feature_points, numeric_nodes
from .images import box_bounds, diagnostics, directory_fd, normalize, read_upload
from .schema import FitOptions, Geometry, Observations, Policy, Scene

MAX_JOBS = 80
MAX_REVISIONS = 160
MAX_JOB_BYTES = 750 * 1024**2
JOB_ID = re.compile(r"[a-f0-9]{32}")


def read(path):
    return json.loads(path.read_text())


def put(path, data):
    temporary = path.with_name(f".{path.name}.{uuid4().hex}")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n")
    temporary.replace(path)


@contextmanager
def lock(path):
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def tree_bytes(directory):
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file() and not path.is_symlink())


class JobStore:
    def __init__(self, state, workspace, owner="local", *, public=False):
        self.state = Path(state).absolute()
        self.workspace = Path(workspace).absolute()
        self.owner = owner
        self.public = public
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)

    def root(self, job):
        if not JOB_ID.fullmatch(job):
            raise ValueError("Malformed job ID")
        directory = self.state/job
        if directory.is_symlink() or not (directory/"job.json").is_file() or read(directory/"job.json")["owner"] != self.owner:
            raise FileNotFoundError("Job not found")
        return directory

    def path(self, directory, source):
        """Publish only a requested generated file; do not follow any shared-workspace symlink."""
        if not self.public:
            return str(source)
        name = source.name
        if source.is_relative_to(directory/"attempts"):
            index = source.relative_to(directory/"attempts").parts[0]
            name = f"attempt-{index}-{name}"
        with directory_fd(self.workspace) as root_fd:
            try:
                os.mkdir("views3d-results", mode=0o755, dir_fd=root_fd)
            except FileExistsError:
                pass
        with directory_fd(self.workspace, ["views3d-results"]) as results_fd:
            try:
                os.mkdir(directory.name, mode=0o755, dir_fd=results_fd)
            except FileExistsError:
                pass
        with directory_fd(self.workspace, ["views3d-results", directory.name]) as folder:
            temp = f".publish-{uuid4().hex}"
            fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o644, dir_fd=folder)
            try:
                with os.fdopen(fd,"wb") as target, source.open("rb") as stream:
                    shutil.copyfileobj(stream,target)
                os.replace(temp,name,src_dir_fd=folder,dst_dir_fd=folder)
            finally:
                try:
                    os.unlink(temp, dir_fd=folder)
                except FileNotFoundError:
                    pass
        return str(self.workspace/"views3d-results"/directory.name/name)

    def log(self, directory, operation, details):
        with lock(directory/".log-lock"):
            with (directory/"operations.jsonl").open("a") as stream:
                stream.write(json.dumps({"timestamp": time.time(), "operation": operation, "details": details},
                                        allow_nan=False)+"\n")

    def create(self, paths, mode="auto", description="", policy=None):
        if not 1 <= len(paths) <= 12 or mode not in {"auto", "repeated", "multi_view", "single_view"}:
            raise ValueError("Provide 1–12 images and a supported mode")
        if mode == "auto":
            mode = "repeated" if len(paths) == 1 else "multi_view"
        if (mode in {"repeated","single_view"} and len(paths) != 1) or (mode == "multi_view" and len(paths) < 2):
            raise ValueError("Repeated mode needs one photo; multi-view needs two or more")
        job = uuid4().hex
        with lock(self.state/".create-lock"):
            if sum(p.is_dir() for p in self.state.iterdir()) >= MAX_JOBS:
                raise RuntimeError("Job store is full")
            with tempfile.TemporaryDirectory(dir=self.state) as staging:
                pending = Path(staging)
                (pending/"images"/"originals").mkdir(parents=True)
                for folder in ("revisions", "attempts", "diagnostics"):
                    (pending/folder).mkdir()
                items = [normalize(read_upload(self.workspace, p), pending/"images", f"img{i}", p)
                         for i,p in enumerate(paths,1)]
                if tree_bytes(pending) > MAX_JOB_BYTES//2:
                    raise ValueError("Original and normalized images exceed job input limits")
                put(pending/"job.json", {"owner": self.owner, "mode": mode, "description": description,
                                         "started": None, "policy": (policy or Policy()).model_dump(), "images": items})
                self.log(pending, "create_job", {"mode": mode, "images": items, "description": description})
                directory = self.state/job
                pending.rename(directory)
        return {"job": job, "mode": mode, "images": items}

    def inspect(self, job):
        directory = self.root(job)
        images = read(directory/"job.json")["images"]
        return {"job": job, "images": [{**row, "view": self.path(directory, directory/row["normalized"])} for row in images]}

    def crop(self, job, image, box=None, extract=False):
        directory = self.root(job)
        meta = next((i for i in read(directory/"job.json")["images"] if i["id"] == image), None)
        if meta is None:
            raise ValueError("Unknown image ID")
        with lock(directory/".lock"):
            limit = directory/"diagnostics"
            if len(list(limit.iterdir())) >= MAX_REVISIONS or tree_bytes(directory) >= MAX_JOB_BYTES:
                raise RuntimeError("Job diagnostic or storage limit reached")
            with Image.open(directory/meta["normalized"]) as normalized:
                roi = box_bounds(box or (0,0,*normalized.size),normalized.size)
                preview = normalized.crop(roi)
                prefix = f"{image}_{uuid4().hex[:12]}"
                path = limit/f"{prefix}.png"
                if extract:
                    corners, preview = diagnostics(preview)
                    points = [[x+roi[0],y+roi[1]] for x,y in corners]
                    found = {"source": "algorithm candidates only", "corners_original_px": points,
                             "edge_image": "grayscale Sobel magnitude, resized to fit 1280px"}
                    put(path.with_suffix(".json"), found)
                else:
                    found = {}
                preview.save(path)
        self.log(directory, "extract_features" if extract else "crop_image", {"image": image, "roi": roi, **found})
        return {"job": job, "image": image, "roi": roi, "original_origin": roi[:2],
                "view": self.path(directory,path), **found}

    def validate_revision(self, directory, value):
        job_data = read(directory/"job.json")
        sizes = {i["id"]: (i["width"],i["height"]) for i in job_data["images"]}
        if isinstance(value, Scene):
            if set(value.cameras) != set(sizes):
                raise ValueError("Scene must describe every uploaded image")
            if job_data["mode"] in {"multi_view","single_view"} and any(
                sum(i.image == image for i in value.instances) != 1 for image in sizes):
                raise ValueError("Multi-view mode expects one instance per photograph")
            if job_data["mode"] == "repeated" and len(value.instances) < 2:
                raise ValueError("Repeated mode expects complementary observations of at least two instances")
            params = {name: b.initial for name,b in value.parameters.items()}
            for camera in value.cameras.values():
                vector(camera.position,params)
                for expr in (camera.yaw,camera.elevation,camera.roll,camera.focal):
                    evaluate(expr,params)
                if camera.center is not None:
                    vector(camera.center,params)
            for i in value.instances:
                vector(i.pose.translation,params)
                vector(i.pose.angles,params)
                if i.roi is not None:
                    box_bounds(i.roi,sizes[i.image])
                if i.visible_mask:
                    width,height = sizes[i.image]
                    points = i.visible_mask
                    if any(not (0 <= x < width and 0 <= y < height) for x,y in points):
                        raise ValueError("Visible mask vertices must be inside the declared image")
                    if abs(sum(x*b-y*a for (x,y),(a,b) in zip(points,points[1:]+points[:1]))) < 2:
                        raise ValueError("Visible mask polygon has no area")
        if isinstance(value, Observations):
            for obs in value.items:
                if obs.image not in sizes or any(
                    not 0 <= x < sizes[obs.image][0] or not 0 <= y < sizes[obs.image][1] for x,y in obs.pixels):
                    raise ValueError("Observation pixels must be inside the declared image")
        if isinstance(value, Geometry):
            params = derived_values(value,{name: b.initial for name,b in value.parameters.items()})
            numeric_nodes(value,params)
            for feature in value.features.values():
                feature_points(feature,params)
            for constraint in value.constraints:
                evaluate(constraint.expression,params)
    def set(self, job, kind, value):
        result = self.configure(job,**{kind:value})
        return {"job":job,"revision":result["revisions"][kind]}

    def configure(self, job, *, scene=None, observations=None, geometry=None):
        directory = self.root(job)
        updates = {kind:value for kind,value in (("scene",scene),("observations",observations),("geometry",geometry))
                   if value is not None}
        if not updates:
            raise ValueError("Provide at least one configuration revision")
        for value in updates.values():
            self.validate_revision(directory,value)
        with lock(directory/".lock"):
            self.require_editable(directory)
            pointers = read(directory/"current.json") if (directory/"current.json").exists() else {}
            if tree_bytes(directory) >= MAX_JOB_BYTES:
                raise RuntimeError("Job storage limit reached")
            revisions = {}
            for kind in updates:
                rev = 1+sum(1 for _ in (directory/"revisions").glob(f"{kind}-*.json"))
                if rev > MAX_REVISIONS:
                    raise RuntimeError("Job revision limit reached")
                revisions[kind] = f"{kind}-{rev:03}.json"
            for kind,value in updates.items():
                put(directory/"revisions"/revisions[kind],value.model_dump(mode="json"))
            put(directory/"current.json",pointers | revisions)
        for kind,name in revisions.items():
            self.log(directory,f"set_{kind}",{"revision":name})
        return {"job":job,"revisions":revisions}

    @staticmethod
    def elapsed(metadata):
        return max(0,time.time()-metadata["started"]) if metadata["started"] else 0

    @staticmethod
    def history(directory):
        return [read(path) for path in sorted(directory.glob("attempts/*/result.json"))]

    def status(self, job):
        directory = self.root(job)
        return self.status_dir(directory)

    def status_dir(self, directory):
        metadata = read(directory/"job.json")
        history = self.history(directory)
        policy = Policy.model_validate(metadata["policy"])
        active = (directory/"active.json").exists()
        last = history[-1] if history else {}
        built_stop = last.get("stop_reason")
        elapsed = last["elapsed_seconds"] if built_stop and not active else self.elapsed(metadata)
        state = decision(history,policy,elapsed, (directory/"cancel").exists())
        return {"job": directory.name, "active": active, **state, "history": history}

    def require_editable(self, directory):
        status = self.status_dir(directory)
        if status["active"]:
            raise ValueError("An attempt is currently running")
        if status["stop_reason"]:
            raise ValueError(f"Job is closed: {status['stop_reason']}")
        return status

    def cancel(self, job):
        directory = self.root(job)
        with lock(directory/".lock"):
            if not self.status_dir(directory)["stop_reason"]:
                (directory/"cancel").touch()
        self.log(directory, "cancel_job", {})
        return self.status(job)

    def start(self, job, options=None, *, fixed=None):
        directory = self.root(job)
        options = options or FitOptions()
        with lock(directory/".lock"):
            state = self.require_editable(directory)
            pointers = read(directory/"current.json") if (directory/"current.json").exists() else {}
            if set(pointers) != {"geometry","scene","observations"}:
                raise ValueError("Set geometry, instances and observations before fitting")
            if tree_bytes(directory) >= MAX_JOB_BYTES:
                raise ValueError("Job storage limit reached")
            meta = read(directory/"job.json")
            if meta["started"] is None:
                meta["started"] = time.time()
                put(directory/"job.json", meta)
            if not (directory/"fixed_observations.json").exists():
                observations = (fixed.model_dump(mode="json") if fixed is not None else
                                read(directory/"revisions"/pointers["observations"]))
                put(directory/"fixed_observations.json", observations)
            active = {"index": state["attempts"], "revisions": pointers, "options": options.model_dump(),
                      "started": time.time()}
            put(directory/"active.json",active)
            self.log(directory,"fit_geometry",active)
            with (directory/"worker.log").open("a") as log:
                try:
                    subprocess.Popen([sys.executable,"-m","views3d.worker",str(directory)], start_new_session=True,
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                except OSError:
                    (directory/"active.json").unlink()
                    raise
        return {"job": job, "attempt": active["index"], "active": True}

    def wait(self, job):
        while (status := self.status(job))["active"]:
            time.sleep(.25)
        return status

    def artifacts(self, job, kind, attempt=None):
        directory = self.root(job)
        state = self.status_dir(directory)
        if attempt is None:
            attempt = state["best_attempt"]
            if attempt is None and state["history"]:
                attempt = len(state["history"])-1
        if attempt is None or not 0 <= attempt < len(state["history"]):
            raise ValueError("No matching completed attempt")
        root = directory/"attempts"/f"{attempt:03}"
        row = state["history"][attempt]
        paths = {"build": ["cad/design.FCStd","cad/design.step","cad/design.stl"],
                 "render": [str(p.relative_to(root)) for p in sorted((root/"renders").glob("*.png"))],
                 "validate": ["cad/cad_report.json","fixed_metrics.json"]}[kind]
        return {"job": job, "attempt": row, "artifacts": [self.path(directory,root/p) for p in paths if
                (root/p).is_file() and (kind != "build" or row.get("cad_valid"))]}
