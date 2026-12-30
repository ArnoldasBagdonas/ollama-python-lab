"""Workspace CAD operations for MCP stdio clients and Open WebUI."""

import asyncio
import base64
import collections
import json
import math
import mimetypes
import os
import re
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from mcp.server.fastmcp import FastMCP
from mcp.types import ImageContent, TextContent
from starlette.responses import JSONResponse, PlainTextResponse

server = FastMCP("Lab CAD", host="127.0.0.1", port=8765, stateless_http=True, json_response=True)
HERE = Path(__file__).resolve().parent
WORKSPACE = Path("/workspace")
OUTPUT = WORKSPACE / ".cad-output"
CAD_ENV = {
    "PATH": os.defpath + ":/usr/local/bin",
    "HOME": f"/tmp/ollama-lab-cad-{os.getuid()}/home",
    "LANG": "C.UTF-8",
    "LIBGL_ALWAYS_SOFTWARE": "1",
    "QT_X11_NO_MITSHM": "1",
}
DISPLAY_ENV = {
    **CAD_ENV, "DISPLAY": ":99", "XAUTHORITY": f"/tmp/ollama-lab-cad-{os.getuid()}/Xauthority",
}


@server.custom_route("/health", methods=["GET"])
async def health(_request):
    return PlainTextResponse("ok")


def workspace_file(filename: str, suffixes: set[str]) -> Path:
    candidate = WORKSPACE / filename
    if not candidate.is_relative_to(WORKSPACE) or ".." in candidate.parts:
        raise ValueError("CAD file paths must stay inside the workspace")
    path = candidate.resolve(strict=True)
    if not path.is_relative_to(WORKSPACE) or not path.is_file() or path.suffix.lower() not in suffixes:
        raise ValueError(f"Choose an existing workspace file of type {', '.join(sorted(suffixes))}")
    return path


def job_directory(prefix: str) -> Path:
    OUTPUT.mkdir(exist_ok=True)
    if OUTPUT.is_symlink() or not OUTPUT.is_dir() or OUTPUT.resolve().parent != WORKSPACE:
        raise ValueError("The CAD output directory must be a regular directory inside the workspace")
    return Path(tempfile.mkdtemp(prefix=prefix + "-", dir=OUTPUT))


def run(command, *, env=CAD_ENV, input_text=None, timeout=120):
    Path(CAD_ENV['HOME']).mkdir(parents=True, mode=0o700, exist_ok=True)
    result = subprocess.run(
        command, input=input_text, env=env, cwd=WORKSPACE,
        text=True, capture_output=True, timeout=timeout, check=False,
    )
    if result.returncode:
        raise RuntimeError(f"{Path(command[0]).name} exited with code {result.returncode}: "
                           f"{(result.stderr or result.stdout)[-1200:].strip()}")
    return result.stdout


def require_screen():
    if not Path(DISPLAY_ENV["XAUTHORITY"]).is_file():
        raise ValueError("Start the shared CAD desktop with make screen")
    run(["xdpyinfo"], env=DISPLAY_ENV, timeout=5)


def rule_report(kind: str, filename: str, schematic_parity=False) -> dict:
    suffix = {".kicad_pcb"} if kind == "drc" else {".kicad_sch"}
    source = workspace_file(filename, suffix)
    report = job_directory(kind) / "report.json"
    command = ["kicad-cli", "pcb" if kind == "drc" else "sch", kind, "--format", "json", "-o", str(report)]
    schematic = source.with_suffix(".kicad_sch")
    parity = schematic_parity and schematic.is_file()
    if parity:
        workspace_file(str(schematic), {".kicad_sch"})
        command.append("--schematic-parity")
    run([*command, str(source)])
    data = json.loads(report.read_text())
    counts = collections.Counter()
    groups = [data.get("violations", []), data.get("unconnected_items", []),
              data.get("schematic_parity", [])]
    groups.extend(sheet.get("violations", []) for sheet in data.get("sheets", []))
    for group in groups:
        counts.update(item.get("severity", "unknown") for item in group)
    result = {"report": str(report), "violations": sum(counts.values()), "severity": dict(counts)}
    if kind == "drc":
        result["schematic_parity"] = parity
    return result


