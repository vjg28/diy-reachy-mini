# Build media catalog

Real photos and videos of the first Reachy Mini hobby build (V1), taken on the owner's phone. Every file here was re-encoded from a copy: auto-oriented, converted to sRGB / BT.709, and stripped of all metadata (GPS, device, timestamps).

- Photos: `photos/<phase>/NN_slug.jpg`, 1600 px on the long side, JPEG q82; `thumbs/` beside them at 480 px.
- Hero shots: `hero/`, 2400 px.
- Videos: `video/<slug>.mp4`, H.264, 1280 px on the long side, CRF 28, faststart; audio kept only where the robot speaks. Posters in `video/posters/`.
- GIFs: `gif/`, 480 px wide, for the README.
- `_review/` is gitignored: files held back for privacy, see `_review/NOTES.md`.
- `video/film_*.mp4` are rendered films from `media/film/`, not phone footage, and are not listed here.

## Hero

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `hero/01_finished-with-antennas.jpg` | IMG_4235.HEIC | The finished robot with antennas, front on, laptop beside it. | hero |
| `hero/02_finished-head-tilt.jpg` | IMG_4237.HEIC | The finished robot with antennas from a lower angle. | hero |
| `hero/03_finished-with-app.jpg` | IMG_4233.HEIC | The finished robot without antennas next to the app on the laptop. | hero |

None of the finished-robot photos has a clean background (each has the laptop, a mirror or desk clutter); see Gaps.

## Demo GIFs

| File | Source | What it shows | Use |
| --- | --- | --- | --- |
| `gif/nod-and-look.gif` (6170 KB) | IMG_4231.MOV (26.7-30.7 s) | Head nods, turns and tilts against a plain wall (4 s loop). | gallery |
| `gif/antennas-emotion.gif` (2509 KB) | IMG_4232.MOV (22.3-27.3 s) | Antennas swing wide while the head moves (5 s loop). | README (what it does) |
| `gif/antennas-wiggle.gif` (2275 KB) | D59E0848-2ACF-42F9-923F-22B067091A7C.MP4 (18-23 s) | The head tilts back and the antennas wiggle (5 s loop). | README / social |
| `gif/emotions.gif` (6702 KB) | the emotions post's video on X (0-7 s) | Head tilts and big antenna moves from Pollen's emotions, laptop beside it (7 s loop). | README (first GIF) |
| `gif/face-tracking.gif` (6904 KB) | IMG_4238.MOV (91.2-96.8 s) | The phone moves around the robot and its head keeps turning to face it; the crop follows the robot (5.6 s loop). | README (second GIF) |
| `gif/sleep-wake.gif` (6248 KB) | the wake-up post's video on X (0-7.6 s) | Asleep with antennas folded, then it wakes: antennas spring up and the head comes up (7.6 s loop). | README (third GIF) |

## Parts and unboxing (`1-parts`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/1-parts/01_mg90s-servo.jpg` | IMG_3972.HEIC | A TowerPro MG90S micro servo, one of the nine that move the robot. | README (parts) / gallery |
| `photos/1-parts/02_power-adapter-5v-5a.jpg` | IMG_4057.HEIC | The 5 V 5 A wall adapter that powers the servos and the amp, label readable. | assembly step 1 (power) / BOM |
| `photos/1-parts/03_dc-jack.jpg` | IMG_3976.HEIC | The panel-mount DC barrel jack that goes in the foot. | assembly step 2 (foot) |
| `photos/1-parts/04_usb-c-breakout.jpg` | IMG_3979.HEIC | The small USB-C breakout board for the single cable to the laptop. | assembly step 1 / BOM |
| `photos/1-parts/05_pin-header.jpg` | IMG_3980.HEIC | A strip of male pin header for the header card. | electronics (header card) |
| `photos/1-parts/06_usb-hub-top.jpg` | IMG_3981.HEIC | The 4-port USB hub board as it arrived, top side. | electronics (USB hub) / BOM |
| `photos/1-parts/07_usb-hub-ports.jpg` | IMG_3985.HEIC | The same USB hub board from the side, showing its four USB-A ports. | BOM |
| `photos/1-parts/08_speaker-front.jpg` | IMG_3986.HEIC | The 2-inch 4-ohm speaker, front. | BOM / assembly step 3 (speaker tray) |
| `photos/1-parts/09_speaker-back.jpg` | IMG_3988.HEIC | The 2-inch speaker from the back, showing its solder tabs. | electronics (audio) |
| `photos/1-parts/10_camera-ov4689.jpg` | IMG_3993.HEIC | The Waveshare OV4689 USB camera module with its lens. | BOM / assembly step 4 (camera) |
| `photos/1-parts/11_camera-back.jpg` | IMG_3995.HEIC | The camera module in its white case, seen from the back. | gallery |
| `photos/1-parts/12_threaded-rods.jpg` | IMG_3971.HEIC | Six M3 threaded rods for the Stewart platform next to a tape measure. | assembly step 3 (rods) |
| `photos/1-parts/13_perfboard.jpg` | IMG_4059.HEIC | A small piece of perfboard before it is cut down to the header card. | electronics (header card) |
| `photos/1-parts/14_rp2040-zero-and-headers.jpg` | IMG_4060.HEIC | The RP2040-Zero board and two header strips next to its Robu bag. | README (parts) / electronics |
| `photos/1-parts/15_pam8403-amp.jpg` | IMG_4076.HEIC | The PAM8403 audio amplifier board. | electronics (audio) |

