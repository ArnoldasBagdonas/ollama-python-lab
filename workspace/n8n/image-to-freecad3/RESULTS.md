# Chair-anchor experiments

All three n8n workflows ran against `image-to-freecad/input001.jpeg` with one retry. Each has 23 blocks and uses the existing crop, measurement, overlay, review and routing stages. The experiment folders contain the workflow JSON, reviewed observations, proxy geometry, fit results and an image-space overlay. `Accepted` is the model review outcome. A fitted pose has to pass an additional projection and orientation check.

| Trial | Automatic review | Fitting result |
| --- | --- | --- |
| `image-to-freecad1` — broad backrest panel | Two chairs produced accepted marks. | Both had enough numerical rank for X, Y and yaw. The projections missed the marked evidence by 45 and 73 px RMS, and the best fits faced away from the table. The image overlay shows several incorrect marks. |
| `image-to-freecad2` — feet and lower frame | Two chairs each had one accepted foot and associated leg trace. | Both had rank 2 for 3 pose variables even with 4–6 px RMS. Rotation was ambiguous. |
| `image-to-freecad3` — backrest and optional seat edge | Three chairs had accepted backrest marks. No seat edge passed review. | All three automatic fits missed the landmarks or faced away from the table. There was no accepted seat edge for the holdout comparison. |

The automatic tests fit each chair's X, Y and yaw with fixed proxy dimensions and a fixed camera. The two camera hypotheses are recorded in `fit-results.json`. Their projections can be inspected with `fit-overlay.png`. Yellow is the reviewed evidence. Purple is a pose that failed the numerical or orientation checks.

## Upper-board control

The upper wooden backrest board has four individually identifiable corners on both far chairs. `control-observations.json` records those pixels from separate inspection of the original photo. The points were selected for this comparison and did not come from the n8n model review. The control fits a 472 × 129 mm rectangular board in a camera-relative frame using the same numerical fitter, with either 704 px or 820 px focal length. These dimensions and focal lengths are assumptions.

| Chair | Panel fit, RMS in pixels | Pose rank | Rotation change between camera assumptions | Change in camera-relative depth coordinate |
| --- | ---: | ---: | ---: | ---: |
| Far left | 1.08–1.13 | 6 of 6 | 4.6° | 407 mm |
| Far right | 0.35 | 6 of 6 | 1.2° | 484 mm |

The low error measures agreement with the four selected corners. It does not establish metric scene accuracy. In `control-overlay.png`, cyan is the fitted board and purple is the seat projected with an assumed backrest-to-seat transform. The purple outline misses visible portions of the actual seats, especially the rear-right seat.

Use the **upper backrest board** as the first target. Measure the four corners of that board and verify the projection before using the pose. Use feet as supplementary constraints when two or more identified floor contacts are visible. Keep the two foreground chairs out of the initial fit until their own anchor measurements pass. Estimate or verify the backrest-to-seat relationship using visible seat evidence before releasing seat placement.

## Reproduce the fits

With the project's `views3d` environment active, run these from the repository root.

```bash
for trial in 1 2 3; do
  PYTHONPATH=packages/views3d/src python workspace/n8n/image-to-freecad1/compare_fit.py "workspace/n8n/image-to-freecad${trial}"
done
PYTHONPATH=packages/views3d/src python workspace/n8n/image-to-freecad3/fit_panel_control.py
```
