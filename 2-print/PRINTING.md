# Printing plan, option A

What to print, in what order, on the owner's Creality Ender 3 V2 Neo with grey PLA+ and black TPU, so printing starts while the hardware arrives. Sizes are measured on the files in `STL/a/` and `STL/pollen/`; grams and hours are estimates.

## Printer and material

- **Build volume: 220 x 220 x 250 mm.** Creality's spec sheet gives 250 mm of height (some listings say 270); this plan uses 250. The tallest part is body_top at 120 mm, so height never matters. Every part fits the bed as one piece: none needs splitting.
- **Grey PLA+ for everything that is ready now.** Colour is cosmetic: Pollen's shells are white with black eye parts, and grey is fine for a first full build.
- **PETG for three load parts.** The CAD gives PETG for every new part. PLA creeps under steady load and softens at 55-60 C, and MG90S cases get warm inside a closed body. The crank arms, the Stewart plate and the yaw coupler hold servo horns or servo ears under steady load, so their final prints are PETG. A PLA+ print of each is fine for fit tests and first motion. Every other part is lightly loaded and stays PLA+.
- **Black TPU:** four feet for the foot's rubber-foot pockets (below). No other part needs it.
- **Re-export before slicing.** `STL/` is gitignored and may be older than the source. Run `cadgen +0.8.0 run src/exports.py a` so the files match the current source.
- **Pollen's files are not turned for printing.** `exports.py` only converts them to mm and drops them onto z = 0, in their assembly orientation. Turn them as the table says; the slicer's "lay on face" tool does it. Pollen's meshes are simplified, so their facets show.
- **No Reachy Mini print settings from Pollen.** The repository's `reference/` has none, and a web search found none. Pollen's forum, about the older Reachy, says they prototype in PLA.

### Slicer baseline

