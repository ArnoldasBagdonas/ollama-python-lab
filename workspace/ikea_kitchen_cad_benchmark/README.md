# Kitchen plan to editable FreeCAD model

Rebuild a three-cabinet kitchen from a top view and a front elevation. The drawings are original practice inputs based on published IKEA METOD cabinet sizes. The finished model gives you a kitchen layout you can extend with your own room dimensions.

## Run the benchmark

Open the lab in VS Code. Run `make gpu` in the devcontainer terminal and select **sandbox** in Open WebUI. Copy the two drawings into a new run directory under `workspace/sandbox/`. Run `make screen` to watch the sandbox CAD desktop. On an NPU profile, run `make npu` to manage installed vision models. Give the agent the same drawings and instructions when comparing models.

- [Top view](reference/plan.png)
- [Front elevation](reference/elevation.png)

Use this prompt for the reconstruction.

> Turn the supplied top view and front elevation into an editable kitchen model. List the cabinet order and dimensions, the countertop and plinth heights, and which cabinets are below the sink and hob. Flag dimensions the drawings leave open. Use any matching assets supplied with this run. Save the editable model as `Kitchen.FCStd` and add a short `notes.md` recording your measurements, assumptions, and asset sources. Reopen the model to verify it. Use millimetres. Place the origin at the left end of the run where the floor meets the back wall. X runs to the right in the front elevation, Z runs up, and the cabinets extend into negative Y from the back wall. Name the parts or groups `CabinetLeft`, `CabinetCenter`, `CabinetRight`, `Worktop`, `Plinth`, `Sink`, and `Hob` so they can be checked. Add an empty `RoomDetails` group for the next stage.

Give the agent the two images and the prompt for a blind run. Save each run in a separate folder. Open the [reference solution](solution/ReferenceKitchen.FCStd) after the run to compare results or reuse it as a starter. [Solution preview](solution/preview.png)

## Supply reusable parts

The benchmark runs offline with the supplied drawings. If you have matching CAD files you can reuse, place them in the run’s `assets/` directory before starting. Use the product dimensions to verify imported geometry. [80 cm frame](https://www.ikea.com/lt/lt/p/metod-pastatomoji-spintele-balta-10205633/) · [40 cm frame](https://www.ikea.com/lt/lt/p/metod-pastatomoji-spintele-juodai-pilka-00591700/) · [60 cm frame](https://www.ikea.com/gb/en/p/metod-base-cabinet-white-50205626/)

Prefer STEP for solids. Record the source, article number, format, and any scale or axis adjustment in `notes.md`. Use simple editable envelopes when creating parts from the supplied drawings.

## Check the result

Run the geometry checker from the benchmark folder in the VS Code devcontainer terminal. Replace the path with the run’s FreeCAD file.

```sh
cd /workspace/ikea_kitchen_cad_benchmark
export KITCHEN_CAD_MODEL=/workspace/sandbox/run/Kitchen.FCStd
freecadcmd -c <<'PY'
exec(compile(open("check_model.py", encoding="utf-8").read(), "check_model.py", "exec"))
PY
```

The checker reports one result for each set of dimensions, fixture position, and room group. It allows 1 mm for linear dimensions. A pass at the end means all checks passed. Also open the file in FreeCAD and compare the cabinet fronts with the elevation. Review `notes.md` for which details the agent read, estimated, or imported. For a model comparison, record the number of checks passed, any manual corrections, and elapsed time.

## Add your room later

Open a copy of the reference solution or a passing reconstruction. Add walls, doors, windows, and service points under **RoomDetails**. Measure each from the same floor and wall origin. Use IKEA’s room-measurement guide to collect sill heights, door swing, pipe and outlet positions, and other features before adjusting the kitchen layout. The sample geometry is for layout practice. Check installation clearances and any cutouts against measurements and the purchased products. [IKEA Kitchen Planning Guide](https://www.ikea.com/be/en/files/pdf/43/5f/435f7c57/ikbe26_ikea_kitchen_planning_guide_r2_eng_s.pdf) · [METOD cabinet guide for Lithuania](https://www.ikea.com/lt/lt/files/pdf/a5/2b/a52bc004/metod_bg_fy26-05_ii.pdf)

To use your own IKEA plan, export it as a PDF and give the agent images of the plan and elevation pages. Check its output against the dimensions on those drawings. The included checker uses the dimensions of this fixture.