## Printing (`2-printing`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/2-printing/01_ender-grey-plate.jpg` | IMG_4023.HEIC | A plate of grey PLA+ parts finished on the Ender printer. | README (print) / 2-print |
| `photos/2-printing/02_head-back-grey.jpg` | IMG_4032.HEIC | The grey head_back shell, printed, held up to show its surface. | 2-print / gallery |
| `video/printing-grey-plate.mp4` (1358 KB) | IMG_4024.MOV | The Ender printing a plate of grey PLA+ parts (10 s, no audio). | 2-print / README (print) |

## Painting and colour (`3-painting`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/3-painting/01_primer-shells.jpg` | IMG_4161.HEIC | The shells laid out on newspaper after grey primer. | 2-print/COLOUR.md (spray paint) |
| `photos/3-painting/02_primer-shells-side.jpg` | IMG_4163.HEIC | The primed shells on newspaper from a lower angle. | COLOUR.md |
| `photos/3-painting/03_primer-shells-top.jpg` | IMG_4165.HEIC | The primed shells from above: body, head halves, eye frame. | COLOUR.md |
| `photos/3-painting/04_primer-ring.jpg` | IMG_4166.HEIC | One ring-shaped shell part primed on cardboard. | COLOUR.md |
| `photos/3-painting/05_black-eye-parts.jpg` | IMG_4167.HEIC | The eye frame and lens parts sprayed black on newspaper. | COLOUR.md |
| `photos/3-painting/06_head-on-body-test-fit.jpg` | 9D137160-29C9-462E-A7C0-1AF461FA5474.JPG | The white head shell held on the mint body to check the colours together. | COLOUR.md / gallery |
| `photos/3-painting/07_all-parts-flatlay.jpg` | IMG_4170_SnapseedCopy.heic | Every painted and printed part laid out on a table before assembly. | README / gallery |
| `photos/3-painting/08_all-parts-flatlay-2.jpg` | IMG_4171.heic | A second flat lay of all the parts from a slightly different angle. | gallery |

## Electronics and soldering (`4-electronics`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/4-electronics/01_header-card-on-rp2040.jpg` | D6B8D1D3-0DCF-4EE0-9491-C4E4C90110A3.JPG | The finished header card with the RP2040-Zero and screw terminal, held in hand. | 3-electronics/WIRING.md (header card) |
| `photos/4-electronics/02_controller-bay-dry-fit.jpg` | IMG_4062.HEIC | The header card and RP2040 dry-fitted in the printed triangular controller bay. | assembly step 1 |
| `photos/4-electronics/03_controller-bay-soldering.jpg` | IMG_4064.HEIC | The controller bay on the bench next to the soldering iron. | 3-electronics |
| `photos/4-electronics/04_header-card-side.jpg` | IMG_4069.HEIC | The header card and RP2040 from the side, showing the upright pins. | WIRING.md (header card) |
| `photos/4-electronics/05_header-card-back.jpg` | IMG_4071.HEIC | The header card and RP2040 from the other side, with the screw terminal. | WIRING.md |
| `photos/4-electronics/06_hub-feed-cable-stripped.jpg` | IMG_4078.HEIC | The cut USB-A-to-C cable stripped to red, black and data wires to feed the hub. | WIRING.md (USB hub feed) / troubleshooting |
| `photos/4-electronics/07_usb-hub-wired.jpg` | IMG_4079.HEIC | The USB hub on the desk, powered, with the camera, sound card and laptop cables plugged in. | assembly step 1 (bench test) |
| `photos/4-electronics/08_amp-wired.jpg` | IMG_4186.HEIC | The PAM8403 amp with its power and speaker leads soldered and jumper plugs on. | WIRING.md (audio) |
| `video/servo-sweep-bench-test.mp4` (1328 KB) | IMG_4074.MOV | The first MG90S servo sweeping on the bench, driven by the RP2040 (24 s, no audio). | assembly step 1.4 (bench test) / 5-software bench test |

