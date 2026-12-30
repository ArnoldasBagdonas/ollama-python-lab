# Step 2 and the fit handoff

The n8n workflow reads the target scope from `inputs/shared-geometry.md`. The locator, inventory, assembly proposal, measurement, and blind review use that scope. The model picks two coarse solids from the current inventory, and the workflow assigns the physical face and feature IDs used for measurement.

## Run and inspect

1. Run `image-to-freecad` in n8n. **Archive Run** creates `step1/run-N/` and `step2/run-N/` from the n8n execution ID, freezes the source photos and target, and writes the executed graph to `step2/run-N/workflow.json`. The workflow reads from the frozen inputs.
2. Open `step2/run-N/component-catalog.json` for the inventory and proposed pair. Open the candidate overlays in the same folder to see the model's estimates. Cyan is the pose anchor and magenta is the second solid. A cross marks the first estimate, an open circle marks the blind review, and a filled circle marks an agreed point. `review-status.json` records the raw estimates and rejection reasons.
3. If `inputs/reviewed-source-landmarks.json` is available, the workflow reuses checked source pixels when the target and source photo checksums match. It binds those pixels to unambiguous current crops and to the named physical faces of the model's proposed pair. This file records reviewed measurements for specific photos, including partial traces along visible edges. The model continues to build the catalog and choose the seed.
4. To approve a new set of candidates, place `reviewed-measurements.json` in `step2/run-N/` with `reviewedBy`, the exact `geometry` and `manifest` from that run, and separate `observations` and `validationObservations` objects in the `views3d` format. Set `source` to `manual` for independently inspected pixels. Include four checked, noncollinear corners on one physical anchor face per occurrence, at least two fitted occurrences, and at least two training and one separate held-out point on the second solid. Set `excludedCropIds` for unusable crops and omit their observations. Execute **Write Fit Handoff** using the same execution's candidate data. The fitter consumes `fit-handoff.json` when its status is `ready`.

For example, the checked evidence in `reference-packet/` is packaged by the review-gate test below. Those observations came from two annotated occurrences in the same source photo. They are separate from the automatic candidate evidence.

## Reproduce the reference and checks

From the repository root with the `views3d` environment active and `freecadcmd` on PATH:

```bash
project=workspace/n8n/image-to-freecad
node "$project/step2-tools/audit_prompts.cjs" "$project/image-to-freecad.json"
node "$project/step2-tools/check_review_gate.cjs" "$project/image-to-freecad.json" /tmp/step2-proven-fit-handoff.json
PYTHONPATH=packages/views3d/src .venv-views3d/bin/python \
  "$project/step2-tools/fit_handoff.py" /tmp/step2-proven-fit-handoff.json \
  "$project/inputs" /tmp/step3-reference-result
```

The reference fit estimated two rigid poses with 12/12 rank and two shared translation parameters with 2/2 rank. The one independent held-out point moved from 6.64 to 5.67 px error and the FreeCAD worker rebuilt and reopened two closed solids. The projected extent of the second solid on the right instance is imperfect. This test proves the packet, solver, review gate, and native export path on the source photo. It is a small control with assumed focal length and scale.

## Fit a live run

```bash
project=workspace/n8n/image-to-freecad
run=run-148
handoff=fit-handoff-reviewed.json
destination=$(mktemp -d)
PYTHONPATH=packages/views3d/src .venv-views3d/bin/python \
  "$project/step2-tools/fit_handoff.py" "$project/step2/$run/$handoff" \
  "$project/step1/$run/inputs" "$destination"
```

For a new run, use its `fit-handoff.json`. Run 148 has a separate reviewed revision so the original execution's handoff remains available.

The fit writes projection overlays, the rank and held-out error report, and native FreeCAD outputs. When reviewed curves lie on the second solid, the fitter uses them to refine the poses jointly with the shape before locking the poses for the shape check. Two parallel reviewed edges on that solid can also constrain the span between them when the shared target description provides a span range. A high anchor rank can coexist with a visibly incorrect tilt when the anchor covers one shallow plane. Inspect the projections as well as the report. [Iteration history](../step2/iteration-history.md)

## Landmark checks and the fit seed

The inventory records visible face directions and the assembly model chooses the solids. The optional `seed-priors` block in `shared-geometry.md` supplies aspect ratios, starting spans, and relative placement ranges for named components. The workflow applies those ranges when the model chooses the matching parts.