@server.tool()
def kicad_erc(schematic: str) -> dict:
    """Run KiCad electrical rules on a workspace .kicad_sch file. Return the report path and counts."""
    return rule_report("erc", schematic)


@server.tool()
def kicad_drc(board: str, schematic_parity: bool = True) -> dict:
    """Run KiCad design rules on a workspace .kicad_pcb file. Include its matching schematic when available."""
    return rule_report("drc", board, schematic_parity)


@server.tool()
def kicad_export_step(board: str) -> dict:
    """Export a workspace KiCad board and available 3D components to a new STEP file."""
    source = workspace_file(board, {".kicad_pcb"})
    output = job_directory("board") / "board.step"
    run(["kicad-cli", "pcb", "export", "step", "-o", str(output), str(source)])
    if not output.is_file():
        raise RuntimeError("KiCad did not produce the STEP file")
    return {"step": str(output)}


def freecad(job: dict, directory: Path) -> dict:
    binary = shutil.which("freecadcmd") or shutil.which("FreeCADCmd")
    if not binary:
        for folder in Path("/usr/lib").glob("freecad*/bin"):
            binary = next((str(folder / name) for name in ("freecadcmd", "FreeCADCmd")
                           if (folder / name).is_file()), None)
            if binary:
                break
    if not binary:
        binary = shutil.which("freecad") or shutil.which("FreeCAD")
    if not binary:
        raise RuntimeError("The FreeCAD console binary is missing")
    request_path = directory / "request.json"
    response_path = directory / "result.json"
    request_path.write_text(json.dumps(job))
    env = {**CAD_ENV, "QT_QPA_PLATFORM": "offscreen", "FREECAD_QT_QPA_PLATFORM": "offscreen", "LAB_CAD_JOB": str(request_path),
           "LAB_CAD_RESULT": str(response_path)}
    script = str(HERE / "freecad_job.py")
    run([binary, "-c"], env=env,
        input_text=f"exec(compile(open({script!r}).read(), {script!r}, 'exec'))\n")
    if not response_path.is_file():
        raise RuntimeError("The FreeCAD console did not execute the CAD job")
    result = json.loads(response_path.read_text())
    if "error" in result:
        raise ValueError(result["error"])
    return result


SHAPES = {".fcstd", ".step", ".stp"}


@server.tool()
def freecad_measure(file: str, object_name: str = "", reference: str = "") -> dict:
    """Measure an FCStd or STEP file in millimeters. Optionally compare with a second file in the same coordinate system."""
    source = workspace_file(file, SHAPES)
    target = workspace_file(reference, SHAPES) if reference else ""
    return freecad({"operation": "measure", "input": str(source), "reference": str(target),
                    "object": object_name}, job_directory("measure"))


@server.tool()
def freecad_build_enclosure(board: str, wall_mm: float = 2, clearance_mm: float = 1,
                            floor_mm: float = 2, inside_height_mm: float = 10) -> dict:
    """Build an editable open-top tray around a workspace STEP board at its original placement."""
    source = workspace_file(board, {".step", ".stp"})
    values = {"wall": wall_mm, "clearance": clearance_mm, "floor": floor_mm, "height": inside_height_mm}
    for key, value in values.items():
        minimum = 0 if key == "clearance" else 0.1
        if not math.isfinite(value) or not minimum <= value <= 1000:
            raise ValueError(f"{key} must be between {minimum} and 1000 mm")
    directory = job_directory("enclosure")
    output = directory / "enclosure.FCStd"
    result = freecad({"operation": "tray", "input": str(source), "output": str(output), **values}, directory)
    return {"document": str(output), **result}


