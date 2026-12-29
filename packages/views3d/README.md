# views3d implementation

`views3d` fits a shared editable CAD design from repeated instances in one photograph or from separate views of the same object. The Python library owns the deterministic fit and build. Open WebUI and the benchmark harness provide different callers for the same typed operations.

[Benchmark report and build artifacts](BENCHMARK_REPORT.md) · [Open WebUI and CLI usage](../../docs/views3d.md) · [Staged workflow and n8n](../../docs/views3d-workflow.md) · [Repository map](../../docs/repository-structure.md)

```mermaid
flowchart LR
    Photo[Original images] --> Job[Images and job state]
    Inputs[Scene, observations and geometry] --> Job
    Job --> Fit[Bounded CPU fit]
    Fit --> CAD[FreeCAD build and validation]
    CAD --> Render[Mesh renders and photo overlays]
    Render --> Score[Fixed evaluation and stopping policy]
    Score -->|Revise| Job
    Score -->|Finish| ZIP[CAD files and replay bundle]
```

## Where to start in the code

| Concern | Files and behavior |
| --- | --- |
| Public entry points | [`contract.py`](src/views3d/contract.py) validates and dispatches named tools. [`server.py`](src/views3d/server.py) exposes them as authenticated HTTP operations. [`cli.py`](src/views3d/cli.py) uses the same dispatch. |
| Input and coordinate model | [`schema.py`](src/views3d/schema.py) defines shared geometry, scale, cameras, poses, observations and the run policy. [`images.py`](src/views3d/images.py) preserves input pixels, validates image size and maps crop coordinates to the source. [`initialization.py`](src/views3d/initialization.py) seeds a camera and upright poses from regions of interest. |
| State and isolation | [`jobs.py`](src/views3d/jobs.py) stores original images, immutable numbered revisions, active attempt state and attempt results. The HTTP API scopes jobs to an authenticated user. Combined configuration validates all supplied documents before publishing revision pointers. |
| Numerical projection | [`expressions.py`](src/views3d/expressions.py) restricts parameter expressions to supported arithmetic. [`geometry.py`](src/views3d/geometry.py) evaluates features and shape graphs. [`cameras.py`](src/views3d/cameras.py) projects points through perspective or orthographic cameras. |
| Optimization | [`fitting.py`](src/views3d/fitting.py) jointly fits free geometry and scene parameters with bounded SciPy least squares, soft-L1 loss and multiple starts. It scores points against projected points and traces against closest projected segments. Its report records active bounds, projection-Jacobian rank and spread among near-best starts. |
| Native CAD | [`cad.py`](src/views3d/cad.py) invokes `freecadcmd` in a subprocess. [`freecad_worker.py`](src/views3d/freecad_worker.py) creates named editable FreeCAD objects, checks closed solids and overlapping volume, then verifies native reopen and STEP reimport. It exports FCStd, STEP, an STL compound and tessellated mesh data. |
| Visual evidence | [`render.py`](src/views3d/render.py) renders that tessellation into standard views and projects it back into each input camera. Photo overlays show the approximate alignment from fitted poses. |
| Iteration and export | [`worker.py`](src/views3d/worker.py) freezes each attempt and publishes the completed result. [`feedback.py`](src/views3d/feedback.py) selects the lowest valid fixed score and applies target-error, saturation, attempt, time and cancellation limits. [`artifacts.py`](src/views3d/artifacts.py) exports the inputs, revisions, CAD and render evidence with checksums and offline replay code. |

The repeated-instance mode uses one camera for a photo, one shared geometry, and independent rigid poses for the visible instances. Multi-view mode also shares geometry but allows a separate camera for each photograph. A measured or explicitly assumed dimension anchors scale. Image-space agreement describes the visible evidence and leaves hidden shape and material properties unresolved.

After the first fit, the scoring observations stay fixed. A later fit can use revised observations, but each candidate is still scored against the fixed set. The [host evaluator](../../benchmarks/views3d/evaluate.py) separately compares blind runs with withheld photo annotations and a completeness gate. A valid FreeCAD build demonstrates usable solid geometry. Photo accuracy also depends on matching semantic features and poses.

The [seating family](src/views3d/seating.py) takes model estimates for a chair with continuous curved arm supports and creates editable closed profiles. Its component contacts are explicit. The [benchmark protocol](../../benchmarks/views3d/seating_protocol.py) ranks views by fit error, obtains fresh local vision measurements for a poor view and submits a revised attempt. The [photo-edge stage](src/views3d/photo_edges.py) then fits the original JPEG's warm foreground boundaries and detected chair boxes before a native rebuild. The independent evaluator checks the resulting alignment separately.

## Refresh the report from recorded runs

With the host results directory present and the Python environment described in the usage guide, run this from the checkout root.

```sh
PYTHONPATH=packages/views3d/src .venv-views3d/bin/python benchmarks/views3d/report_photo.py \
  --results benchmark-artifacts --photo benchmarks/views3d/fixtures/armchairs-supplied.jpeg \
  --output packages/views3d/BENCHMARK_REPORT.md
```

The report generator reuses the saved renders and build files for the exact JPEG. The report assets are outside the Docker build context for the reconstruction runner. The previous historical-template report and its input-only provenance check are archived separately from the fresh runs.

## n8n example after visual review

Once you approve the rendered result, the first workflow can use the reviewed scene, geometry and observation JSON as a small reproducible example. The n8n workflow would orchestrate the existing package and expose both the successful export and the reason a job stops.

```mermaid
flowchart LR
    A[Manual Trigger] --> B[Stage images and create job]
    B --> C[Submit reviewed configuration]
    C --> D[Start fit]
    D --> E[Wait and poll status]
    E -->|Active| E
    E -->|Valid candidate| F[Show preview and approve]
    F -->|Approved| G[Download and verify ZIP]
    E -->|Failed or timed out| H[Return status and diagnostics]
```

The HTTP Request nodes would call `create_job`, `configure`, `fit_geometry`, `job_status`, `render_comparison` and `export`. A Wait node can pause between status calls and at the approval step. The workflow would keep the job ID and a deadline across polls, and use the export SHA-256 to check the downloaded binary. [n8n HTTP Request](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/) · [n8n Wait](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.wait/)

The current [Compose configuration](../../.devcontainer/docker-compose.yml) puts n8n on the default network and the reconstruction gateway on the internal sandbox network. The example would need a narrowly scoped internal connection, a dedicated workflow credential and a controlled way to stage images and retrieve its own artifacts. The existing [starter workflow](../../.devcontainer/n8n/workflow.json) provides the example format. The review point here is the documented design for a future importable workflow.