The pose anchor has separate landmark IDs for its two opposing broad faces. Each measurement request uses the existing Step 1 crop. A separate blind review reads the same image once, with `retryCount` incremented from 0 to 1. The workflow checks both results for face and coordinate agreement. It also checks the geometric corner order and uses the source aspect range when a complete measured face has one. The review report retains both estimates and lists how many anchor and secondary points survived per crop.

The revised seed and independently checked points from two occurrences in `input001.jpeg` passed the Step 3 reference fit. The one held-out point moved from 21.89 to 5.54 original-photo pixels. Both pose and shape fits had full rank, and FreeCAD built two valid closed solids. This checks the handoff and seed with reviewed evidence under assumed focal length and scale.

## Minimum size for model images

Set `min_size` in **Decode Prompt**. It applies to occurrence detection, part inventory, assembly proposals, and landmark measurement. For any model image of width `w` and height `h`, the workflow uses `max(1, min_size / w, min_size / h)` as the magnification and rounds each output dimension up. An image that meets both dimensions keeps its size.

**Prepare Enlarged Crops** crops and enlarges each occurrence in memory. Step 1 saves one prepared PNG per occurrence at `step1/run-N/*__model.png`. Landmark measurement uses the full prepared crop and reports coordinates relative to that image. The handoff maps those positions to original-photo pixels for fitting with one camera model per photo. Step 3 opens the same prepared image directly for projections.

The [size sweep](minimum-size-comparison.json) used the same n8n image resizer and prompt to measure six visually checked edge endpoints across three crops from two photos. Errors below are in original-photo pixels.

| Minimum side | RMS error | Worst error |
| ---: | ---: | ---: |
| 128 px | 11.49 px | 16.16 px |
| 192 px | 6.34 px | 13.34 px |
| 256 px | 3.87 px | 7.21 px |
| 384 px | 3.54 px | 4.12 px |
| 512 px | 2.45 px | 3.16 px |
| 640 px | 2.20 px | 3.61 px |

512 px was the smallest tested minimum with every endpoint within 4 px of both the inspected reference and the next larger result. The sample covers visible edges. The fit review still checks the physical identity and visibility of each proposed landmark.

A separate locator trial enlarged the 516 × 387 source photo to 683 × 512 for model input. Both sizes found four occurrences. The resized input covered more of the visible rear-left occurrence, and corresponding sides of the other three boxes moved by at most 5 original-photo pixels.

## Experiments

The landmark comparison uses two manually checked four-corner sets from the reference photo. Error is pooled RMS in original-photo pixels. The focused regions were inspection-picked for this comparison so it isolates localization; the workflow proposes its own regions.

| Model and measurement input | Pixel RMS | Mean time per request |
| --- | ---: | ---: |
| Qwen 3.6, whole crop | 42.52 | 5.59 s |
| Qwen 3.6, focused crop | 46.18 | 2.30 s |
| Qwen 3.6, focused crop with square padding | 35.55 | 2.48 s |
| Muse Glimmer, whole crop | 33.23 | 17.85 s |
| Muse Glimmer, focused crop | 27.72 | 16.73 s |
| Muse Glimmer, focused crop with square padding | 26.44 | 19.26 s |

On this earlier two-crop trial, square padding saved about 1.3 px with about 2.5 seconds of extra inference and another coordinate transform. The local gradient edge-snap test worsened focused Muse RMS from 27.72 to 28.62 px. The current workflow uses the shared enlarged Step 1 crop and retains the review gate.

The initial batch proposal linked 22 of 90 inventory observations. The same cached inventory gave 90 unambiguous exact-label assignments across 16 groups using deterministic grouping. This measures assignment coverage. Rare label variants represent separate inventory hypotheses. The language model chooses the initial solids and their face definitions from those grouped proposals.

PyCOLMAP 4.2.1 processed all four original photos with CPU SIFT and exhaustive pair matching. None of the six pairs had geometrically verified matches under the default thresholds, and incremental mapping registered zero cameras. This run supplied no usable camera initialization. The [comparison data](colmap-comparison.json) records the inputs and pair counts.

Research references: [OpenCV pose estimation](https://docs.opencv.org/4.13.0/d5/d1f/calib3d_solvePnP.html), [COLMAP feature tracks](https://colmap.github.io/format.html#points3d-txt), and [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs).