@server.tool()
def cad_open(file: str) -> dict:
    """Open a workspace CAD file in the shared desktop. Starts neither the desktop nor a host app."""
    apps = {".kicad_pcb": "pcbnew", ".kicad_sch": "eeschema", ".fcstd": "freecad",
            ".stp": "freecad", ".step": "freecad"}
    source = workspace_file(file, set(apps))
    require_screen()
    command = apps[source.suffix.lower()]
    if command == "freecad" and not shutil.which(command):
        command = "FreeCAD"
    directory = job_directory("open")
    with (directory / "application.log").open("w") as log:
        process = subprocess.Popen([command, str(source)], cwd=source.parent, env=DISPLAY_ENV,
                                   stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    try:
        process.wait(timeout=0.35)
    except subprocess.TimeoutExpired:
        pass
    if process.returncode not in (0, None):
        raise RuntimeError(f"{command} failed. Read {directory / 'application.log'}")
    return {"file": str(source), "display": ":99"}


def active_cad_window() -> str:
    require_screen()
    window = run(["xdotool", "getactivewindow"], env=DISPLAY_ENV, timeout=5).strip()
    window_class = run(["xprop", "-id", window, "WM_CLASS"], env=DISPLAY_ENV, timeout=5).lower()
    classes = re.findall(r'"([^"]+)"', window_class)
    if not any(name.rsplit(".", 1)[-1] in {"freecad", "kicad", "pcbnew", "eeschema"} for name in classes):
        raise ValueError("Focus a KiCad or FreeCAD window on the shared desktop before sending input")
    return window


@server.tool()
def cad_screen_click(x: int, y: int, button: int = 1) -> dict:
    """Click a point from a current CAD desktop screenshot inside the focused CAD window. Buttons 4 and 5 scroll."""
    window = active_cad_window()
    bounds = run(["xwininfo", "-id", window], env=DISPLAY_ENV, timeout=5)
    keys = ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")
    values = [re.search(rf"^\s*{key}:\s*(-?\d+)", bounds, re.MULTILINE) for key in keys]
    if not all(values):
        raise RuntimeError("Could not locate the active CAD window")
    left, top, width, height = (int(match.group(1)) for match in values)
    if button not in (1, 2, 3, 4, 5) or not (left <= x < left + width and top <= y < top + height):
        raise ValueError("Use a supported mouse button and a point inside the active CAD window")
    run(["xdotool", "mousemove", str(x), str(y), "click", str(button)], env=DISPLAY_ENV, timeout=5)
    return {"x": x, "y": y, "button": button}


@server.tool()
def cad_screen_key(key: str) -> dict:
    """Send one key or chord such as Return, Escape, Tab or ctrl+s to the focused CAD window."""
    active_cad_window()
    if not re.fullmatch(r"(?:(?:ctrl|shift|alt)\+){0,3}(?:[a-zA-Z0-9]|F(?:[1-9]|1[012])|Return|Escape|Tab|BackSpace|Delete|Up|Down|Left|Right|Home|End|space)", key):
        raise ValueError("Supply a single X11 key or a ctrl, shift or alt chord, such as ctrl+s")
    run(["xdotool", "key", "--clearmodifiers", key], env=DISPLAY_ENV, timeout=5)
    return {"key": key}


@server.tool()
def cad_screen_type(text: str) -> dict:
    """Type a short printable ASCII value into the focused KiCad or FreeCAD control."""
    active_cad_window()
    if not re.fullmatch(r"[ -~]{1,256}", text):
        raise ValueError("Supply 1–256 printable ASCII characters without line breaks")
    run(["xdotool", "type", "--clearmodifiers", "--", text], env=DISPLAY_ENV, timeout=10)
    return {"characters": len(text)}


@server.tool()
def cad_screen_capture() -> list[TextContent | ImageContent]:
    """Capture the exact CAD display shown by make screen. Also return a workspace path for NPU review."""
    require_screen()
    output = job_directory("screen") / "screen.png"
    run(["scrot", str(output)], env=DISPLAY_ENV, timeout=10)
    return [TextContent(type="text", text=f"Screenshot: {output}"),
            ImageContent(type="image", mimeType="image/png",
                         data=base64.b64encode(output.read_bytes()).decode("ascii"))]


def npu_api(path: str, data: bytes = None, content_type: str = "application/json", timeout: int = 180):
    url = os.environ.get("LAB_NPU_URL")
    if not url:
        raise ValueError("This tool requires the Linux AMD GPU and NPU devcontainer")
    request = Request(url.rstrip("/") + path, data=data, headers={"Content-Type": content_type})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"Lemonade rejected the request ({error.code}): {error.read(1200).decode(errors='replace')}") from error
    except URLError as error:
        raise RuntimeError("The devcontainer’s Lemonade service is unavailable. Reopen the devcontainer in VS Code.") from error


