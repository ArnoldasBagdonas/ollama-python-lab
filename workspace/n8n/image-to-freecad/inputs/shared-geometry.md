# Shared geometry to locate

Find every visible occurrence of a **wooden armchair in the main seating group**. The target geometry is the whole chair. Identify it by its seat, backrest, armrests, and wooden frame or legs. Include each physical chair once, regardless of viewing angle or finish.

Identify the featured seating group in the center of the scene before drawing boxes. If a central table is present, include the wooden armchairs arranged around that table. Include foreground, side-on, and partly hidden chairs belonging to the group, even when they extend to the image edges. Exclude distant background furniture, stacked chairs, and chairs in a separate seating arrangement, even if they look similar. Also exclude armless chairs, benches, stools, tables, reflections, and isolated chair parts whose whole chair cannot be identified.

Draw one tight, axis-aligned bounding box around all visible parts of each armchair. Include its backrest, seat, arms, frame, legs, and feet wherever they are visible. For a chair partly hidden by a table or another chair, make one box around its visible extent and mark it `partial`. Use `visible` when the chair is fully in frame and substantially unobstructed. Keep visible extremities inside the box and omit any separate box for a chair component. A photo may have zero or more matches.

## JSON output

Return a JSON object with an `occurrences` array. Use `bbox_2d` in `[left, top, right, bottom]` order. Each coordinate is an integer from `0` to `999` in the **original photo**, with `0` at the left or top boundary and `999` at the right or bottom boundary. Return an empty array if no matches are visible.

```json
{
  "occurrences": [
    { "bbox_2d": [110, 150, 360, 285], "visibility": "visible" }
  ]
}
```
