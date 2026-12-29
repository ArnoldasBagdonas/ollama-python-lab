# Reconstruct a design from photographs

[Package implementation](../packages/views3d/README.md) · [Benchmark visuals and CAD files](../packages/views3d/BENCHMARK_REPORT.md)

Open WebUI 0.14.0 uses the **3d_from_views** machine with Open Terminal 0.19.1. The machine is available in the CPU, AMD GPU and AMD NPU Compose profiles. Numerical fitting and FreeCAD run on the CPU.

1. Reopen or rebuild the devcontainer, then run `make webui`. Sign in first on a new installation and run `make webui` again to seed the saved prompt for the first admin.
2. Open a chat with a local vision model that supports Native tool calling. Under the composer, select **Machine → 3d_from_views**. Enable **Native** under the chat or model controls where Function Calling is configurable.
3. Attach PNG, JPEG or WebP files after selecting the machine. Filesystem uploads appear in the machine’s working folder. Ask the agent to read the upload as an image. If the file chooser is unavailable, copy the files into the host checkout’s `workspace/3d_from_views/` folder and open them from the machine’s Files tab.
4. Type `/3d_from_views` and fill in the scene, mode, scale, deliverables and fidelity. If the prompt is unavailable to your account, paste [the prompt template](../prompts/3d_from_views.md) into the composer and fill in those fields directly. An admin can also create the command in **Workspace → Prompts** and grant access there.
5. The agent should create a job, inspect and crop images, declare shared geometry and visible correspondences, then call `views3d_fit_geometry`. Check `views3d_job_status`, review the comparison and revise the same job. A successful export contains the best valid attempt and the history. You can download it from the machine’s Files tab or open the returned path with `display_file`.
6. Open `design.FCStd` from the ZIP in FreeCAD. Open STEP to exchange solids and STL for a tessellated compound. The native document contains editable geometry and named components. Sketches may require manual constraints and fitted metadata does not drive sketch dimensions.