## Assembly: base (foot, bearing, yaw) (`5-assembly-base`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/5-assembly-base/01_foot-wiring.jpg` | IMG_4098.HEIC | The printed foot on the bench with the DC jack and power wires going in. | assembly step 2 (foot) |
| `photos/5-assembly-base/02_bearing-in-foot.jpg` | IMG_4100.HEIC | The 6012ZZ bearing pressed into the foot with the cable bundle through the bore. | assembly step 2 (bearing) |
| `photos/5-assembly-base/03_bearing-closeup.jpg` | IMG_4155.HEIC | A close-up of the bearing and the yaw servo with the wires through the centre. | assembly step 2 / troubleshooting (wires locked the yaw) |
| `photos/5-assembly-base/04_yaw-horn.jpg` | WhatsApp image | A servo horn held up beside the foot and bearing, ready for the yaw coupler. | assembly step 2 (yaw coupler) |

## Assembly: drive (Stewart platform) (`6-assembly-drive`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/6-assembly-drive/01_deck-beside-body.jpg` | IMG_4156.HEIC | The drive deck with its six servos next to the body ring on the bench. | assembly step 3 |
| `photos/6-assembly-drive/02_deck-six-servos.jpg` | IMG_4157.HEIC | The drive deck from above: six servos in their brackets around the controller bay. | assembly step 3 / README |
| `photos/6-assembly-drive/03_deck-wired.jpg` | IMG_4177.HEIC | The drive deck with all servo leads plugged into the header card. | assembly step 3 (servo plugs) |
| `photos/6-assembly-drive/04_deck-in-body.jpg` | IMG_4175.HEIC | The wired drive deck next to the mint lower body before it goes in. | assembly step 3 |
| `photos/6-assembly-drive/05_arm-closeup.jpg` | IMG_4182.HEIC | A close-up of one crank arm on its servo and bracket. | assembly step 3 (arms) |
| `photos/6-assembly-drive/06_first-rod.jpg` | IMG_4183.HEIC | The drive in the body with the first threaded rod and ball ends fitted. | assembly step 3 (rods) |
| `photos/6-assembly-drive/07_six-rods-upright.jpg` | IMG_4184.HEIC | All six rods with ball ends standing up from the arms. | assembly step 3 (rods) / README |
| `photos/6-assembly-drive/08_drive-top-view.jpg` | IMG_4188.HEIC | The full drive from above: six arms, rods, controller and wiring in the body. | assembly step 3 |
| `photos/6-assembly-drive/09_drive-top-view-2.jpg` | IMG_4190.HEIC | The same top view with the rods tilted in. | gallery |
| `photos/6-assembly-drive/10_speaker-tray.jpg` | IMG_4192.HEIC | The speaker tray fitted in the middle of the drive. | assembly step 3 (speaker tray) |
| `photos/6-assembly-drive/11_head-base-on-rods.jpg` | IMG_4194.HEIC | The head base plate mounted on the six rods above the drive. | assembly step 4 (head base) / README |
| `photos/6-assembly-drive/12_stewart-platform.jpg` | IMG_4195.HEIC | The complete Stewart platform with the head base, rods and speaker, from the front. | README / assembly step 4 |
| `photos/6-assembly-drive/13_stewart-platform-close.jpg` | IMG_4197.HEIC | A closer view of the Stewart platform and the cables running up to the head base. | assembly step 4 (cable routing) |
| `video/drive-deck-servo-test.mp4` (373 KB) | IMG_4179.MOV | The wired drive deck with arms on, servos twitching through a test (6 s, no audio). | assembly step 3 (arms) |
| `video/rod-end-ball-joint.mp4` (578 KB) | IMG_4181.MOV | A ball-joint rod end on a threaded rod, turned by hand to show how it moves (8 s, no audio). | assembly step 3 (rods) / troubleshooting |
| `video/drive-and-head-base-before-power-on.mp4` (2668 KB) | IMG_4198.MOV | The finished drive with the head base on its six rods, filmed around before the first power-on (28 s, no audio; the clip ends where the owner notices the power was off). | gallery / troubleshooting (switch the 5 V on) |
| `video/just-born-first-words.mp4` (3159 KB) | IMG_4199.MOV | First power-on: the headless Stewart platform moves and speaks its first words ("I was just born... Thank you for making me") (41 s, audio kept). | README (first words) / gallery |

