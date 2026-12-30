# Shared geometry to locate

Find every visible occurrence of a **wooden armchair in the main seating group**. The target geometry is the whole chair. Identify it by its seat, backrest, armrests, and wooden frame or legs. Include each physical chair once, regardless of viewing angle or finish.

Identify the featured seating group in the center of the scene before drawing boxes. If a central table is present, include the wooden armchairs arranged around that table. Include foreground, side-on, and partly hidden chairs belonging to the group, even when they extend to the image edges. Exclude distant background furniture, stacked chairs, and chairs in a separate seating arrangement, even if they look similar. Also exclude armless chairs, benches, stools, tables, reflections, and isolated chair parts whose whole chair cannot be identified.

The target includes the full visible extent of the backrest, seat, armrests, frame, legs, and feet. A component belongs to an occurrence only when it is part of that physical chair.

## Physical faces and orientation

The front is the direction a seated person faces. Left and right are from that seated person's perspective. The backrest lies at the rear. Its upper board is a thin, broad panel spanning between the side supports, wider across the chair than it is tall. For the upper section of the board, locate its two top corners and the two shoulders where the narrow upper section widens sideways. Each lower anchor point is the inside corner of that small physical step at the side of the board, directly beneath a top corner. The two shoulders define the lower boundary of the upper section even when no horizontal seam crosses the face. The lowest outline of the full backrest belongs to the wider lower section. If a shoulder is hidden, mark its corner uncertain. A view looking into the open seating area toward the board shows its front, seat-facing surface. A view looking at the board from behind the chair shows its outer rear surface. Keep their corners distinct from the support posts, lower boards, and narrow edge faces.

The upper sitting surface is below the backrest board, extends forward from the rear supports, and is centered between the same side supports. Follow the seat board's own perimeter where it is visible. A table, curved armrest, or adjacent chair can obscure that perimeter. Treat such occlusion as missing evidence for the hidden corner.

Use the component label `backrest` for the broad upper board and `seat` for the sitting board across all views. The surrounding supports and arms are separate components.

## Initial geometry ranges

These are loose starting ranges for this design. Apply them only when the corresponding parts are selected. The axes are X across the width, positive Y toward the front, and positive Z up. Placement is stated from the first listed part to the second. Offset, gap, width, and depth ratios are relative to the longest span of the pose anchor.

```seed-priors
{
  "anchorSpanMm": { "backrest": [420, 520] },
  "aspectRatios": { "backrest": { "axes": ["x", "z"], "range": [3.0, 4.3] } },
  "relativePlacements": [
    {
      "from": "backrest",
      "to": "seat",
      "axis": "z",
      "direction": "negative",
      "gapRatio": [0.35, 1.05],
      "offsetRatios": { "x": [-0.04, 0.04], "y": [0.35, 0.85] },
      "toSpanRatios": { "x": [0.85, 1.15], "y": [0.85, 1.15] }
    }
  ]
}
```
