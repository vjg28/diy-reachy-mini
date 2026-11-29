# Assembly

Step by step, in the order I built mine. In each picture, **orange is what you add in that step** and grey is what's already built. Tick each box as you go.

**Before you start:** every part printed ([print](../2-print/README.md)), and all the electronics soldered and tested on the desk ([electronics](../3-electronics/WIRING.md)). Don't start until every box on the electronics page is ticked.

**You'll need:** a Phillips screwdriver, a small flat screwdriver for the M3 slotted screws, pliers, flush cutters, a 1.5 mm and a 2.7 mm drill bit, superglue (CA), zip ties. Screws are listed per step; the full list is in [screws](../1-parts/screws.md). Machine screws cut their own thread in the plastic: snug, not tight.

## 1. Base

### 1.1 The foot

<img src="../media/assembly/2-1_foot.jpg" alt="The foot with the yaw servo in it" width="420">

- [ ] Yaw servo onto the foot's posts, with the screws from its bag. Its lead leaves at the shaft end.
- [ ] DC jack (nut inside), switch and USB-C board into the back panel. These are the parts you wired on the desk.
- [ ] Cut the yaw servo's plug off. Red to the red power wire, brown to the black (solder, heat-shrink). Extend its orange signal wire with a jumper that ends in a female plug.
- [ ] Feed the red/black pair, the USB lead and the yaw signal through the tunnel into the sleeve. Leave them long.
- [ ] Adapter in, switch on: +5 V the right way round at the far end of the pair. Switch off.

