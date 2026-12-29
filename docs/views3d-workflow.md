# Staged photo-to-CAD workflow

Start with the least detailed model that explains the visible object. A chair can begin with a seat plane, a back plane, a connected support frame, and the two dominant arm profiles. Add a slat gap, bevel, or separate gusset when the photos show evidence for it or a supplied measurement requires it. Each addition creates a revision that the workflow can compare with the simpler one.

```mermaid
flowchart TD
  A[Images, object scope and scale] --> B[Visible observations with confidence]
  B --> C[Coarse editable FreeCAD assembly]
  C --> D[Lock shape and fit camera and poses]
  D --> E[Open the few dimensions supported by evidence]
  E --> F{CAD integrity and held-out alignment}
  F -->|Unreliable or occluded measurements| B
  F -->|Same missing feature across views| G[Add one justified detail]
  G --> E
  F -->|Adequate fit or unresolved ambiguity| H[Visual review and export]
```

| Stage | Output | Gate |
| --- | --- | --- |
| Ingest | Exact images, target objects, view IDs, scale or known dimensions | Identify the intended objects and the camera views. Record whether scale is measured or assumed. |
| Observe | Per-view landmarks, edge traces, approximate object bounds and visibility | Prioritize long visible edges, contact points and distinct corners. Ignore occluded landmarks and label uncertainty. |
| Build coarse | Named FreeCAD components with a small parameter set, expected contact pairs and stable feature IDs | Closed solids, required contacts and no undeclared overlaps. This is the assembly check before photo fitting. |
| Register | One pose per object instance and calibrated or estimated camera parameters | Hold the model dimensions fixed. Check projected alignment on the observed views before opening shape parameters. |
| Refine | Fitted parameter values, overlays, residuals and an observability diagnostic | Open a small group of dimensions such as seat depth, back height or arm curvature. Use limits and priors for dimensions that trade off with camera or pose. Compare candidates on the same held-out observations. |
| Revise topology | A new model revision containing one new, named feature | A residual that remains in corresponding locations across views can justify a new profile or part. Suspect correspondence errors when the residual moves with the view or disappears after pose correction. Keep unchanged dimensions locked. |
| Release | Approved native exports, best validated revision and an audit log | Check CAD and visual alignment. Ask for a measurement or another view when the evidence leaves a consequential dimension unresolved. |

## Benchmark the optimizer separately

The [optimizer control](../benchmarks/views3d/optimizer_control.py) uses the verified, hand-ported historical armchair as its known model. It uses trusted same-image correspondences with entire observation records reserved for scoring. The photo-only benchmark stays separate.

The first control freezes every design dimension and adjusts only the shared camera and the four floor-plane poses. The second freezes the camera and poses, deliberately perturbs three dimensions, and asks the shape fit to recover them. Compare the before-and-after pixel errors, valid FreeCAD rebuild, fitted values and the actual number of unlocked variables. These checks isolate the numerical stage from vision labeling and geometry authoring. A holdout within one photo checks alignment in that photo. Extra held-out views are needed to measure generalization to unseen cameras.

## Where each tool fits

| Tool | Role |
| --- | --- |
| Python and FreeCAD | Own the geometry schema, numerical objectives, camera and pose estimates, constraints, revision ledger, native exports and error metrics. A bounded optimizer run belongs inside the service. |
| Open WebUI | Inspect source images and overlays, ask an agent to propose observations or geometry changes, and review the result interactively. |
| n8n | Orchestrate job submission, status polling, branching and review. Separate sub-workflows can call observation extraction, coarse fitting and detail revision through the API. A Wait node can pause between status calls or wait for a review result. [HTTP Request](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/) · [Wait](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.wait/) · [Sub-workflows](https://docs.n8n.io/flow-logic/subworkflows/) |

The first n8n example can run the fit-only workflow with a reviewed model and observations. It submits the inputs, tracks the job ID, shows the overlay, and pauses for review. A later branch can add details by passing a versioned geometry revision back to the same API. The geometry code and objective stay testable independently of the workflow editor.
