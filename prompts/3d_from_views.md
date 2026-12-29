Reconstruct one shared, editable parametric 3D design from the attached images using the 3d_from_views machine tools.

- Scene description: {{SCENE | text}}
- Mode (auto, repeated, multi_view): {{MODE | text}}
- Known measurements and units, or approved assumed scale: {{SCALE | text}}
- Required views and exports: {{OUTPUTS | text}}
- Constraints and desired fidelity: {{FIDELITY | text}}

Inspect original pixels with the image and crop tools. Exclude unrelated objects and describe occlusions. Use shared geometry, named components, explicit scale and stable, semantically named feature IDs. Record visibility, uncertainty and assumptions. Reuse the same job. After setting the scene, observations and geometry, run views3d_fit_geometry and check views3d_job_status. Review actual rendered comparisons and fixed validation results after each attempt. Revise and refit until a stop reason is returned. Export the best valid attempt with evidence and report any unresolved checks.

For chairs whose curved arms continue to the floor, consider `views3d_define_seating_frame` and measure each view on a focused crop. When an overlay disagrees with the photo, check the most visible backrest corners and the sides of the curved arms, resolve any swapped left and right labels, then refit. Closed solids alone do not establish that the shape matches the photo.
