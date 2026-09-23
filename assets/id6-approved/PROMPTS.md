# ID6 production artwork provenance

Tool: built-in `image_gen.imagegen`, not CLI/API fallback.
The images are concept/texture sources, not device screenshots. Native FTU widgets
and generated chrome are implemented in `mods/id6_approved.py`.

- `main-approved.png`: user's approved F20 LCI concept from this conversation.
- `settings-reference.png`: user's approved native-settings design direction.
- `main-production-atlas.png`: approved main art with body text removed for native composition.
- `secondary-atlas.png`: matching media/EQ/style/settings art.
- `connectivity-atlas.png`: matching Bluetooth/phone/back art.

The build samples texture regions only. Generated headings, status icons, page dots,
DESIGN PREVIEW watermark, and clocks in the source sheets are NOT installed as live UI.
The atlas paths and SHA256 hashes are recorded in each release's manifest.json.

## Secondary atlas — final prompt

Use case: precise-object-edit. Make the matching SECOND PAGE of this BMW ID6 UI concept, exact 2048x768 canvas and exact four column frame positions. This is ONE complete screen artwork used as production texture atlas. Keep screen background, shared thin silver horizon, tile sizes, typography, status icons and layout identical. Change the four header titles left to right to 'Media', 'EQ', 'Style', 'Settings'; first red selected header and others charcoal. Within content panels leave y212 to y320 blank dark charcoal with NO TEXT (runtime draws labels later). In each panel's lower area y330 to650 create same dark realistic dimensional metallic graphics as reference: Media = a square charcoal album sleeve with polished silver musical eighth notes on front, set at slight perspective and faint reflection; EQ = three restrained physical silver audio faders on a dark equalizer console in perspective; Style = three offset glass display panes with neutral smoky gradient reflections, no colorful wallpapers; Settings = two interlocking finely machined metal gears with dark faces and thin silver edge highlights. Respect each panel exact bounds: x79..541,564..1014,1038..1492,1516..1967. Artwork must not cross frames. No abstract large flat line icons. Small silver highlights, charcoal near-black shadows, no blue cast. No extra text, no labels in illustration area, no fake telemetry. Change page indicators to second page selected. Preserve other UI details.

## Connectivity atlas — final prompt

Use case: precise-object-edit. Make matching CONNECTIVITY SUBMENU screen artwork for this BMW ID6 UI concept. ONE complete 2048x768 screen used as production texture atlas; preserve exact four column positions, dimensions, background, shared horizon, silver frames and type style. Four headers left to right: 'Bluetooth', 'CarPlay', 'Android Auto', 'Back'. First selected red gradient, other headers charcoal. Each body panel upper region y212..320 must be blank dark charcoal (no text, later native text). Graphics confined to each lower body y335..645: column1 an upright metallic silver Bluetooth rune with convincing beveled edges, dark reflective body and gentle silver glow; column2 a nearly front-on elegant dark smartphone with thin silver frame and a tiny simple navigation arrow on its screen, no letters or fake interface or manufacturer logo; column3 a similar dark smartphone slightly angled, with understated silver wireless waves behind it, no logos or letters; column4 a single curved leftward return arrow rendered as a solid three-dimensional brushed-metal ribbon with dark faces and silver edges. Do not use flat wire icons; match dimensional reference globe and skyline. Maintain quiet black/charcoal/silver palette. Exact panels x79..541,564..1014,1038..1492,1516..1967. No phones larger than globe reference; no unnecessary huge objects, no extra artwork or texts.

## Main production atlas — final prompt

Use case: precise-object-edit. This is a production texture extraction step, NOT a redesign. Preserve the attached 2048x768 approved ID6 screen pixel composition as closely as possible. Remove ONLY the eight lines of body text inside the four panels: 'BMW', 'Vehicle information', 'Phone navigation', 'CarPlay / Android Auto', 'Phone connections', 'Bluetooth / Mirroring', 'Driving information', 'Data unavailable'. Reconstruct the charcoal smoky background smoothly underneath these erased texts. Text removal is confined to x80..1966, y213..325, inside the four content panels. Leave ALL header titles (My BMW, Navigation, ConnectedDrive, Dashboard), header icons, border geometry, selected red gradient, exact F20 LCI five-door car shape and position, skyline, wireframe globe, instrument illustration, horizontal horizon, background, status bar, page dots, chevron and DESIGN PREVIEW unchanged. Do not move, redraw, brighten or resize any illustration. The blank areas are for native runtime text so no replacement labels, no new text.
