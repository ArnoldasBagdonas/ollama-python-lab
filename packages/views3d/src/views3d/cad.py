"""Subprocess boundary for the pinned FreeCAD AppImage ABI."""

import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
from tempfile import TemporaryDirectory

from .geometry import numeric_nodes


def build(geometry, parameters, directory, timeout=160):
    command = shutil.which(os.environ.get("VIEWS3D_FREECAD", "freecadcmd"))
    if command is None:
        raise RuntimeError("freecadcmd is missing. Install it or set VIEWS3D_FREECAD.")
    directory.mkdir()
    worker = str(Path(__file__).with_name("freecad_worker.py").resolve())
    request = {"nodes": numeric_nodes(geometry, parameters), "components": geometry.components,
               "allowed_overlaps": geometry.allowed_overlaps, "expected_contacts": geometry.expected_contacts,
               "parameters": parameters, "scale": geometry.scale.model_dump(), "frame": geometry.frame}
    (directory/"cad_request.json").write_text(json.dumps(request, allow_nan=False, indent=2))
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "FREECAD_QT_QPA_PLATFORM": "offscreen",
           "VIEWS3D_CAD_OUTPUT": str(directory.resolve())}
    with TemporaryDirectory(prefix="views3d-freecad-") as home, (directory/"freecad.log").open("w") as log:
        env.update(HOME=home, XDG_CONFIG_HOME=home, XDG_DATA_HOME=home, XDG_CACHE_HOME=home)
        process = subprocess.Popen([command, "-c"], stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                                   env=env, text=True)
        try:
            process.communicate(f"exec(compile(open({worker!r}).read(), {worker!r}, 'exec'))\n", timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.send_signal(signal.SIGKILL)
            process.wait()
            raise TimeoutError("FreeCAD execution timed out") from exc
    target = directory/"cad_report.json"
    if process.returncode or not target.is_file():
        raise RuntimeError("FreeCAD did not complete. See freecad.log.")
    return json.loads(target.read_text())