## Assembly: head and closing up (`7-assembly-head`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/7-assembly-head/01_body-closed.jpg` | 2998885F-9519-415A-A838-D987CD9C3DEF.JPG | The mint body closed over the drive, cables coming out of the top, no head yet. | assembly step 5 (close up) |
| `photos/7-assembly-head/02_head-back-on.jpg` | IMG_4207.HEIC | The head back shell mounted on the head base, with the servo leads still loose. | assembly step 4 (head) |
| `photos/7-assembly-head/03_head-open-inside.jpg` | IMG_4209.HEIC | The open head from the front: camera, eye servos and wiring inside. | assembly step 4 (head wiring) |
| `photos/7-assembly-head/04_head-open-closeup.jpg` | IMG_4210.HEIC | A closer look inside the open head. | assembly step 4 |
| `photos/7-assembly-head/05_head-open-with-cad.jpg` | IMG_4211.HEIC | The open head next to the laptop showing the same part in the CAD viewer. | gallery |
| `photos/7-assembly-head/06_head-closed.jpg` | IMG_4212.HEIC | The head closed with its maroon top, the robot fully assembled. | assembly step 5 (done) |
| `video/head-on-first-look.mp4` (169 KB) | IMG_4213.MOV | The fully assembled robot, head on, a short first look (2 s, no audio). | gallery |

## Software and calibration (`8-software`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/8-software/01_robot-with-app.jpg` | IMG_4233.HEIC | The finished robot next to the laptop running the Reachy app's moves gallery. | 5-software/README.md |
| `video/moves-from-app.mp4` (830 KB) | IMG_4234.MOV | The robot playing moves picked in the Reachy app on the laptop (14 s, no audio). | 5-software/README.md (app) |
| `video/moves-gallery-demo.mp4` (2540 KB) | IMG_4238.MOV | A longer run through the app's moves gallery, the robot nodding, turning and moving its antennas (42 s, no audio; cut before the camera view showed a face). | 5-software/README.md / gallery |

## Finished robot and demos (`9-finished`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/9-finished/01_finished-front.jpg` | IMG_4214.HEIC | The finished robot from the front, before the antennas. | gallery |
| `photos/9-finished/02_head-top.jpg` | IMG_4215.HEIC | The head from above, showing the maroon top and antenna sockets. | gallery |
| `photos/9-finished/03_with-antennas.jpg` | IMG_4235.HEIC | The finished robot with its antennas, next to the laptop. | hero / README |
| `photos/9-finished/04_with-antennas-2.jpg` | IMG_4236.HEIC | The same pose from a slightly lower angle. | gallery |
| `photos/9-finished/05_with-antennas-3.jpg` | IMG_4237.HEIC | The finished robot with antennas, head tilted slightly. | hero / gallery |
| `video/finished-idle.mp4` (214 KB) | IMG_4230.MOV | The finished robot (no antennas) idling against a plain wall (5 s, no audio). | gallery |
| `video/finished-moves-white-wall.mp4` (1934 KB) | IMG_4231.MOV | The finished robot with antennas running emotions against a plain wall (42 s, no audio). | README demo / gallery |
| `video/emotions-with-antennas.mp4` (2009 KB) | IMG_4232.MOV | Emotions with big antenna moves and head tilts (37 s, no audio; trimmed to start after the laptop showing a face). | README demo / gallery |
| `video/antennas-dance.mp4` (1687 KB) | D59E0848-2ACF-42F9-923F-22B067091A7C.MP4 | The finished robot dancing with its antennas on a shelf (32 s, no audio). | README demo / gallery |