[Open Terminal connection documentation](https://docs.openwebui.com/features/open-terminal/setup/connecting/) · [OpenAPI documentation](https://docs.openwebui.com/features/tools/openapi-servers/) · [Prompt documentation](https://docs.openwebui.com/features/prompts/)

The pinned WebUI dispatches Native tools in a saved streaming chat. A plain non-streaming completion can return a tool request before any machine call runs. Use the shared tool contract through the CLI or provider harness for unattended benchmark runs.

## Inputs and workflow

| Mode | Input and gauge |
| --- | --- |
| `repeated` | One photo and two or more complementary poses. One camera and one model; set independent rigid transforms for each instance. For upright objects on a common floor, `views3d_seed_scene` seeds a perspective camera from user/model ROIs and yaw hints. |
| `multi_view` | Two or more photos, one pose per image and one design. Supply calibrated camera parameters or declare bounded camera variables with priors. Fix at least one world pose and a model frame to avoid redundant camera/object motion. |
| `single_view` | One photograph and one design. Restrict parameters with measured quantities or priors and expect depth and occluded shape to be weakly constrained. |
| `auto` | One file selects repeated mode. Multiple files select multi-view mode. |

All geometry uses millimeters and Z up. Pose XYZ Euler angles and camera yaw, elevation and roll are in radians. A perspective camera looks along +Y at zero yaw and elevation. Positive elevation looks down. Orthographic focal is pixels per mm. Perspective focal is in pixels. A CAD revolution angle is in degrees. Observation coordinates follow the exact input file orientation with the top-left at `(0,0)`. EXIF orientation is preserved as metadata. Crop coordinates map back by adding their origin. A scene can supply an explicitly visible polygon per instance. The Sobel edge image and Harris corners are diagnostic proposals. Occluded observations are omitted from optimization and unmodeled objects do not enter silhouette metrics.

Set `front_axis` on geometry to `+Y` or `-Y` to orient the standard front, rear and isometric CAD views. The default is `+Y`. Camera and object pose conventions are independent of this display setting.

Use an actual known measurement where available. Otherwise fix and document an assumed dimension. Use extra views or fixed camera metadata if the input leaves a dimension unconstrained. Out-of-plane dimensions, joints, occluded features and symmetry remain assumptions unless there is evidence for them. The diagnostics include projection-Jacobian rank, active bounds, low-confidence features and variation between near-best starts. These indicators describe sensitivity around the chosen model family.

### Typed tools

Each request except create includes the opaque job ID. Use `views3d schema` inside the runner or authenticated `GET /openapi.json` for JSON schemas. Requests and outputs use the following operations.

| Tool | Input and output |
| --- | --- |
| `views3d_create_job` | Workspace-relative or absolute paths under `/sandbox`, mode, description and optional policy. Returns job ID and exact original metadata. |
| `views3d_inspect_images` | Job. Returns original dimensions and viewable normalized paths. |
| `views3d_crop_image`, `views3d_extract_features` | Job, image ID, optional original XYXY box. Return crop origin and view path. Extraction adds edge and corner diagnostics. |
| `views3d_set_instances`, `views3d_seed_scene` | Fitted or calibrated scene, or upright ROI/yaw hints and scale for a single photo. Return scene revision. |
| `views3d_set_observations` | Observation list with image/instance/component/feature IDs, visibility, confidence, source and pixels. Point samples may use `[[x,y]]` or `[x,y]`. Returns observation revision. |
| `views3d_define_geometry`, `views3d_define_draft` | Full arithmetic geometry specification, or compact box/cylinder assembly with fractional landmarks. Return geometry revision. Draft bounding-box anchors approximate visible features. |
| `views3d_define_seating_frame` | Photo-estimated ratios for a chair whose curved arms continue to the floor. Returns editable profiles and required assembly contacts. |
| `views3d_configure` | Scene, observations and geometry. Returns all three saved revision names. |
| `views3d_fit_geometry` | Job and optional fit settings. Starts a frozen fit, native build, render and validation pass. Returns attempt number immediately. |
| `views3d_job_status`, `views3d_cancel_job` | Job. Return current history, best attempt, score and stop reason. Cancel preserves prior attempts. |
| `views3d_build_cad`, `views3d_render_comparison`, `views3d_validate` | Job and optional attempt index. Return retrievable files from the completed stage. Build requires valid CAD. |
| `views3d_export` | Job, optional evidence-only flag. Returns ZIP path, SHA-256 and best valid attempt index. |

For a repeated-scene job, pass this request.

```json
{"paths":["/sandbox/input/photo.webp"],"mode":"repeated","description":"Four upright copies","policy":{"patience":3,"min_improvement":0.1}}
```

This specification defines a measured mounting block.

```json
{
  "parameters": {
    "width": {"initial":80,"lower":80,"upper":80},
    "height": {"initial":24,"lower":16,"upper":42,"prior_sigma":8}
  },
  "scale": {"parameter":"width","kind":"measured","note":"Caliper width is 80 mm"},
  "frame": "Z up, origin centered across the front lower edge",
  "nodes": {"base":{"op":"box","origin":["-width/2",0,0],"size":["width",45,"height"]}},
  "components":{"MountingBlock":"base"},
  "features":{"top_left":{"component":"MountingBlock","point":["-width/2",0,"height"]}}
}
```

Quote all symbolic expressions. Supported arithmetic includes `+`, `-`, `*`, `/`, and `min`, `max`, `abs`, `sqrt`, `sin`, `cos`. Shape operations include boxes, Z-aligned cylinders, planar profiles of lines/arcs/cubic Béziers/open-uniform cubic B-splines, vector extrusion, revolution, solid loft, single-profile sweep, union/intersection/subtraction, rigid placement, mirror and linear repetition. All graph references point to earlier nodes. Polygon profiles use a closed sequence of line segments. Sweeps with nonplanar paths use a frozen wire. Freeform surfaces, automatic shape/topology discovery, fabrication-ready joinery, material stress checks and image-derived instance segmentation are outside this release.

### CLI, replay and benchmarks

Inside the machine terminal:

```sh
views3d --help
views3d schema define_geometry
views3d job create --images /sandbox/photo.webp --mode repeated
views3d configure --job JOB_ID --input config.json
views3d fit --job JOB_ID --wait
views3d validate --job JOB_ID
views3d export --job JOB_ID
```

In Python, instantiate `views3d.jobs.JobStore(state, workspace)` and use the methods there or `views3d.contract.dispatch`. The terminal CLI defaults to its own state directory under the working workspace. Typed WebUI jobs are private service state and use the machine tools.

For native developer checks, put FreeCAD 26.3's `freecadcmd` on PATH and install the pinned packages. The devcontainer already has both.

```sh
python3 -m venv .venv-views3d
.venv-views3d/bin/pip install -r .devcontainer/3d_from_views/requirements.lock
export VIEWS3D_PYTHON="$PWD/.venv-views3d/bin/python"
make check check-3d
make regression-3d
```

The extracted evidence ZIP includes a one-command replay with no provider calls.

```sh
sha256sum -c SHA256SUMS
PYTHONPATH=framework python -m views3d replay . --output ./replayed
```

From inside the optional AMD Linux profile, the GPU provider is `http://ollama-direct:11434` and the optional vision provider is `http://lemonade:13305`. From the host use the private Compose container addresses if the ports are unpublished. Set `VIEWS3D_OLLAMA` and `VIEWS3D_LEMONADE` accordingly. The harness queries installed inventory and never pulls weights.

```sh
make benchmark-3d-smoke
make benchmark-3d
make benchmark-3d MODEL=qwen3.6:35b
make benchmark-3d MODEL=qwen3.6:35b STRATEGY=compare
make benchmark-3d RUNS=3 PATIENCE=3 MIN_IMPROVEMENT=0.10 TIMEOUT=3600 ATTEMPTS=20
make evaluate-3d
```

Set `VIEWS3D_RESULTS` to an empty output directory for an independent experiment. Use `RESUME=1` to skip complete rows from the same experiment. The default `RESIDENCY=mixed` records cold versus resident behavior. `RESIDENCY=cold` unloads models loaded by the current Ollama experiment between runs. `RESIDENCY=warm` preloads a model and records that setup separately. Hybrid sends the image to Lemonade and structured findings to the main Ollama model through the trusted benchmark orchestrator.

The benchmark defaults to the supplied JPEG and `GEOMETRY_AUTHORING=seating` with four fits. After locating all four chairs, it measures focused crops, checks side labels and pose envelopes, and refits after remeasuring a poorly aligned view. The make target also runs photo-edge refinement and native rebuild, and `make evaluate-3d` scores the resulting models against the evaluator-only JPEG annotations. Use `GEOMETRY_AUTHORING=draft` for the older box/cylinder control and `GEOMETRY_AUTHORING=full` for the full CAD grammar. Supply `VIEWS3D_IMAGE` and the matching `VIEWS3D_REFERENCE` when evaluating a different input.

For a hybrid crop experiment, set `HYBRID_CROP=1`. The harness uses the largest valid instance region from the NPU’s full-photo observations. It sends a framework-generated crop to the NPU and converts its normalized point back to original pixels. The GPU receives the structured crop observation as text. The harness retries malformed crop output once and can continue using the full-photo observations within its time budget.

### Benchmark deadlines

Use `model-config/models.gpu.json` to configure the defaults and per-model overrides. Each model groups its usual token capacity under `context`, its upper bound under `max_context`, and any benchmark timeout overrides under `request_timeout_seconds` and `run_timeout_seconds`. The catalog defaults are 300 seconds per provider request and 3600 seconds per reconstruction run. The two longer-running GPU presets allow 420 seconds per request.

The inference harness applies the smaller of the remaining run budget and the per-request deadline. `TIMEOUT` and `REQUEST_TIMEOUT` override the catalog for an experiment. A longer deadline gives the model more time to emit tools and refine the draft. It does not repair malformed tool arguments or poor correspondences. Keep the same model context, token limits, image and attempt policy when measuring the effect of a timeout change.

Ollama’s `OLLAMA_LOAD_TIMEOUT` controls stalled loading at the server. `OLLAMA_KEEP_ALIVE` and the API’s `keep_alive` determine how long a model remains loaded. A token limit such as `num_predict` is separate from all three timers. These benchmark policies apply to the unattended provider harness. [Ollama server settings](https://github.com/ollama/ollama/blob/main/envconfig/config.go) · [Ollama chat API](https://docs.ollama.com/api/chat)

```sh
make benchmark-3d MODEL=muse-glimmer-1.5:30b RUNS=1 ATTEMPTS=4 TIMEOUT=900 REQUEST_TIMEOUT=420 VIEWS3D_RESULTS=timing-comparison
```

### Scoring and evidence

The controller freezes the first visible validation observations, or a programmatically supplied immutable evaluator, before fit attempt 0. It scores confidence-weighted normalized Euclidean pixel residuals, using the image diagonal as denominator. Each unmatched or behind-camera sample receives a 0.10 diagonal penalty and fails full feedback coverage. Trace samples use closest projected piecewise-linear segments. Native geometry validation rejects invalid/nonclosed solids, undeclared common volume above 0.01 mm³, missing explicitly expected contacts within 0.1 mm, native reopen or STEP re-import failures. Unseen regions are recorded and image residuals remain in pixels.

The rolling controller defaults to three subsequent attempts and 10% improvement in the best valid score. It records saturation, target, timeout, cancellation, maximum attempts and no-valid-attempt separately. Invalid fitted attempts cannot replace the best. Rejected configuration calls remain tool errors and do not start an attempt. Model-specific feedback scores describe progress within each job. Compare configurations with the separate fixed, host-only photo evaluation in `benchmarks/views3d/evaluate.py`. The frozen reference annotations were selected during the historical assisted reconstruction. They are independent of blind model context and provide image-space evaluation.

### Machine boundaries and operations

The execution runner runs as an unprivileged UID with dropped capabilities, read-only root, CPU/memory/PID caps and a private internal Docker network. Its gateway accepts ingress only from the frontend bridge and blocks reverse tunnels and unused browser and desktop paths. The trusted typed service is on the frontend bridge. It requires the machine key and a verified WebUI user ID, checks job ownership, keeps revisions private, and publishes explicitly requested files back into the machine workspace. Use the existing trusted local machine access controls. Files published inside the shared terminal workspace are accessible to users or shell processes allowed on that machine.

Inputs are limited to 12 images, 25 MiB per file and 20 megapixels per decoded image. The gateway limits typed JSON requests to 1 MiB. Upload reads and generated publication use directory-relative no-follow opens. Resource bounds also cover geometry graph size, per-job storage, fixture counts, attempts, tessellation and subprocess elapsed time. Geometry has no shell or arbitrary code input. EXIF and other input text are data. The general `sandbox` remains a separate machine and keeps its CAD desktop. A 3d_from_views FCStd can be opened locally from the downloaded file.
