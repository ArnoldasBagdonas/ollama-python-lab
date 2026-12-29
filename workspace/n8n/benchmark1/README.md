# Instructions for annotating the input photo

Annotate the visible copies of the supplied design. Return one JSON object with `scene` and `observations`, using the photo's filename stem for the companion JSON file.

## Sources of truth

- [input001.jpeg](input001.jpeg) supplies the observations and pixel grid. Use the dimensions decoded from the file. Refresh any image metadata that disagrees with the decoded photo.
- [solids.json](solids.json) defines the model frame, scale, shared dimensions and bounds, component IDs, and fitting landmarks.
- Use the supplied `scene` and `observations` schemas from the [views3d configure contract](../../../packages/views3d/src/views3d/contract.py), which derives them from the [model definitions](../../../packages/views3d/src/views3d/schema.py). Follow the fitter's [coordinate conventions](../../../docs/views3d.md#inputs-and-workflow).

## Optional visual references

If supplied, use the generated [four-view drawing](design-annotated.png) and [3D preview](design-preview.png) only when they help match a visible feature in the input photo to a landmark in `solids.json`. Use both PNGs regenerated from the FreeCAD model for the current iteration. If those views are unavailable, proceed with the photo and `solids.json`.

## Annotation rules

1. Describe one camera for the photo and one pose per visible instance. Use the supplied image ID and keep each instance ID consistent across its pose and observations. All instances share the design defined in `solids.json`.
2. Match visible corners and visible edge segments to the named fitting landmarks. Report observations in the original photo's pixel grid, mapping coordinates from any crop or resized view back to that grid. Omit occluded features and mark partially visible traces as `partial`.
3. For this photo, take the common seat-top plane as Z = 0 and keep the seats upright. Fix the camera's horizontal position and yaw to define the scene frame. Give each visible seat its own starting X, Y, and yaw with plausible bounds. Prefer known camera settings and record limits on the visible evidence in the scene assumptions.