## Problems and fixes (`fixes`)

| File | Original | What it shows | Use |
| --- | --- | --- | --- |
| `photos/fixes/01_servo-numbering.jpg` | WhatsApp image | The drive deck with the six servos numbered 1-6 by hand, used to check the pin map (labels came out mirrored against the CAD). | troubleshooting (pin check) / WIRING.md |
## Not used

Near-duplicates of a shot above, or too short to be useful. The originals stay with the owner.

| Original | Why |
| --- | --- |
| IMG_3973, IMG_3974 | Adapter in hand; `1-parts/02` shows the same adapter with a readable label. |
| IMG_3975, IMG_3977 | Same DC jack as IMG_3976. |
| IMG_3978 | Same USB-C breakout as IMG_3979. |
| IMG_3982, IMG_3983, IMG_3984 | Same USB hub as IMG_3981 / IMG_3985. |
| IMG_3987 | Same speaker as IMG_3986 / IMG_3988. |
| IMG_3992, IMG_3994 | Same camera as IMG_3993. |
| IMG_4058 | Blurry barrel plug under a pink light. |
| IMG_4063, IMG_4065 | Same controller bay as IMG_4062 / IMG_4064. |
| IMG_4070 | Same header card as IMG_4069 / IMG_4071. |
| IMG_4077 | Same amp as IMG_4076. |
| IMG_4164 | Same primed shells as IMG_4163. |
| IMG_4170 | Unedited original of IMG_4170_SnapseedCopy (the edited copy is used). |
| IMG_4185 | Same six rods as IMG_4184. |
| IMG_4187 | Same amp wiring as IMG_4186. |
| IMG_4189 | Same top view as IMG_4188 / IMG_4190. |
| IMG_4193 | Same speaker tray as IMG_4192. |
| IMG_4196 | Same Stewart platform as IMG_4195. |
| IMG_4208 | Same head-back shot as IMG_4207. |
| Three more WhatsApp images | Same yaw-horn shot as `5-assembly-base/04`. |
| IMG_4068.MOV (0.5 s), IMG_4097.MOV (0.8 s) | Too short; the photos around them show the same thing. |
| IMG_4072.MOV, IMG_4073.MOV | Short servo-horn clips; `servo-sweep-bench-test.mp4` shows the same sweep. |
| B2FD69A1-...JPG | A different, white robot arm, not this build. |

Held back for privacy (in the gitignored `_review/`, with reasons in `_review/NOTES.md`): 84d3524a-...JPG, IMG_4180, IMG_4203, AF35F144-...JPG, 9CD15F07-...MP4, IMG_4099.MOV.

## Gaps

Shots the guide would want that none of the photos or videos show:

- **Printing:** no test plate with a servo horn pressed in (2-print step 1); no Mint Ranger colour reprints.
- **Painting:** only primer and the black eye parts; no final Scottish Green or white coats, no photo of the first coat that cracked.
- **Electronics:** no header card mid-solder or its underside (the joints); no USB-C breakout with its CC resistors wired; no audio chain on the bench (sound card, lapel mic, AUX cable, amp to speaker); no ground-loop before/after.
- **Base:** no close-up of the DC jack and switch wired in the foot; no hub-feed cable soldered to the foot breakout; no "body on the foot" step; no yaw coupler screwed to the deck (M2.5 x 8).
- **Drive:** no rods being measured or cut (the 105 mm ball-to-ball check); no arm levelling with `drive_test.py level`.
- **Head:** no hub tray in the head; no camera fitted in the right eye or its holder; no watch-glass eyes with the 6.0 mm spacer rings; no antennas or antenna servos being fitted; no step-by-step of the head halves closing.
- **Software:** no screenshots of flashing the RP2040, `reachy status`, `calibration.json`, the dashboard or AI mode (screen captures would read better than phone photos of the laptop).
- **Finished:** no hero shot on a clean background (plain wall or sweep, no laptop, mirror or clutter), and no side or back views of the finished robot.
