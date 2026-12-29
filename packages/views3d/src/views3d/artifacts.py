"""Integrity-checked offline evidence packages and frozen-attempt replay."""

import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from . import __version__
from .jobs import lock, read


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export(store, job, *, evidence_only=False):
    directory = store.root(job)
    target = directory/"views3d-evidence.zip"
    with lock(directory/".lock"):
        status = store.status_dir(directory)
        if status["active"]:
            raise ValueError("Wait for the current attempt to finish before exporting")
        if status["best_attempt"] is None and not evidence_only:
            raise ValueError("No valid candidate is available. An evidence-only export is available.")
        store.log(directory, "export", {"best_attempt": status["best_attempt"], "evidence_only": evidence_only})
        with tempfile.TemporaryDirectory(dir=directory) as work:
            pending = Path(work)/target.name
            files = {str(p.relative_to(directory)): p for p in directory.rglob("*")
                     if p.is_file() and not p.is_symlink() and p != target
                     and all(not part.startswith(".") for part in p.relative_to(directory).parts)}
            files.pop("cancel",None)
            source = Path(__file__).parent
            files.update({f"framework/views3d/{p.name}":p for p in source.glob("*.py")})
            runtime = {"framework": __version__, "python": sys.version, "os": platform.platform(), "libraries": {}}
            for dependency in ("numpy","scipy","Pillow","pydantic","fastapi","uvicorn"):
                try:
                    runtime["libraries"][dependency] = version(dependency)
                except PackageNotFoundError:
                    pass
            requirements = [f"{name}=={ver}" for name,ver in runtime["libraries"].items()
                            if name in {"numpy","scipy","Pillow","pydantic"}]
            metadata = {
                "runtime.json": json.dumps(runtime,indent=2),
                "selection.json": json.dumps(status,indent=2),
                "framework/requirements.txt": "\n".join(requirements)+"\n",
                "REPLAY.md": ("# Replay\n\nRun `sha256sum -c SHA256SUMS` here after extraction. "
                              "With the pinned Python dependencies and freecadcmd on PATH, run "
                              "`PYTHONPATH=framework python -m views3d replay . --output ./replayed`. "
                              "Use `--attempt N` to replay a particular attempt.\n\n"
                              "The selection record identifies the best valid attempt. Each attempt includes "
                              "the exact inputs and validation status. Image comparisons include unmodeled "
                              "occluders and are diagnostic. Native CAD files can contain timestamps.\n"),
            }
            manifest = []
            with ZipFile(pending,"w",compression=ZIP_DEFLATED,compresslevel=5) as archive:
                for name,path in sorted(files.items()):
                    archive.write(path,name)
                    manifest.append(f"{digest(path)}  {name}")
                for name,content in metadata.items():
                    archive.writestr(name,content)
                    manifest.append(f"{hashlib.sha256(content.encode()).hexdigest()}  {name}")
                archive.writestr("SHA256SUMS","\n".join(sorted(manifest))+"\n")
            pending.replace(target)
    return {"job":job,"valid_candidate":status["best_attempt"],"zip":store.path(directory,target),"sha256":digest(target)}


def verify(directory):
    directory = Path(directory).resolve()
    for line in (directory/"SHA256SUMS").read_text().splitlines():
        checksum, name = line.split("  ",1)
        file = directory/name
        if not file.resolve().is_relative_to(directory) or digest(file) != checksum:
            raise ValueError(f"Evidence integrity failure in {name}")


def replay(directory, output, attempt=None):
    from .worker import run_attempt
    from .jobs import put
    import shutil

    directory = Path(directory).resolve()
    verify(directory)
    attempt = read(directory/"selection.json")["best_attempt"] if attempt is None else attempt
    if attempt is None or not 0 <= attempt < 40:
        raise ValueError("Specify a recorded attempt number")
    frozen = directory/"attempts"/f"{attempt:03}"
    output = Path(output).absolute()
    output.mkdir()
    with tempfile.TemporaryDirectory() as work:
        source = Path(work)
        for name in ("job.json","fixed_observations.json"):
            shutil.copyfile(directory/name,source/name)
        shutil.copytree(directory/"images",source/"images")
        for name in ("geometry.json","scene.json","observations.json"):
            shutil.copyfile(frozen/name,output/name)
        put(source/"active.json",{"options":read(frozen/"fit_options.json")})
        run_attempt(source,output)
    return read(output/"outcome.json")
