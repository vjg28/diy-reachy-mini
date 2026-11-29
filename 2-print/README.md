# Print

<h3 align="center">11 plates · about 0.85 kg of filament · about 80 hours</h3>
<p align="center"><sub>Any printer with a 220 x 220 mm bed. Mine was a Creality Ender 3 V2 Neo, sliced in Cura.</sub></p>

Every plate is one ready-to-slice bed, with the parts already turned and spaced. The parts you see on the robot (the body and head shells) each get a plate of their own, so you can give them your best settings. The rest is grouped by colour. Click a picture to download its STL.

> [!TIP]
> **One colour or many?** One colour of PLA+ for everything, with optional sanding, primer and paint, is the most affordable. If you'd rather print in colours, the plates are already grouped by colour, so each plate is one filament. To see colour ideas, with the filaments and paints for each, open the [colour library](COLOURWAYS.md). [Where every part goes, in 3D](../site/build/parts3d.html).

## Settings

The same settings for every plate (Cura names):

| | PLA+ |
| --- | --- |
| Layer height | 0.2 mm |
| Wall line count | 6 |
| Top / bottom layers | 5 / 5 |
| Infill | 30 % gyroid |
| Nozzle / bed | 210-220 °C / 55-60 °C |
| Supports | tree, touching build plate, overhang angle 55° |
| Brim | none |
| Print thin walls | off |
| Initial layer horizontal expansion | −0.15 mm (elephant's foot) |
| Hole / XY compensation | off: screws cut their own threads |
| Z seam | back |

<p><a href="../media/photos/2-printing/01_ender-grey-plate.jpg"><img src="../media/photos/2-printing/thumbs/01_ender-grey-plate.jpg" alt="A plate of grey PLA+ parts finished on the Ender" width="150"></a> <a href="../media/video/printing-grey-plate.mp4"><img src="../media/video/posters/printing-grey-plate.jpg" alt="Video: the Ender printing a plate of grey PLA+ parts" width="150"></a> <a href="../media/photos/2-printing/02_head-back-grey.jpg"><img src="../media/photos/2-printing/thumbs/02_head-back-grey.jpg" alt="The grey head_back shell, printed" width="150"></a></p>

## 1. Print the test plate first

<a href="plates/00_test_plate.stl"><img src="../media/print/plates/00_test_plate.jpg" alt="Plate 00, the test plate" width="200"></a>

[`00_test_plate.stl`](plates/00_test_plate.stl): about 1 hour, 10 g. Two antenna interfaces and the yaw coupler: a stock MG90S horn must press into each. Too tight or too loose? Fix your printer's flow and elephant's-foot setting before printing anything else.

## 2. The plates

| | Plate | What's on it | Colour | Hours | Grams | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| <a href="plates/01_body_down.stl"><img src="../media/print/plates/01_body_down.jpg" alt="body_down" width="120"></a> | **[01](plates/01_body_down.stl)** | body_down | body colour | 11 | 125 | |
| <a href="plates/02_body_top.stl"><img src="../media/print/plates/02_body_top.jpg" alt="body_top" width="120"></a> | **[02](plates/02_body_top.stl)** | body_top | body colour | 14 | 155 | |
| <a href="plates/03_head_back.stl"><img src="../media/print/plates/03_head_back.jpg" alt="head_back" width="120"></a> | **[03](plates/03_head_back.stl)** | head_back | head colour | 9 | 90 | dome up, so the supports sit inside |
| <a href="plates/04_head_front.stl"><img src="../media/print/plates/04_head_front.jpg" alt="head_front (the face)" width="120"></a> | **[04](plates/04_head_front.stl)** | head_front (the face) | head colour | 6 | 57 | stands on its rim |
| <a href="plates/05_head_base.stl"><img src="../media/print/plates/05_head_base.jpg" alt="head base (neck)" width="120"></a> | **[05](plates/05_head_base.stl)** | head base (neck) | head colour | 2.5 | 24 | |
| <a href="plates/06_head_top_antennas.stl"><img src="../media/print/plates/06_head_top_antennas.jpg" alt="head top, antenna bases x2, antenna interfaces x2, antennas x2" width="120"></a> | **[06](plates/06_head_top_antennas.stl)** | head top, antenna bases x2, antenna interfaces x2, antennas x2 | accent colour | 3.6 | 31 | head top stands on its edge; a support blocker in each antenna base's pocket |
| <a href="plates/07_foot_glasses.stl"><img src="../media/print/plates/07_foot_glasses.jpg" alt="foot, glasses frame" width="120"></a> | **[07](plates/07_foot_glasses.stl)** | foot, glasses frame | foot colour | 9.5 | 110 | foot floor down |
| <a href="plates/08_deck_eyes.stl"><img src="../media/print/plates/08_deck_eyes.jpg" alt="Stewart plate (servo deck), yaw coupler, lens caps x2, eye spacers x2" width="120"></a> | **[08](plates/08_deck_eyes.stl)** | Stewart plate (servo deck), yaw coupler, lens caps x2, eye spacers x2 | black, or any colour sprayed black | 11.7 | 120 | PETG optional (235-245 °C, bed 70-80 °C) |
| <a href="plates/09_inside_a.stl"><img src="../media/print/plates/09_inside_a.jpg" alt="bearing adapter, electronics bay, antenna holders x2" width="120"></a> | **[09](plates/09_inside_a.stl)** | bearing adapter, electronics bay, antenna holders x2 | any (hidden) | 6.2 | 59 | |
| <a href="plates/10_inside_b.stl"><img src="../media/print/plates/10_inside_b.jpg" alt="speaker tray, camera holder, head tray, base cap, plate spacers x3" width="120"></a> | **[10](plates/10_inside_b.stl)** | speaker tray, camera holder, head tray, base cap, plate spacers x3 | any (hidden) | 4.7 | 44 | no supports needed |
| <a href="plates/11_crank_arms.stl"><img src="../media/print/plates/11_crank_arms.jpg" alt="crank arms x6" width="120"></a> | **[11](plates/11_crank_arms.stl)** | crank arms x6 | any (hidden) | 2.5 | 22 | **Not final yet:** measure your rod balls first |

PETG is optional. Plates 08 and 11 print fine in PLA+; PETG just holds up a bit better next to warm servos.

### Optional

| | Plate | What's on it | Colour | Hours | Grams | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| <a href="plates/12_foot_pads.stl"><img src="../media/print/plates/12_foot_pads.jpg" alt="foot pads x4" width="120"></a> | **[12](plates/12_foot_pads.stl)** | foot pads x4 | TPU | 0.3 | 2 | |

## 3. Every part, and where it goes

The orange part in each small picture shows where it sits on the robot. Click it to open the [3D view](../site/build/parts3d.html), where you can click any part on the robot to see what it is and download it. `_x6` in a file name means print six. All files are in millimetres. To rebuild the plates after changing a part: `tools/print_art/make_plates.py`.

| # | On the robot | | Part | Qty | Where it goes | Plate |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | <a href="../site/build/parts3d.html#head_front_3dprint"><img src="../media/print/where/head_front_3dprint.jpg" alt="Where the head, front shell goes" width="90"></a> | <a href="parts/pollen_original/head_front_3dprint.stl"><img src="../media/print/parts/head_front_3dprint.jpg" alt="Head, front shell" width="80"></a> | **Head, front shell**<br>[`head_front_3dprint.stl`](parts/pollen_original/head_front_3dprint.stl) | 1 | the face, with both eye openings | [04](plates/04_head_front.stl) |
| **2** | <a href="../site/build/parts3d.html#head_back_rebuilt"><img src="../media/print/where/head_back_rebuilt.jpg" alt="Where the head, back shell goes" width="90"></a> | <a href="parts/pollen_modified/head_back_rebuilt.stl"><img src="../media/print/parts/head_back_rebuilt.jpg" alt="Head, back shell" width="80"></a> | **Head, back shell**<br>[`head_back_rebuilt.stl`](parts/pollen_modified/head_back_rebuilt.stl) | 1 | back of the head; the antennas come out of its top | [03](plates/03_head_back.stl) |
| **3** | <a href="../site/build/parts3d.html#head_mic_3dprint"><img src="../media/print/where/head_mic_3dprint.jpg" alt="Where the head top (mic plate) goes" width="90"></a> | <a href="parts/pollen_original/head_mic_3dprint.stl"><img src="../media/print/parts/head_mic_3dprint.jpg" alt="Head top (mic plate)" width="80"></a> | **Head top (mic plate)**<br>[`head_mic_3dprint.stl`](parts/pollen_original/head_mic_3dprint.stl) | 1 | the plate in the top of the head | [06](plates/06_head_top_antennas.stl) |
| **4** | <a href="../site/build/parts3d.html#glasses_dolder_no_centre_hole"><img src="../media/print/where/glasses_dolder_no_centre_hole.jpg" alt="Where the glasses frame goes" width="90"></a> | <a href="parts/pollen_modified/glasses_dolder_no_centre_hole.stl"><img src="../media/print/parts/glasses_dolder_no_centre_hole.jpg" alt="Glasses frame" width="80"></a> | **Glasses frame**<br>[`glasses_dolder_no_centre_hole.stl`](parts/pollen_modified/glasses_dolder_no_centre_hole.stl) | 1 | the frame round both eyes | [07](plates/07_foot_glasses.stl) |
| **5** | <a href="../site/build/parts3d.html#lens_cap_d40_3dprint"><img src="../media/print/where/lens_cap_d40_3dprint.jpg" alt="Where the big eye lens cap goes" width="90"></a> | <a href="parts/pollen_original/lens_cap_d40_3dprint.stl"><img src="../media/print/parts/lens_cap_d40_3dprint.jpg" alt="Big eye lens cap" width="80"></a> | **Big eye lens cap**<br>[`lens_cap_d40_3dprint.stl`](parts/pollen_original/lens_cap_d40_3dprint.stl) | 1 | behind the big eye's glass; the camera lens sits in it | [08](plates/08_deck_eyes.stl) |
| **6** | <a href="../site/build/parts3d.html#lens_cap_d30_3dprint"><img src="../media/print/where/lens_cap_d30_3dprint.jpg" alt="Where the small eye lens cap goes" width="90"></a> | <a href="parts/pollen_original/lens_cap_d30_3dprint.stl"><img src="../media/print/parts/lens_cap_d30_3dprint.jpg" alt="Small eye lens cap" width="80"></a> | **Small eye lens cap**<br>[`lens_cap_d30_3dprint.stl`](parts/pollen_original/lens_cap_d30_3dprint.stl) | 1 | behind the small eye's glass | [08](plates/08_deck_eyes.stl) |
| **7** | <a href="../site/build/parts3d.html#eye_spacer_d40"><img src="../media/print/where/eye_spacer_d40.jpg" alt="Where the eye spacer, big eye goes" width="90"></a> | <a href="parts/ours/eye_spacer_d40.stl"><img src="../media/print/parts/eye_spacer_d40.jpg" alt="Eye spacer, big eye" width="80"></a> | **Eye spacer, big eye**<br>[`eye_spacer_d40.stl`](parts/ours/eye_spacer_d40.stl) | 1 | black ring behind the big eye's glass | [08](plates/08_deck_eyes.stl) |
| **8** | <a href="../site/build/parts3d.html#eye_spacer_d30"><img src="../media/print/where/eye_spacer_d30.jpg" alt="Where the eye spacer, small eye goes" width="90"></a> | <a href="parts/ours/eye_spacer_d30.stl"><img src="../media/print/parts/eye_spacer_d30.jpg" alt="Eye spacer, small eye" width="80"></a> | **Eye spacer, small eye**<br>[`eye_spacer_d30.stl`](parts/ours/eye_spacer_d30.stl) | 1 | black ring behind the small eye's glass | [08](plates/08_deck_eyes.stl) |
| **9** | <a href="../site/build/parts3d.html#camera_holder"><img src="../media/print/where/camera_holder.jpg" alt="Where the camera holder goes" width="90"></a> | <a href="parts/ours/camera_holder.stl"><img src="../media/print/parts/camera_holder.jpg" alt="Camera holder" width="80"></a> | **Camera holder**<br>[`camera_holder.stl`](parts/ours/camera_holder.stl) | 1 | holds the camera behind the big eye | [10](plates/10_inside_b.stl) |
| **10** | <a href="../site/build/parts3d.html#hub_shelf"><img src="../media/print/where/hub_shelf.jpg" alt="Where the head tray (hub shelf) goes" width="90"></a> | <a href="parts/ours/hub_shelf.stl"><img src="../media/print/parts/hub_shelf.jpg" alt="Head tray (hub shelf)" width="80"></a> | **Head tray (hub shelf)**<br>[`hub_shelf.stl`](parts/ours/hub_shelf.stl) | 1 | tray in the head for the USB hub and sound card. Not final yet | [10](plates/10_inside_b.stl) |
| **11** | <a href="../site/build/parts3d.html#antenna_holder_left"><img src="../media/print/where/antenna_holder_left.jpg" alt="Where the antenna holder, left goes" width="90"></a> | <a href="parts/ours/antenna_holder_left.stl"><img src="../media/print/parts/antenna_holder_left.jpg" alt="Antenna holder, left" width="80"></a> | **Antenna holder, left**<br>[`antenna_holder_left.stl`](parts/ours/antenna_holder_left.stl) | 1 | holds the left antenna servo in the head | [09](plates/09_inside_a.stl) |
| **12** | <a href="../site/build/parts3d.html#antenna_holder_right"><img src="../media/print/where/antenna_holder_right.jpg" alt="Where the antenna holder, right goes" width="90"></a> | <a href="parts/ours/antenna_holder_right.stl"><img src="../media/print/parts/antenna_holder_right.jpg" alt="Antenna holder, right" width="80"></a> | **Antenna holder, right**<br>[`antenna_holder_right.stl`](parts/ours/antenna_holder_right.stl) | 1 | holds the right antenna servo in the head | [09](plates/09_inside_a.stl) |
| **13** | <a href="../site/build/parts3d.html#antenna_interface_x2"><img src="../media/print/where/antenna_interface_x2.jpg" alt="Where the antenna interface goes" width="90"></a> | <a href="parts/ours/antenna_interface_x2.stl"><img src="../media/print/parts/antenna_interface_x2.jpg" alt="Antenna interface" width="80"></a> | **Antenna interface**<br>[`antenna_interface_x2.stl`](parts/ours/antenna_interface_x2.stl) | 2 | on each antenna servo's horn; carries the antenna | [06](plates/06_head_top_antennas.stl) (and [00](plates/00_test_plate.stl)) |
| **14** | <a href="../site/build/parts3d.html#antenna_body_3dprint_x2"><img src="../media/print/where/antenna_body_3dprint_x2.jpg" alt="Where the antenna base goes" width="90"></a> | <a href="parts/pollen_original/antenna_body_3dprint_x2.stl"><img src="../media/print/parts/antenna_body_3dprint_x2.jpg" alt="Antenna base" width="80"></a> | **Antenna base**<br>[`antenna_body_3dprint_x2.stl`](parts/pollen_original/antenna_body_3dprint_x2.stl) | 2 | at the foot of each antenna, on top of the head | [06](plates/06_head_top_antennas.stl) |
| **15** | <a href="../site/build/parts3d.html#antenna_whip_print"><img src="../media/print/where/antenna_whip_print.jpg" alt="Where the antenna goes" width="90"></a> | <a href="parts/ours/antenna_whip_print.stl"><img src="../media/print/parts/antenna_whip_print.jpg" alt="Antenna" width="80"></a> | **Antenna**<br>[`antenna_whip_print.stl`](parts/ours/antenna_whip_print.stl) | 2 | the antenna itself, glued into the antenna base | [06](plates/06_head_top_antennas.stl) |
| **16** | <a href="../site/build/parts3d.html#neck_reference_3dprint"><img src="../media/print/where/neck_reference_3dprint.jpg" alt="Where the head base (neck) goes" width="90"></a> | <a href="parts/pollen_original/neck_reference_3dprint.stl"><img src="../media/print/parts/neck_reference_3dprint.jpg" alt="Head base (neck)" width="80"></a> | **Head base (neck)**<br>[`neck_reference_3dprint.stl`](parts/pollen_original/neck_reference_3dprint.stl) | 1 | the head's underside: the six rods end here | [05](plates/05_head_base.stl) |
| **17** | <a href="../site/build/parts3d.html#crank_arm_x6"><img src="../media/print/where/crank_arm_x6.jpg" alt="Where the crank arm goes" width="90"></a> | <a href="parts/ours/crank_arm_x6.stl"><img src="../media/print/parts/crank_arm_x6.jpg" alt="Crank arm" width="80"></a> | **Crank arm**<br>[`crank_arm_x6.stl`](parts/ours/crank_arm_x6.stl) | 6 | one on each head servo; pushes a rod up to the head. Not final yet | [11](plates/11_crank_arms.stl) |
| **18** | <a href="../site/build/parts3d.html#stewart_plate"><img src="../media/print/where/stewart_plate.jpg" alt="Where the stewart plate (servo deck) goes" width="90"></a> | <a href="parts/ours/stewart_plate.stl"><img src="../media/print/parts/stewart_plate.jpg" alt="Stewart plate (servo deck)" width="80"></a> | **Stewart plate (servo deck)**<br>[`stewart_plate.stl`](parts/ours/stewart_plate.stl) | 1 | the six head servos stand in it | [08](plates/08_deck_eyes.stl) |
| **19** | <a href="../site/build/parts3d.html#speaker_tray"><img src="../media/print/where/speaker_tray.jpg" alt="Where the speaker tray goes" width="90"></a> | <a href="parts/ours/speaker_tray.stl"><img src="../media/print/parts/speaker_tray.jpg" alt="Speaker tray" width="80"></a> | **Speaker tray**<br>[`speaker_tray.stl`](parts/ours/speaker_tray.stl) | 1 | holds the speaker on top of the electronics bay | [10](plates/10_inside_b.stl) |
| **20** | <a href="../site/build/parts3d.html#electronics_bay"><img src="../media/print/where/electronics_bay.jpg" alt="Where the electronics bay goes" width="90"></a> | <a href="parts/ours/electronics_bay.stl"><img src="../media/print/parts/electronics_bay.jpg" alt="Electronics bay" width="80"></a> | **Electronics bay**<br>[`electronics_bay.stl`](parts/ours/electronics_bay.stl) | 1 | box on the servo deck for the header card, RP2040 and amp | [09](plates/09_inside_a.stl) |
| **21** | <a href="../site/build/parts3d.html#plate_spacer_x3"><img src="../media/print/where/plate_spacer_x3.jpg" alt="Where the plate spacer goes" width="90"></a> | <a href="parts/ours/plate_spacer_x3.stl"><img src="../media/print/parts/plate_spacer_x3.jpg" alt="Plate spacer" width="80"></a> | **Plate spacer**<br>[`plate_spacer_x3.stl`](parts/ours/plate_spacer_x3.stl) | 3 | lift the servo deck onto body_down's bosses | [10](plates/10_inside_b.stl) |
| **22** | <a href="../site/build/parts3d.html#body_top_3dprint"><img src="../media/print/where/body_top_3dprint.jpg" alt="Where the body, upper shell goes" width="90"></a> | <a href="parts/pollen_original/body_top_3dprint.stl"><img src="../media/print/parts/body_top_3dprint.jpg" alt="Body, upper shell" width="80"></a> | **Body, upper shell**<br>[`body_top_3dprint.stl`](parts/pollen_original/body_top_3dprint.stl) | 1 | the tall upper body the head pokes out of | [02](plates/02_body_top.stl) |
| **23** | <a href="../site/build/parts3d.html#body_down_no_clips"><img src="../media/print/where/body_down_no_clips.jpg" alt="Where the body, lower shell goes" width="90"></a> | <a href="parts/pollen_modified/body_down_no_clips.stl"><img src="../media/print/parts/body_down_no_clips.jpg" alt="Body, lower shell" width="80"></a> | **Body, lower shell**<br>[`body_down_no_clips.stl`](parts/pollen_modified/body_down_no_clips.stl) | 1 | the body's bottom bowl: holds the bearing and the servo deck | [01](plates/01_body_down.stl) |
| **24** | <a href="../site/build/parts3d.html#bearing_adapter"><img src="../media/print/where/bearing_adapter.jpg" alt="Where the bearing adapter goes" width="90"></a> | <a href="parts/ours/bearing_adapter.stl"><img src="../media/print/parts/bearing_adapter.jpg" alt="Bearing adapter" width="80"></a> | **Bearing adapter**<br>[`bearing_adapter.stl`](parts/ours/bearing_adapter.stl) | 1 | the bearing presses into it; it sits in body_down | [09](plates/09_inside_a.stl) |
| **25** | <a href="../site/build/parts3d.html#yaw_coupler_a"><img src="../media/print/where/yaw_coupler_a.jpg" alt="Where the yaw coupler goes" width="90"></a> | <a href="parts/ours/yaw_coupler_a.stl"><img src="../media/print/parts/yaw_coupler_a.jpg" alt="Yaw coupler" width="80"></a> | **Yaw coupler**<br>[`yaw_coupler_a.stl`](parts/ours/yaw_coupler_a.stl) | 1 | in the bearing's centre: the body servo turns it, and it turns the body | [08](plates/08_deck_eyes.stl) (and [00](plates/00_test_plate.stl)) |
| **26** | <a href="../site/build/parts3d.html#base_cap_a"><img src="../media/print/where/base_cap_a.jpg" alt="Where the base cap goes" width="90"></a> | <a href="parts/ours/base_cap_a.stl"><img src="../media/print/parts/base_cap_a.jpg" alt="Base cap" width="80"></a> | **Base cap**<br>[`base_cap_a.stl`](parts/ours/base_cap_a.stl) | 1 | clamps the bearing's inner ring onto the foot | [10](plates/10_inside_b.stl) |
| **27** | <a href="../site/build/parts3d.html#foot"><img src="../media/print/where/foot.jpg" alt="Where the foot goes" width="90"></a> | <a href="parts/ours/foot.stl"><img src="../media/print/parts/foot.jpg" alt="Foot" width="80"></a> | **Foot**<br>[`foot.stl`](parts/ours/foot.stl) | 1 | the base: USB-C socket, DC jack, switch and the body servo | [07](plates/07_foot_glasses.stl) |
| **28** | under the foot | <a href="parts/ours/foot_pad_x4.stl"><img src="../media/print/parts/foot_pad_x4.jpg" alt="Foot pad" width="80"></a> | **Foot pad**<br>[`foot_pad_x4.stl`](parts/ours/foot_pad_x4.stl) | 4 | TPU pads in the foot's four pockets (optional) | [12](plates/12_foot_pads.stl) |

## Colour

One colour of PLA+ for everything, with optional sanding, primer and paint, is the most affordable. If you'd rather print in colours, the plates are already grouped by colour, so each plate is one filament. More in [COLOUR.md](COLOUR.md).

I also tried a glossy, shiny finish. It's heavy, hard work: a lot of sanding and a lot of polishing with proper tools. I wouldn't pick it up for now.

The full part-by-part plan, with every orientation and the reasons, is [PRINTING.md](PRINTING.md) (written during the build; some file paths in it are old).

## How we got here

One by one:

1. **Test plate first.** Plate 0 checked the fits in 2 h. The -0.15 mm elephant's-foot setting comes from it: the yaw coupler's horn pocket opens on the bed with 0.25 mm clearance.
2. **Supports.** Normal and tree supports were both tried; tree supports touching the build plate, at 55°, are what I use now.
3. **head_back's zig-zags.** Pollen's shells are simulation meshes and head_back printed faceted. Smoothing the whole mesh rounded every curve and was rejected; the antenna fittings and the four rim-lip corners were rebuilt as true geometry instead, same size as Pollen's. Then it was turned dome up, so the supports sit inside the shell.

   <img src="../site/build/img/print/mesh_antenna_before_after.jpg" alt="An antenna fitting of head_back: Pollen's original, the rejected smoothed version, and the rebuilt one" width="640">

4. **Glasses frame.** Pollen's centre camera hole plugged flush: the camera sits in the big eye.

   <img src="../site/build/img/print/mesh_glasses_before_after.jpg" alt="The glasses frame before and after: the hole between the eyes is closed" width="480">

5. **The servo-horn fit.** A stock MG90S horn pressed into the test plate's recesses, and a real MG90S sat in the Stewart plate's cradles. The horn's own holes turned out too small for M2 screws: the horn screws are M2 x 6 self-tapping.
6. **The foot, reprinted.** Panel re-cut to the measured USB-C board, switch and jack; a ledge drawn upside down started in mid-air, so the sleeve's bore became straight; the yaw servo's wire slot moved to the shaft end.
7. **All grey.** Every plate in grey PLA+; the robot runs on the PLA copies of the load parts.
8. **Colour plates.** Mint Ranger picked from 21 rendered colourways and regrouped one filament per plate; head_front stood upright instead of on its end.
9. **Paint.** Scottish Green on the grey prints; the first top coat crazed (see [COLOUR.md](COLOUR.md)).
10. **Late reprints.** Eye spacer rings (five heights, 6.0 mm kept), orange printed antenna whips, and body_down without the cable clips.


