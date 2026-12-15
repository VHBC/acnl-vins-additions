# vmenu art notes

All pieces are RGBA, drawn at 4x of their on-screen size. Transparent pixels carry the colour of the nearest
visible pixel (alpha bleed), so bilinear filtering gives no dark fringe; keep that if you re-encode. Regenerate or
recolour everything with `tools/make_vmenu.py` (colour constants at the top, icon list `ICONS` in the middle).
Sizes below are "1x" = bottom-screen pixels.

**icons/<name>.png** (20 files, 128x128). Button is 120 px across, centred, with a faint shadow in the 4 px margin.
Draw 17x17 at 1x. In the mockup the icon centre is x 52 and the row text starts at x 64 on the main page.
Choices: `ui_test` is a wrench, `speed` is a shoe with speed lines, `looks` is a hand mirror with a face,
`friendship` is two smiling faces, `cyrus` is a chair with a sparkle (a needle and thread was too thin to read at
17 px).

**card.png** (96x96, 9-slice, corners 32). Outer radius 30, brown edge 5.5 px, then a soft warm shading that fades
out within 22 px of the edge, so the middle 32x32 is flat cream (255,249,228) and stretches cleanly. No texture.

**shadow.png** (96x96, 9-slice, corners 32). The dark core is inset 12 px (3 px at 1x) and blurred. Draw it at the
box size grown by 3 px on every side, shifted (+2,+3): x 17, y 6, 290 x 222 at 1x. Colour (64,40,22), peak alpha 0.42.

**tag.png** (128x64, horizontal 3-slice, caps 32). Full-bleed pill: dark green outline, pale green rim, leaf-green
gradient with a gloss on the top half. Designed for 16 px height; the mockup draws it 18 px tall (caps 9 px wide at
1x), width = text width + 36, minimum 150, centred at (160,21). Text is cream (255,249,228).

**tab_on.png / tab_off.png** (96x64, horizontal 3-slice, caps 32). Same construction as the tag; off = pale
green-cream with a soft green edge. Drawn 58x18. Text: cream on the active tab, olive (96,124,66) on the others.

**row_sel.png** (96x64, 9-slice, corners 24). Pale yellow band, golden edge, thin light inner rim. Mockup: 252x18
at x 26, y row-9 (corners 6.75 px at 1x, i.e. scale the source by 18/64 before slicing).

**pointer.png** (64x64, draw 16x16). White glove pointing right with a green cuff; fingertip at about (61,27) of
64, so it sits slightly above centre. Mockup: left edge x 25, top y row-7.5, overlapping the band's left end.
I would use the hand together with the band. **pointer_arrow.png** is an alternative (glossy green arrow), shown
in mock_tabs.png.

**switch_on.png / switch_off.png** (128x64, draw 30x15, right-aligned at x 268). Track is inset 2 px; knob radius
26, centre (96,32) when on and (32,32) when off. A small "I" / "O" mark sits on the free side of the track.

**scroll_track.png** (32x96, vertical 3-slice, caps 16). Full-bleed pill. Mockup draws it 4 px wide (source at
half scale, caps 2 px at 1x) at x 284, y 36..214.
**scroll_knob.png** (48x48, draw 10x10). Green glossy ball, centre x 286; travel y 41..209 (centre).

**divider.png** (64x8, tiles horizontally, draw 2 px tall). 4 dots per tile, 16 px pitch (4 px at 1x), centred in
their cells so it repeats seamlessly. Mockup: x 40..272, 1 px below the midpoint between rows, skipped next to
the selected row. See the report for which variant reads better: mock_main.png has none,
mock_main_dividers.png and mock_tabs.png have them.

**Mockups** (640x480, composed from the pieces above by the script): mock_main.png, mock_main_dividers.png,
mock_switches.png, and an extra mock_tabs.png (tabs, greyed rows, arrow pointer, dividers; labels invented).
Text is Segoe UI Semibold 13 px at 1x in ink (88,54,28); greyed rows are ink mixed 55% toward cream.