Screws: USB-C board, 2 x M2 x 8 (or hot glue if the holes don't line up).

### 1.2 Bearing into the lower body

<img src="../media/assembly/2-2_bearing.jpg" alt="The bearing and its adapter going into body_down from below" width="420">

- [ ] Clean the supports out of body_down's centre pocket.
- [ ] Bearing adapter into the pocket, a few drops of CA.
- [ ] Press the 6012ZZ bearing up into the adapter, pushing on its outer ring only.

No screws. If the adapter cracks, reprint it rather than gluing the bearing.

### 1.3 Body onto the foot

<img src="../media/assembly/2-3_body_on_foot.jpg" alt="body_down with the bearing lowered onto the foot, base cap on top" width="420">

- [ ] Lower body_down so the bearing slides over the foot's sleeve. Cables stay inside the sleeve.
- [ ] Clamp it with the base cap.
- [ ] Push all four wires (USB, red, black, yaw) to the back-right side of the hole, under the deck's short slot (slot C). Nothing in the middle.
- [ ] Turn the body by hand both ways: it turns freely and the wires don't pull.

Screws: base cap, 3 x M2.5 x 8.

<p><img src="../site/build/img/assembly/s04_wires.jpg" alt="Photo marked up: coupler in the middle, 5 mm ring, slot C at the back right; push all wires there" width="260"> <img src="../site/build/img/assembly/s05_slack.jpg" alt="Side cut: wires straight up through slot C, a slack loop in the bay, tied only at the board end" width="360"></p>

Stiff wires can't curl in the 5 mm gap round the coupler, so they go straight up through slot C, with the slack as a loop in the bay. This is what locked my body's turn the first time.

<p><a href="../media/photos/5-assembly-base/01_foot-wiring.jpg"><img src="../media/photos/5-assembly-base/thumbs/01_foot-wiring.jpg" alt="The foot on the bench with the DC jack and power wires" width="150"></a> <a href="../media/photos/5-assembly-base/02_bearing-in-foot.jpg"><img src="../media/photos/5-assembly-base/thumbs/02_bearing-in-foot.jpg" alt="The 6012ZZ seated, the cable bundle up the bore" width="150"></a> <a href="../media/photos/5-assembly-base/03_bearing-closeup.jpg"><img src="../media/photos/5-assembly-base/thumbs/03_bearing-closeup.jpg" alt="Looking down through the bearing at the yaw servo and the wires" width="150"></a></p>

*Mine: the foot being wired, the bearing in, the wires up the middle.*

## 2. Drive

### 2.1 Servo deck

<img src="../media/assembly/3-1_servo_deck.jpg" alt="Plate spacers, the Stewart plate and its six servos going into the body" width="420">

- [ ] Plate spacers into body_down's bosses, screw heads deep in the counterbores.
- [ ] Six head servos onto the Stewart plate's walls, ears on the inside face.
- [ ] Lower the plate onto the spacers, all four wires straight up through slot C.
- [ ] Leave a loose 5-6 cm loop of wire in the bay. Tie the wires only at the board end, never at the slot.

Screws: spacers 3 x M2.5 x 8; deck onto the spacers 3 x M2.5 x 8; servo ears with their own screws.

### 2.2 Electronics bay

<img src="../media/assembly/3-2_bay.jpg" alt="The electronics bay with the header card going onto the deck" width="420">

- [ ] Header card into the bay's two slotted posts, pins facing back. RP2040 on its pad with foam tape.
- [ ] The amplifier sits beside the card, powered from the ends of the V and G buses.
- [ ] Bay onto the deck. Go gently on the screw at the thin corner: the floor there is under 1 mm.
- [ ] Red/black pair into the KF301. Meter it for +5 V the right way round before any servo is plugged in.
- [ ] Head servos on columns 1-6, the yaw on column 7, the two antenna extension leads on 8 (right) and 9 (left).
- [ ] USB cable into the RP2040; its other end goes up to the hub later.

Screws: bay 3 x M2.5 x 8.

### 2.3 Crank arms

<img src="../media/assembly/3-3_arms.jpg" alt="Six crank arms going onto the servo horns" width="420">

<img src="img/arm.svg" alt="Side view: the horn in the arm's recess, 2 self-tapping screws, the hollow ball on an M3 screw cut to 18 mm with its nut in the trap" width="560">

- [ ] Power on and centre all servos: `uv run tools/bench.py --home` in `5-software/`.
- [ ] Each horn on its spline at the tooth closest to the arm's level position.
- [ ] Arm over the horn, the horn in the recess on its back.
- [ ] Ball stud: an M3 x 20 cut to 18 mm, through the hollow ball and the arm, nut in the trap underneath.
- [ ] Sweep each arm with no rods yet (`bench.py --sweep 0` to `--sweep 5`). Nothing touches the plate, the bay or the body.

Screws: 2 x No.2 x 6.5 self-tapping per arm (12); 6 x M3 x 20 slotted cut to 18 + nut.

### 2.4 Rods

<img src="../media/assembly/3-4_rods.jpg" alt="The six rods on the crank arms" width="420">

<img src="img/rod.svg" alt="A threaded rod with a ball link on each end, measured socket centre to socket centre" width="560">

- [ ] A ball link on each end of six M3 rods.
- [ ] Set all six to exactly the same length, socket centre to socket centre. Write it down: it goes into the software as `rod_mm`.
- [ ] Snap each lower link onto its crank ball (pliers help). The top ends wait for the head base.

### 2.5 Yaw coupler

<img src="../media/assembly/3-5_coupler.jpg" alt="The yaw coupler going into the centre of the deck" width="420">

Do this before the speaker tray: the tray hides the coupler's screws.

- [ ] Coupler onto the yaw servo's horn.
- [ ] Body facing forward, servo centred: press the coupler onto the spline and screw it to the deck from the top. Look round it: no wire trapped under it.
- [ ] Turn the body a quarter turn each way by hand: the wires slide a little in slot C.

Screws: coupler onto the horn 2 x No.2 x 6.5 self-tapping; coupler to the deck 3 x M2.5 x 8.

### 2.6 Speaker

<img src="../media/assembly/3-6_speaker.jpg" alt="The speaker in its tray going onto the bay" width="420">

- [ ] Speaker into the tray, zip ties through the grooves. Its wires go to the amp's L OUT + and −.
- [ ] Tray onto the bay's four bosses.

Screws: tray 4 x M2.5 x 8.

<p><a href="../media/photos/6-assembly-drive/02_deck-six-servos.jpg"><img src="../media/photos/6-assembly-drive/thumbs/02_deck-six-servos.jpg" alt="The deck with six servos around the bay" width="150"></a> <a href="../media/photos/6-assembly-drive/03_deck-wired.jpg"><img src="../media/photos/6-assembly-drive/thumbs/03_deck-wired.jpg" alt="Every servo lead plugged into the header card" width="150"></a> <a href="../media/photos/6-assembly-drive/05_arm-closeup.jpg"><img src="../media/photos/6-assembly-drive/thumbs/05_arm-closeup.jpg" alt="One crank arm on its horn" width="150"></a> <a href="../media/video/drive-deck-servo-test.mp4"><img src="../media/video/posters/drive-deck-servo-test.jpg" alt="Video: the wired deck with the arms on, servos twitching through a test" width="150"></a> <a href="../media/photos/6-assembly-drive/07_six-rods-upright.jpg"><img src="../media/photos/6-assembly-drive/thumbs/07_six-rods-upright.jpg" alt="All six rods standing up from the arms" width="150"></a> <a href="../media/video/rod-end-ball-joint.mp4"><img src="../media/video/posters/rod-end-ball-joint.jpg" alt="Video: a ball link on its rod, turned by hand" width="150"></a> <a href="../media/photos/6-assembly-drive/10_speaker-tray.jpg"><img src="../media/photos/6-assembly-drive/thumbs/10_speaker-tray.jpg" alt="The speaker tray over the bay" width="150"></a></p>

*Mine: six servos on the deck, every lead plugged in, an arm, the arms twitching (video), the six rods, a ball link (video), the speaker tray.*

## 3. Head

The head is built in two halves on the bench: the face, and the back with the antennas.

### 3.1 Eyes

<img src="../media/assembly/4-1_eyes.jpg" alt="The glasses frame with the watch glasses, spacer rings and lens caps" width="420">

- [ ] A 1 mm watch glass in each of the glasses frame's eye seats (39 mm and 29.5 mm), a black spacer ring behind each.
- [ ] Lens caps onto the frame.

### 3.2 Face

<img src="../media/assembly/4-2_face.jpg" alt="head_front going onto the glasses frame" width="420">

- [ ] Glasses frame onto head_front.
- [ ] Look through both eyes: no dust on the glass.

Screws: 4 x M2.5 x 8.

### 3.3 Camera

<img src="../media/assembly/4-3_camera.jpg" alt="The camera and its holder behind the big eye, seen from the back" width="420">

- [ ] Camera board onto the holder.
- [ ] The 90° USB-C lead into the camera, cable pointing back.
- [ ] Drill the holder's two holes to 2.7 mm, then screw it to the glasses frame, lens in the big eye.

Screws: camera 4 x M2 x 8; holder 2 x M2.5 x 8.

### 3.4 Head tray

<img src="../media/assembly/4-4_head_tray.jpg" alt="The head tray with the USB hub and the sound card behind the camera" width="420">

- [ ] Hub onto the head tray (zip ties), the tray onto the holder's panel.
- [ ] Sound card zip-tied to the holder's back.
- [ ] Camera and sound card into the hub. Keep a port free for the RP2040. Mic into the sound card's pink jack.
- [ ] The AUX cable from the sound card goes down the neck to the amp in the body.

Screws: tray 2 x M2 x 8.

### 3.5 Antennas

<img src="../media/assembly/4-5_antennas.jpg" alt="The antenna servos in their holders on head_back" width="420">

<img src="img/horn.svg" alt="The double-arm horn trimmed to 15 mm across, a 1.5 mm hole 5.5 mm from the centre in each arm" width="420">

- [ ] Each antenna servo into its holder.
- [ ] Trim each double-arm horn to 15 mm across, then drill a 1.5 mm hole in each arm, 5.5 mm from the centre.
- [ ] Horn on the spline, the antenna interface onto it.
- [ ] Holders into head_back.

Screws: interfaces 2 x No.2 x 6.5 self-tapping each; holders 3 x M2.5 x 8 each; servo ears with their own screws.

<p><a href="../media/photos/7-assembly-head/02_head-back-on.jpg"><img src="../media/photos/7-assembly-head/thumbs/02_head-back-on.jpg" alt="head_back on the head base with the antenna servos in" width="150"></a> <a href="../media/photos/7-assembly-head/04_head-open-closeup.jpg"><img src="../media/photos/7-assembly-head/thumbs/04_head-open-closeup.jpg" alt="Inside head_back: antenna servos in their holders, cables up the middle" width="150"></a></p>

*Mine: head_back with both antenna servos in.*

## 4. Close up

### 4.1 Head base onto the rods

<img src="../media/assembly/5-1_head_base.jpg" alt="The head base going onto the six rods" width="420">

- [ ] Six balls into the head base: M3 x 20, a spare nut under each head as a spacer, a nut to hold it.
- [ ] Snap each rod's top link onto its ball.
- [ ] Cables up through it: the two USB cables through the round centre hole, the thin wires (AUX, antenna leads) through the back slot.
- [ ] Move the head through its range by hand: every cable has slack.
- [ ] Test now, while the body is open: arms level, head up and down, body turns, speaker plays.

Screws: 6 x M3 x 20 slotted + nut.

### 4.2 Upper body

<img src="../media/assembly/5-2_body_top.jpg" alt="body_top lowered over the drive" width="420">

- [ ] Last look inside: every plug seated, the KF301 tight, nothing in an arm's path.
- [ ] Lower body_top over the drive onto body_down.

Screws: 4 x M2.5 x 8 Phillips, up through the floor (a screwdriver reaches, a hex key doesn't).

### 4.3 Head

<img src="../media/assembly/5-3_head.jpg" alt="The two head halves and the head top going on" width="420">

- [ ] Antenna servos onto the extension leads: right on column 8's, left on column 9's.
- [ ] head_back onto the head base.
- [ ] Hold head_front close and plug in: the USB lead into the hub, the RP2040's USB into the free port.
- [ ] head_front onto head_back, head top in place. Nothing pinched.

Screws: head_back 2 x M2.5 x 8; head_front 4 x M2.5 x 8 Phillips.

### 4.4 Antennas

<img src="../media/assembly/5-4_antennas.jpg" alt="The antenna bases and antennas going on" width="420">

- [ ] Glue each antenna into its base.
- [ ] Each base onto its interface.

Screws: 2 x M2.5 x 8.

<p><a href="../media/photos/6-assembly-drive/11_head-base-on-rods.jpg"><img src="../media/photos/6-assembly-drive/thumbs/11_head-base-on-rods.jpg" alt="The head base on its six rods" width="150"></a> <a href="../media/photos/7-assembly-head/01_body-closed.jpg"><img src="../media/photos/7-assembly-head/thumbs/01_body-closed.jpg" alt="The body closed, cables out of the top" width="150"></a> <a href="../media/photos/7-assembly-head/06_head-closed.jpg"><img src="../media/photos/7-assembly-head/thumbs/06_head-closed.jpg" alt="The head closed: the robot fully assembled" width="150"></a> <a href="../media/photos/9-finished/03_with-antennas.jpg"><img src="../media/photos/9-finished/thumbs/03_with-antennas.jpg" alt="The finished robot with antennas" width="150"></a></p>

*Mine: the head base on its rods, the body closed, the head closed, antennas on.*

## 5. Power on

- [ ] Switch off. Laptop cable into the foot.
- [ ] The laptop sees the RP2040, the camera and the sound card.
- [ ] Adapter in, switch on. `bench.py --home`: every arm sits near home.
- [ ] One joint at a time, `--sweep 0` to `--sweep 8`. Watch the rods for binding and the cables for pull.
- [ ] Then set it up and run the software: [set up and first run](../5-software/SETUP.md).

<p><a href="../media/video/just-born-first-words.mp4"><img src="../media/video/posters/just-born-first-words.jpg" alt="Video: first power-on, the headless drive moving and speaking" width="150"></a> <a href="../media/video/moves-from-app.mp4"><img src="../media/video/posters/moves-from-app.jpg" alt="Video: the robot playing moves picked in the app" width="150"></a></p>

*Mine: first power-on and first words (video), then moves from the app (video).*

The full web version of this guide, with more drawings, is [site/build/assembly.html](../site/build/assembly.html). It's optional and may be out of date. The pictures here come from `tools/print_art/render_steps.mjs`.