def installed_npu():
    return {entry["id"]: entry for entry in npu_api("/models", timeout=10)["data"]
            if entry.get("recipe") == "flm" and entry.get("downloaded", True)}


def npu_model_id(tag):
    return tag.replace(":", "-") + "-FLM"


def npu_catalog():
    catalog = Path(os.environ["LAB_GPU_CATALOG"]).with_name("models.npu.json")
    return json.loads(catalog.read_text(encoding="utf-8-sig"))


@server.tool()
def npu_models():
    """List only installed FastFlowLM models, their capabilities, and suitable tasks."""
    config = npu_catalog()
    tags = {npu_model_id(tag): tag for group in config["models"] for tag in group["models"]}
    models = []
    for model, entry in installed_npu().items():
        tag = tags.get(model, entry.get("checkpoint") or model)
        models.append({
            "id": model,
            "tag": tag,
            "capabilities": entry.get("labels", []),
            "tasks": [group["name"] for group in config["models"] if tag in group["models"]],
            "description": config["model_descriptions"].get(tag),
            "starting_context": config["context"].get(tag),
            "max_context": config["max_context"].get(tag),
        })
    return {"models": models}


IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp"}
IMAGE_LIMIT = 12 * 1024 * 1024
AUDIO_LIMIT = 25 * 1024 * 1024


