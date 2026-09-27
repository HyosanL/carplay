# Video perspective edit — 2026-09-28

Built-in image_gen tool, imagegen skill, precise-object-edit.
Input: `connections-atlas.png`.
Output: `connections-atlas-video-left.png`.

Prompt: Preserve the first four columns of the five-column metallic UI atlas.
Change only the video filmstrip object's perspective to face left, matching the
Miracast/AirPlay frames. The right edge must be nearer and taller, with narrow
dark right-side thickness. The left edge must be farther and shorter. The top
edge rises toward the right. Keep the inner play triangle pointing right.
Preserve charcoal background, silver material, scale, reflection and horizon.
No text or new emblems.

Visual check: video frame now faces left; play triangle remains right-facing.
Generated output has transparency along the bottom margin. It requires normal
UI background compositing when integrated; not yet wired into the build.
Retain the original atlas for the other four icons to avoid generation drift.
This asset is not an updated flashable firmware image.

## Superseding revisions

`connections-atlas-video-subtle.png`: Built-in image_gen precise-object edit.
Prompt: Reduce ONLY the video frame yaw to approximately five degrees left,
matching the nearly frontal AirPlay frame. Top edge rises only about five pixels
over 270 pixels width. Keep right-facing play triangle and all other emblems.

`connections-atlas-clean.png`: Built-in image_gen background repair.
Prompt: Repair ONLY the bottom 18 percent of the atlas. Remove ragged transparent
cutouts and smudges, fill with a smooth opaque charcoal-to-near-black floor
gradient reaching a straight full-width bottom edge. Preserve floor reflections,
all five icons, material, placement, scale, and the subtle left-facing video
perspective. No transparency, holes, text, or new symbols.

The clean revision supersedes both previous video variants. The compositor uses
its fifth column; the original atlas supplies the unchanged first four columns.
