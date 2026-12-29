# Iterative armchair reconstruction benchmark

The fresh-photo matrix recorded 2 of 7 routes, 8 fit attempts and 6 automatic remeasurement rounds. 2 routes produced native CAD after photo-edge refinement. **1/2 evaluated routes passed the independent photo-quality gate.**

![Original JPEG supplied for this benchmark](report-assets/benchmark-source.jpeg)

Original input `th-11134207-7r991-luzmv9uq4e2669.jpeg` with SHA-256 `54585b4247689ae7443ca2fda0223705d7303c7d2e897dd2a6c0e30c7ee993bd`. Each measured route preserved these exact JPEG bytes and sent their decoded pixels to its vision provider. GPU and NPU providers handled the photo as PNG input. The hybrid route sent the visual findings to the GPU model as text.

## What failed and what was repaired

The box-only control on this JPEG failed before a CAD fit because the model returned observation coordinates outside the image. It also offered no curved profile for the distinctive arm-to-leg shape. A fresh single-fit seating pilot created a connected curved frame but had unreliable side labels and orientation. Its independent score was 0.0778 despite 98.8% correspondence coverage. A diagnostic refit of the same model observations reached 0.0363 after geometric pose calibration, left/right reconciliation and downweighting inconsistent points.

The iterative workflow gives the model a continuous-arm seating authoring tool with native FreeCAD profile extrusions and required component contacts. The model estimates geometry from the new photo and crop measurements. Each job calibrates poses from the detected image rectangles, checks side labels against projected directions and fits the geometry with fixed evaluation observations. After each fit it ranks views by residual, asks the vision provider to remeasure the worst view and runs another fit. The controller keeps its best valid attempt and records the stop reason. The primary study allows four landmark fits per route. A final iterative refinement uses image-derived foreground edges and the detected chair bounds to correct scene pose and model dimensions. That stage works directly on the original JPEG and performs a new native CAD build. It still uses the geometry and detections authored by each route.

The seating family specifies the class of construction. Historical fitted geometry, landmarks and renderings were kept out of the model inputs and optimization. The independent evaluator alone reads the previous photo annotations. They were transferred to this JPEG using image registration with an intensity RMSE of approximately 1.22/255.

## Model routes and selected results

| Route and model | Landmark fits / rechecks | Landmark time | Photo-edge iterations / time | Native CAD | Independent score / coverage |
| --- | ---: | ---: | ---: | --- | ---: |
| gpu `qwen3.6:35b` | 4 / 3 | 75.8 s | 38 / 3.2 s | valid_cad | 0.0224 / 98.8% |
| hybrid `qwen3.6:35b` | 4 / 3 | 305.9 s | 26 / 3.0 s | valid_cad | 0.0837 / 98.8% |

The independent gate requires four matched poses, valid assembly CAD, semantic completeness, at least 75% matched feature coverage, both point and curve evidence, and normalized reprojection error at most 0.028. Timing is descriptive for this single repeat across the routes.

![Per-route CAD and overlay results](report-assets/all-routes.jpg)

## Build artifacts and iteration history

The review example is the selected `qwen3.6:35b` draft with the lowest recorded independent score among the selected CAD outputs. It is included for visual review. The table above records its quality verdict.

[Editable FreeCAD](report-assets/selected-armchair.FCStd) · [STEP](report-assets/selected-armchair.step) · [STL compound](report-assets/selected-armchair.stl)

![Overlay changes across the recorded iterations](report-assets/iteration-overlays.jpg)

[Render and build source index](report-assets/source-index.md) · [Report asset checksums](report-assets/SHA256SUMS)

The earlier historical-template reconstruction, provenance rebuild and first benchmark are archived outside this study. Their files were excluded from the photo-only prompt inputs. Visual approval for the new outputs is a separate step before turning the workflow into an n8n example.