def bounded_read(file, limit):
    details = os.fstat(file.fileno())
    if not stat.S_ISREG(details.st_mode) or details.st_size > limit:
        raise ValueError(f"Choose a regular file of at most {limit // (1024 * 1024)} MB")
    data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Choose a file of at most {limit // (1024 * 1024)} MB")
    return data


@server.tool()
def npu_inspect_reference(image: str, question: str, model: str = "") -> str:
    """Inspect one workspace photo, drawing, or rendered view for visible CAD features and dimension callouts."""
    source = workspace_file(image, IMAGE_TYPES)
    with source.open("rb") as file:
        return inspect_npu_image(source.name, bounded_read(file, IMAGE_LIMIT), question, model)


def inspect_npu_image(filename: str, content: bytes, question: str, model: str = "") -> str:
    if len(question) > 4000:
        raise ValueError("Keep the visual question under 4000 characters")
    installed = installed_npu()
    config = npu_catalog()
    tags = {npu_model_id(tag): tag for tag in config["context"]}
    candidates = ([model, npu_model_id(model)] if model else
                  [npu_model_id(entry["model"]) for entry in config["recommended"]] + list(installed))
    model_id = next((candidate for candidate in candidates
                     if "vision" in installed.get(candidate, {}).get("labels", [])), None)
    if model_id is None:
        raise ValueError("Choose an installed NPU vision model")
    data = base64.b64encode(content).decode("ascii")
    media_type = mimetypes.guess_type(filename)[0]
    body = {"model": model_id, "messages": [
        {"role": "system", "content": "Describe visible evidence. For CAD references, separate visible "
         "features and printed dimensions from guesses. Preserve units and flag occluded features or "
         "measurements that need another view or a known scale."},
        {"role": "user", "content": [{"type": "text", "text": question},
                                      {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{data}"}}]},
    ], "max_tokens": 1024}
    context = config["context"].get(tags.get(model_id))
    if context is not None:
        body["ctx_size"] = context
    result = npu_api("/chat/completions", json.dumps(body).encode())
    return result["choices"][0]["message"]["content"]


@server.tool()
def npu_transcribe(audio: str, language: str = "") -> str:
    """Transcribe a workspace WAV file with the optional FastFlowLM Parakeet model. Use lt for Lithuanian or en for English."""
    source = workspace_file(audio, {".wav"})
    with source.open("rb") as file:
        return transcribe_npu_audio(bounded_read(file, AUDIO_LIMIT), language)


def transcribe_npu_audio(content: bytes, language: str = "", model: str = "parakeet-tdt-v3:0.6b") -> str:
    if language and not re.fullmatch(r"[a-z]{2}", language):
        raise ValueError("Use a two-letter language code, or omit it for automatic detection")
    installed = installed_npu()
    model = model if model in installed else npu_model_id(model)
    if "transcription" not in installed.get(model, {}).get("labels", []):
        raise ValueError("Choose an installed NPU transcription model")
    boundary = uuid4().hex
    fields = {"model": model}
    if language:
        fields["language"] = language
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
             for key, value in fields.items()]
    parts += [f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\n'
              'Content-Type: audio/wav\r\n\r\n'.encode(), content, f'\r\n--{boundary}--\r\n'.encode()]
    return npu_api("/audio/transcriptions", b"".join(parts), f"multipart/form-data; boundary={boundary}")["text"]


def sandbox_file(filename, suffixes, limit):
    path = Path(filename.removeprefix("/sandbox/"))
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Choose a file inside /sandbox")
    if path.suffix.lower() not in suffixes:
        raise ValueError(
            "Pass the file's /sandbox path, including its extension. "
            "For a chat upload, select sandbox and attach the file with Chat Uploads set to Filesystem."
        )
    # Hold the directory descriptors while opening each component. The Sandbox
    # can rename files concurrently, so a resolved-path check alone is insufficient.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(WORKSPACE / "sandbox", flags)
    try:
        for component in path.parts[:-1]:
            next_directory = os.open(component, flags, dir_fd=directory)
            os.close(directory)
            directory = next_directory
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(descriptor, "rb") as file:
            return path.name, bounded_read(file, limit)
    finally:
        os.close(directory)


@server.custom_route("/sandbox/npu/{operation}", methods=["GET", "POST"])
async def sandbox_npu(request):
    if not os.environ.get("LAB_NPU_URL"):
        return JSONResponse({"error": "The NPU profile is unavailable"}, status_code=404)
    operation = request.path_params["operation"]
    try:
        if operation == "models" and request.method == "GET":
            return JSONResponse(await asyncio.to_thread(npu_models))
        if operation == "inspect-reference" and request.method == "POST":
            payload = await request.json()
            filename, content = await asyncio.to_thread(sandbox_file, payload["image"], IMAGE_TYPES, IMAGE_LIMIT)
            result = await asyncio.to_thread(
                inspect_npu_image, filename, content, payload["question"], payload.get("model", ""),
            )
            return JSONResponse({"observations": result})
        if operation == "transcribe" and request.method == "POST":
            payload = await request.json()
            _, content = await asyncio.to_thread(sandbox_file, payload["audio"], {".wav"}, AUDIO_LIMIT)
            result = await asyncio.to_thread(
                transcribe_npu_audio, content, payload.get("language", ""),
                payload.get("model", "parakeet-tdt-v3:0.6b"),
            )
            return JSONResponse({"transcript": result})
        return JSONResponse({"error": "Unknown Sandbox NPU operation"}, status_code=404)
    except (AttributeError, KeyError, TypeError, ValueError, OSError) as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except RuntimeError as error:
        return JSONResponse({"error": str(error)}, status_code=502)


if __name__ == "__main__":
    server.run(transport="streamable-http" if sys.argv[1:] == ["http"] else "stdio")