| | PLA+ (normal) | PLA+ (load parts, test print) | TPU 95A |
| --- | --- | --- | --- |
| Nozzle / layer | 0.4 / 0.2 mm | 0.4 / 0.2 mm | 0.4 / 0.2 mm |
| Walls | 4 (README) | 6 | 3 |
| Top / bottom | 5 / 5 | 6 / 6 | 4 / 4 |
| Infill | 30% gyroid | 50% gyroid (the crank arms come out solid) | 100% |
| Nozzle / bed | 210-220 C / 60 C | 210-220 C / 60 C | 225-235 C / 45-50 C |
| Speed | 50-60 mm/s, first layer 20 | same | 15-20 mm/s (the Neo's extruder is Bowden) |
| Fan | 100% from layer 3 | same | 30-50% |
| Retraction | Creality default (\~5 mm) | same | 0-1 mm, slow |

- Supports: tree supports, "touching build plate" first. Only where the table says so.
- Brim: 5 mm on body_top (120 mm tall on a thin rim) and on anything that stands on a small footprint (antenna holders, antenna bodies). Nothing else needs one.
- Leave the screw holes as drawn: no hole compensation, and no negative XY offset. The screws cut their own threads in the printed pilots (README, "Screws, joint by joint").
- Elephant's foot compensation of about 0.15 mm keeps horn pockets and bores that sit on the bed true to size.
- Calibrate e-steps and flow on the PLA+ spool first. The fit clearances are 0.2-0.3 mm.

## Every part

`Qty` is the number to print: an `_x6` file holds one part, so print six. Box = X x Y x Z as printed. g = estimated filament for all copies, at the baseline (solid volume from the mesh, 4 walls, 30% infill, PLA 1.24 g/cm3) plus supports. h = rough time for all copies, at about 10 g an hour.

### Option A's parts, `STL/a/`

| File | Qty | Box as printed (mm) | Fits | Material now | Orientation, supports | g | h | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `plate_spacer_x3` | 3 | 17.5 x 9.0 x 11.8 | Y | PLA+ | as file (tab down), none | 3 | 0.5 | **Printed** (plate 0) |
| `base_cap_a` | 1 | 70.3 x 70.4 x 2.0 | Y | PLA+ | as file, none | 5 | 0.5 | **Printed** (plate 0) |
| `antenna_interface_x2` | 2 | 17.4 x 17.4 x 7.9 | Y | PLA+ | as file, none | 3 | 0.4 | **Printed** (plate 0); a stock MG90S horn fits its recess |
| `antenna_holder_left` | 1 | 42.8 x 42.2 x 12.6 | Y | PLA+ | see note 1; tree supports, brim | 5 | 0.6 | **Printed** (plate 5); a real MG90S fits the pocket |
| `antenna_holder_right` | 1 | 42.8 x 42.2 x 12.6 | Y | PLA+ | as left | 5 | 0.6 | **Printed** (plate 5); as left |
| `bearing_adapter` | 1 | 109.6 x 109.7 x 20.0 | Y | PLA+ | as file (shoulder down); the collar's 45 deg chamfer needs none | 29 | 3 | **Printed** (plate 5); press the 6012ZZ in when it comes |
| `electronics_bay` | 1 | 73.2 x 86.3 x 22.0 | Y | PLA+ | as file (floor down); small inner ledges bridge, check the preview | 20 | 2 | **Printed** (plate 5). The floor corner by the -Y servo-cable notch is joined by only 0.3-0.7 mm, right under the deck screw at (17, -24): tighten that screw gently (found in review) |
| `yaw_coupler_a` | 1 | 39.0 x 39.0 x 8.0 | Y | PLA+ test | **flipped** from the file: the wide horn face down, none (note 2) | 7 | 0.7 | **PLA test printed** (plate 0), a stock horn fits; PETG final (plate 11) |
| `stewart_plate` | 1 | 136.9 x 136.9 x 57.6 | Y | PLA+ test, 6 walls | as file (deck down), none | 80 | 8 | **PLA test printed** (plate 6): the MG90S cradles fit; PETG final (plate 11) |
| `crank_arm_x6` | 6 | 53.5 x 16.0 x 8.0 | Y | PETG (PLA+ test ok) | as file (stud face down), none | 22 | 2.5 | **Wait**: the M3 hollow balls (the counterbore assumes a collared stud); the horn fit is confirmed. PETG final |
| `foot` | 1 | 124.9 x 124.9 x 34.7 | Y | PLA+ | as file (floor down); feet pockets, tunnel, panel recesses and the yaw servo's wire slot bridge, none | 94 | 8 | **Ready**: panel cut to the measured USB-C board, KCD11 and DC jack; the sleeve's bore straight (r 24.5) floor to top, no shelf in mid-air; the wire slot at the servo's shaft end, where its lead leaves |
| `camera_holder` | 1 | 46.5 x 81.0 x 26.6 | Y | PLA+ | as file (plate down), none | 14 | 1.5 | **Camera done**: set to the measured OV4689 (centred USB-C, 4.4 base). Its sound card zip slots still assume a 45 x 18 card |
| `hub_shelf` | 1 | 44.9 x 77.0 x 12.0 | Y | PLA+ | as file (slab down), none | 12 | 1.2 | **Wait**: the hub, sound card and amp measured (envelopes now); screws to the camera holder's foot |
| `speaker_tray` | 1 | 51.6 x 51.6 x 11.0 | Y | PLA+ | as file (floor down), none | 10 | 1 | **Ready**: a ring for the measured 2 inch 5 W speaker's 45 x 8 magnet, zip-tie grooves either side |

### Pollen's parts, `STL/pollen/`

Option A prints every file here but `pp01102_arducam_carter` (option B only: A's camera sits on `camera_holder`). Pollen's `body_foot`, `body_turning`, `stewart_main_plate`, `stewart_tricap` and antenna holders are replaced by A's parts, and are not in the folder. Every one is unchanged geometry except two fixed copies for plate 3 and one for plate C1: `STL/head_back/head_back_4_rebuilt_ribs.stl` (the antenna fittings and the four rim-lip corners rebuilt without the decimation's teeth) and `STL/glasses/glasses_dolder_no_centre_hole.stl` (Pollen's camera hole plugged; the OV4689 is in the big eye), and `STL/a/body_down_no_clips.stl` (Pollen's four cable clips cut off down to the floor, their wire slots filled, and the wire's grooves in the wall and the inner ring rebuilt flush: no wire comes up there in option A). Printed: body_down, the lens caps and antenna bodies (plate 1), body_top (plate 2), head_front, head_mic and neck_reference (plate 4).

| File | Qty | Box in the file (mm) | Turn to | Box as printed (mm) | Fits | Supports | g | h | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `body_down_3dprint` | 1 | 155.0 x 155.0 x 52.3 | as file | 155.0 x 155.0 x 52.3 | Y | normal supports, everywhere: some overhangs sit over the part, not the bed (Cura preview) | 125 | 11 | **Printed** (plate 1) |
| `body_top_3dprint` | 1 | 155.0 x 155.0 x 119.8 | as file (rim down) | 155.0 x 155.0 x 119.8 | Y | touching build plate (the flange inside the rim), 5 mm brim | 155 | 14 | **Printed** (plate 2) |
| `head_back_3dprint` | 1 | 150.0 x 69.6 x 88.0 | the file's -Y face down: dome up, standing on its two side ends | 150.0 x 88.0 x 69.6 | Y | tree, touching buildplate only, brim 8: \~80 cm2 of overhang, all inside the shell; outside only the 1.5 mm rim step at the two ends (a joint face head_front covers) | 90 | 9 | **Ready now**: print the rebuilt copy (plate 3) |
| `head_front_3dprint` | 1 | 150.0 x 26.0 x 93.5 | as file, standing on its rim (216 mm2 on the bed, half the overhang of lying on the face, and no support scars on the face) | 150.0 x 26.0 x 93.5 | Y | tree, touching build plate, 5 mm brim | 57 | 6 | **Printed** (plate 4) |
| `glasses_dolder_3dprint` | 1 | 113.0 x 13.0 x 51.1 | the file's -Y face down | 113.0 x 51.1 x 13.0 | Y | tree | 16 | 1.5 | **Ready now**: print the copy without the centre hole (plate 3) |
| `head_mic_3dprint` | 1 | 117.9 x 40.2 x 8.9 | on its edge, the file's -Y face down (132 mm2 on the bed; lying flat leaves 44 cm2 of overhang under it) | 117.9 x 8.9 x 40.2 | Y | tree, little, 5 mm brim | 15 | 1.5 | **Printed** (plate 4) |
| `neck_reference_3dprint` | 1 | 103.4 x 52.3 x 28.4 | as file | 103.4 x 52.3 x 28.4 | Y | tree | 24 | 2.5 | **Printed** (plate 4) |
| `lens_cap_d40_3dprint` | 1 | 40.6 x 6.1 x 40.0 | the file's -Y face down | 40.6 x 40.0 x 6.1 | Y | tree, little | 4 | 0.4 | **Printed** (plate 1) |
| `lens_cap_d30_3dprint` | 1 | 30.6 x 6.1 x 30.1 | the file's -Y face down | 30.6 x 30.1 x 6.1 | Y | tree, little | 2 | 0.3 | **Printed** (plate 1) |
| `antenna_body_3dprint_x2` | 2 | 22.0 x 13.1 x 22.0 | pocket face down (the file's -Y face): the bore prints vertical and round, the pocket roof bridges 2-3 mm up | 22.0 x 22.0 x 13.1 | Y | none in the pocket (Support Blocker), little under the side tube, brim | 7 | 1 | **Printed** (plate 1) |

### TPU

| Part | Qty | Size | Status |
| --- | --- | --- | --- |
| Foot pads | 4 | 12.0 mm across, 3 mm tall: a cylinder made in the slicer, no CAD | Plate 13, any time. They sit in the foot's four 12.4 x 1 mm pockets (made for 12 mm rubber feet, which option A's BOM doesn't list) with 2 mm proud; a drop of CA holds them. About 2 g. |

Notes:

1. **Antenna holders.** As exported, the cradle plate sits on top, 7.7 mm up. Only the round pads and struts touch the bed, about 0.1 cm2. Better: flip the holder so the cradle's flat back is down, and sink it 0.9 mm into the bed (Orca or PrusaSlicer: drop below bed or cut; Cura: turn off "drop down to build plate", Z = -0.9). The 0.9 mm lost is the end of a strut poking through the back face. The plate then has 5 cm2 on the bed. Tree supports go under the pads and struts either way.
2. **Yaw coupler.** As exported (deck face down), the 19.5 mm body stands on its 15 mm neck, leaving a 4.5 mm flat ledge 4 mm up, about 5 cm2, with nothing under it. Flipped, the wide face with the horn pocket goes on the bed. Nothing overhangs but the pocket's ceiling, a short bridge. Keep the elephant's foot compensation on, or the pocket's mouth comes out tight.

## Batches

Fill each plate in this order, ready parts first. Hours are estimates.

Plates 0-13 are single STLs in `STL/plates/` (gitignored, like every export): each part turned as the tables say, at least 5 mm apart, inside 5-215 mm of the 220 x 220 bed. The antenna holders on plate 5 are flipped and already trimmed 0.9 mm, so they sit flat with no sinking in the slicer. Each file opens as one object of several pieces; add supports and brims in the slicer as the tables say ("Split to objects" or "Split model" to move a piece). Re-make a plate if a part on it changes. Plates 6-13 hold what is left, one material each, every part in its table's orientation (scored against the other five axis turns). A **blocked** plate waits on the measurement named: do not print it before. PETG's h and g are at 1.27 g/cm3 and \~20% slower.

| # | Plate (220 x 220) | h | g | When |
| --- | --- | --- | --- | --- |
| 0 | **Test plate:** `plate_spacer` x3, `antenna_interface` x2, `base_cap_a`, `yaw_coupler_a` (flipped) | 2 | 18 | **Printed** |
| 1 | `body_down`, with both lens caps and both `antenna_body` in the corners | 12.5 | 138 | **Printed** |
| 2 | `body_top`, alone, brim | 14 | 155 | **Printed** |
| 3 | `head_back` and `glasses_dolder` (150 x 88 beside 113 x 51): print `plate3_head_back_glasses_REBUILT4.stl`, the fixed copies with head_back dome up so its supports are inside | 10.5 | 106 | **Next** |
| 4 | `head_front` in the bed's middle, `neck_reference` in front, `head_mic` behind | 10 | 96 | **Printed** |
| 5 | `bearing_adapter`, `electronics_bay`, both antenna holders, packed in 152 x 154 mm | 6 | 59 | **Printed** |
| 6 | `stewart_plate`, PLA+ test, 6 walls (deck down; the window tops bridge, none) | 8 | 80 | **Printed**: the servos fit the cradles |
| 7 | `camera_holder` (plate down) and `hub_shelf` (slab down), PLA+ | 2.7 | 26 | **Blocked**: the hub, sound card and amp measured (the OV4689 is done) |
| 8 | `speaker_tray`, PLA+ | 1 | 10 | **Ready** |
| 9 | `foot`, PLA+ (floor down; pockets, tunnel and wire-slot bridge; the sleeve's bore is straight, nothing overhangs: none) | 8 | 94 | **Ready now**: the sleeve's bore filled straight (the old ledge started in mid-air at 25.6 mm); the ports measured; the KCD11 on its own 2.8 mm flat; the yaw MG90S's lead leaves by its shaft and passes under that end's bridged post (5.5 x 9 slot) |
| 10 | `crank_arm` x6, PLA+ test, 6 walls (stud face down, 10 mm apart) | 2.5 | 22 | **Blocked**: the M3 balls measured and the CAD corrected (the horn fits) |
| 11 | **PETG:** `stewart_plate` (deck down) and `yaw_coupler_a` (flipped) | 10.5 | 89 | **Waits** only on the PETG: plate 6's test fits the servos and plate 0's coupler the horn |
| 12 | **PETG:** `crank_arm` x6 | 3 | 23 | **Blocked**: PETG; plate 10's arms fit the balls and horns |
| 13 | **TPU:** four foot pads, 12 x 3 mm cylinders | 0.3 | 2 | **Ready now** (the pockets are 12.4 x 1 mm whatever the panel becomes) |

- **PETG (11, 12):** the load-part column's walls and infill (6 walls, 6 / 6, 50% gyroid). 235-245 C nozzle, 70-80 C bed, fan 30-50%, 40-50 mm/s (first layer 20). Glue stick on the PEI as a release: PETG can pull flakes out of bare PEI. Z offset \~0.05 mm higher than for PLA. Bowden retraction 5-6 mm at 30-40 mm/s with wipe on; if it strings, drop 5 C before adding more. No brim; keep the elephant's foot compensation for the coupler's horn pocket.
- **TPU (13):** the TPU column; no brim. About 20 minutes; seat the pads once the foot is printed.

**Batch 0 checks** (the day-1 tolerance test, 2 h):

- **Spacer:** an M2.5 x 10 goes down its 2.9 mm bore and seats in the 5 mm counterbore. The tab's 2.2 mm pilot takes an M2.5 self-tapping. Keep one spacer: once body_down is printed, its 5.8 mm recess must drop over a boss's 5.2 mm nipple, snug and without force.
- **Base cap:** flat, no warped corners. Its three 2.8 mm holes clear an M2.5.
- **Antenna interface and yaw coupler:** the horn recesses (0.25 mm clearance). Try a stock MG90S horn in them as soon as a servo arrives. A tight fit means less flow or more elephant's foot compensation; a loose one means the reverse. Fix it before batch 6. **Done: the horn fits.**
- If the holes come out undersize, check flow and e-steps first. Do not scale the parts.

## Mint Ranger colour reprint

Every part is printed once in grey PLA+. The Mint Ranger colourway (the "Sherbet and Rangers" page) reprints only the parts seen from outside; the rest stay grey inside. Plates 0-13 mix colours (plate 1: body_down with the lens caps and antenna bodies; plate 3: head_back with the glasses; plate 4: head_front with neck_reference and head_mic), so the reprint has its own plates, one filament each, in `STL/plates_mint_ranger/`.

| Part | Qty | Colour |
| --- | --- | --- |
| `body_down`, `body_top` | 1 + 1 | eSUN PLA+ Mint Green |
| `head_back` (rebuilt copy), `head_front` | 1 + 1 | eSUN PLA+ Milky White |
| `foot`, `glasses_dolder` (copy without the centre hole) | 1 + 1 | eSUN PLA+ Pine Green |
| `head_mic`, `antenna_body`, `antenna_interface` | 1 + 2 + 2 | eSUN PLA+ Orange |
| `lens_cap_d40`, `lens_cap_d30` | 1 + 1 | black PETG, the only black on hand: on plate C6 with the PETG load parts |
| `eye_spacer_d40`, `eye_spacer_d30` (rings behind the 1 mm watch glass) | 1 + 1 | black PETG, plate C7 |
| `antenna_whip_print` (the whips; bicycle spokes later if wanted) | 2 | eSUN PLA+ Orange, plate C8 |
| Stay grey, hidden: `camera_holder` (only glimpsed through the big eye: orange if wanted), `antenna_holder` x2, `base_cap_a`, `bearing_adapter`, `electronics_bay`, `plate_spacer` x3, `speaker_tray`, `hub_shelf`, `neck_reference`, `stewart_plate`, `yaw_coupler_a`, `crank_arm` x6 | | grey PLA+ (PETG later where the tables say) |

| # | Plate | g | h | Notes |
| --- | --- | --- | --- | --- |
| C1 | Mint: `body_down_no_clips` (Pollen's four cable clips and their wire slots removed) | 125 | 11 | as plate 1, normal supports |
| C2 | Mint: `body_top` | 155 | 14 | as plate 2, brim 5 |
| C3a | Milky: `head_back` dome up, alone | 90 | 9 | tree supports touching buildplate (all inside the shell); brim 8 |
| C3b | Milky: `head_front` upright, as plate 4, alone | 60 | 6-10 | tree supports touching buildplate; brim 5; the owner sets the layer height (Adaptive Layers or 0.12 mm) for the top curve; Z seam at the back |
| C4a | Pine: `foot` alone | \~85 | \~7 | no supports |
| C4b | Pine: `glasses_dolder` alone | \~25 | \~2.5 | tree supports |
| C5a | Orange: `head_mic` (the head's top) on its edge, alone in the bed's middle | 15 | 1.5 | see below: brim, glue, support blocks |
| C5b | Orange: `antenna_body` x2, `antenna_interface` x2 | 10 | 1.5 | antenna bodies as plate 1 (Support Blocker in the pocket) |
| C6 | Black PETG: `stewart_plate` (deck down), `yaw_coupler_a` (flipped), both lens caps in the free corners | 95 | 11 | plate 11 plus the caps: print this instead of plate 11. PETG settings as plate 11; the caps' tree supports at 0.2 mm Z distance, or PETG welds them on |
| C7 | Black PETG: `eye_spacer_d40` (39.9/38.2), `eye_spacer_d30` (29.9/29.0), both 6.0 tall, flat | 2 | 0.3 | 0.2 mm layers, no supports, Print Thin Walls on (the small ring's wall is 0.45 mm); each ring's bore is the front lip's opening (38 / 29) so it hides behind the lip; measured on the robot: the first 3.5 mm ring left 3.5 mm without glass, so the seat is about 7.0 and the ring 6.0 behind 1 mm glass |
| C8 | Orange: `antenna_whip_print` x2, flat | 6 | 0.7 | 0.2 mm layers, no supports, brim 5, 4 walls (the rod is solid); 165 mm like Pollen's; the 5.9 plug goes 8 mm into antenna_body's 6.1 side hole with a drop of glue, the collar against the body |

Colour parts cannot be sanded and sprayed like the grey ones, so the visible faces matter:

- **head_front upright, thinner layers.** Upright (plate 4) prints the face's top curve as a staircase. On one end would halve that staircase, but only 0.8 cm2 of shell touches the bed under a 150 mm tower (upright: 2.2 cm2, 94 mm), so it would likely lift as the grey head_mic did. It stays upright; Adaptive Layers or 0.12 mm layers make the steps finer.
- **head_mic on its edge, held down.** On its edge nearly all its outer face prints as wall (lying flat puts 26 cm2 of staircase across it), but the grey one lifted and warped at the bottom: a 118 x 9 mm footprint. Brim 10 mm, glue stick on the bed, bed 65 C, fan off for the first 5 layers, first layer 15 mm/s; in Cura add a support block (Mesh Tools or a cube set to "Support mesh") either side halfway up so it cannot sway.

## Before printing an awaited part

| Arrives | Measure (calipers) | Compare with | Then print |
| --- | --- | --- | --- |
| **MG90S** (any one) | Case 22.8 x 12.2 x 22.5; ears 32.5 end to end, 2.5 thick, 4.5 below the case top; hole spacing 27.8; horn face 7.8 above the case; single-arm horn: hub 7.8 across, arm 16 long, tip 4.6, screw holes at 9.5 and 13.5 from the centre | `src/lib/servos.py` (MG90S), `src/head_drive.py` (HORN_*) | **Done**: a real MG90S fits plate 6's cradles and the antenna holders, and its horn the printed recesses |
| **M3 hollow balls** | Ball diameter; height from the seating face to the ball centre (4.0 in the CAD); collar diameter (the arm's counterbore is 6.8 x 1.5 deep); whether it has a collar at all. A plain hollow ball on an M3 x 20 screw has none, so the counterbore may be unneeded or the ball may sit higher than 7.0 mm off the horn | `src/lib/layout.py` (BALL_STUD_HEIGHT, STUD_SINK), `head_drive.py` (STUD_COLLAR_D, nut trap 5.8 AF x 2.6) | `crank_arm` x6, after the CAD is corrected |
| **2 inch speaker** | Measured (the 5 W round one): rim 50, foam edge 47, 24 deep, magnet 45 x 8, rim 4, tabs 10 down and inside the rim, no rim holes | `layout.py` SPEAKER_RIM_D, SPEAKER_DEPTH, SPEAKER_MAGNET | `speaker_tray` (done) |
| **USB-C breakout** (Robu R122667) | **Done**: board 20 x 13 x 1.6, socket 9 x 3 flush with the front edge, M2 holes 16 apart on that edge | `base_a.py` USB_C, USB_BOARD, USB_HOLES (the holes' 2.5 mm in from the edge is a guess) | `foot` |
| **KCD11 rocker** | **Done**: body 12 x 8, bezel 14 x 11, clips grip 3 mm, 15 deep | `base_a.py` SWITCH, SWITCH_T (its own flat, 2.8 mm) | `foot` |
| **5.5 x 2.1 DC jack** | **Done**: thread 12, 9 long; flange 13; nut 16 across corners, 2 thick; 18 deep | `base_a.py` DC_JACK (hole 12.3) | `foot` |
| **OV4689 camera** | Measured: board 25 x 25 x 1.6, holes 2.0 at 21 (drill to 2.2), base 4.4, seat 13 x 3, ears 20 x 4, ring 14 x 6, lens front 16 off the board, USB-C centred on the bottom edge, 1.67 from the base's back | `src/camera.py` | `camera_holder` (done) |
| **USB hub, sound card, PAM8403** | Hub 41 x 33 x 16 with sockets; sound card 45 x 18 x 12; amp 18.5 x 21 | `camera.py` (envelopes) | `hub_shelf`, `camera_holder` |
| **6012ZZ** | OD 95, width 18, bore 60; push it into the printed `bearing_adapter` | `layout.py` BEARING_* | already printed: reprint only if the press is loose or cracks the adapter |

## Filament

| | g (estimated) |
| --- | --- |
| Ready now (Pollen's shells, base cap, spacers, interfaces, holders, adapter, bay, test coupler), supports included | \~570 |
| Waiting parts, in PLA+ (foot, camera holder, hub shelf, speaker tray, PLA tests of the plate and crank arms) | \~220 |
| Brims, purge, one failed print's worth (\~10%) | \~80 |
| **PLA+ total** | **\~870** |
| PETG finals (plate, six crank arms, coupler) | \~105 |
| TPU pads | \~2 |

**One 1 kg grey spool is enough for every ready-now batch (\~630 g with waste), but it is tight for the whole build.** About 870 g leaves room for one failed shell or a tray reprint, not both. Order a second grey spool, or PETG (a 1 kg spool covers its \~112 g many times), before batch 6. Nothing printed here is option B's.
