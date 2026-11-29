# Electronics: solder and test

Do all of this on the desk, before you build anything. Solder the header card, check the power, wire the sound, then plug everything together and test it. Only start the [assembly](../4-assembly/ASSEMBLY.md) once every box here is ticked.

![How the electronics connect: laptop USB to the hub in the head (camera, sound card, RP2040); the 5 V adapter to the header card (servos, amplifier); one ground wire between them](wiring.svg)

Two power supplies, joined by one ground wire. The laptop's USB powers the hub, camera, sound card and RP2040. The 5 V adapter powers the nine servos and the amplifier. The RP2040's ground goes to the servo ground; that is the only wire between the two sides.

## What you need

- **Tools:** soldering iron (330-350 °C), thin solder with flux inside (0.6-0.8 mm), a damp sponge, flush cutters, a multimeter with a beep (continuity) setting, heat-shrink or tape.
- **Parts:** everything in the Electronics, Sound, Power and Cables sections of the [BOM](../1-parts/BOM.md).

New to soldering? Touch the iron to the pad and the pin together, count two, feed solder into the joint, then lift the solder and the iron. A good joint is a small shiny cone round the pin. 3-4 seconds in all; much longer can lift the copper off the board.

<p><img src="../site/build/img/electronics/solder-3-joint.svg" alt="How to make one joint: iron on pad and pin, feed solder in, lift away" width="380"> <img src="../site/build/img/electronics/solder-4-good-bad.svg" alt="A good joint is a shiny cone; a ball on top or a bridge between pins is bad" width="380"></p>

## 1. The header card

Every servo has a 3-pin plug (signal, +5 V, ground), and a ready-made 3-row servo header isn't sold in India. So you make one: three strips of pins on a small piece of perfboard, two bare wires to join the power pins, and a screw terminal for the adapter. About an hour.

This is what you're making. Keep it open while you solder:

<img src="header_card.svg" alt="Header card, copper side: header strips in rows B (S), C (V), D (G) at holes 2-10; V bus C2-C12; G bus D1-D14 and a link D14-C14; KF301 legs in C12 (+) and C14 (-); RP2040 GP0-GP8 bridged to the S row, its GND to D1" width="720">

Holes are numbered 1 to 15 from the end where the perfboard's mounting holes were. Rows are A to E, A at the bottom.

- [ ] **Cut three strips.** Snap the 1 x 40 header into three strips of 9 pins: one each for S (signal), V (+5 V) and G (ground).
- [ ] **Fit them.** From the plain side, push the short ends through rows B, C and D, holes 2 to 10. Plastic flat on the board, long pins on the plain side. Hole 1 stays free, and holes 11-15 stay free for the terminal.
- [ ] **Cut the board.** Mark the board 15 holes long and 5 rows tall (about 38.5 x 13 mm). Pull the strips out, score along the marks, snap, sand the edges flat, and push the strips back in.
- [ ] **Solder the strips.** Tape them down and flip the board. Solder only the two end pins of each strip, check the strips stand straight, then solder the other 21.
- [ ] **V bus.** Strip a jumper wire to bare copper. Lay it along row C from hole 2 to hole 12 and solder it to every pin.
- [ ] **G bus.** Another bare wire along row D, hole 1 to hole 14. Then a short link from D14 to C14.
- [ ] **Screw terminal.** The KF301 goes on the copper side, legs in C12 (+5 V) and C14 (ground), about 1.5 mm off the board. Screws face forward, wire openings face up.
- [ ] **RP2040.** Lay it flat in front of the card, its GP0-GP8 edge against the S row. Lay a 9-pin header strip across so each pin touches one S pin and one GP pad, and solder both ends. One wire from the RP2040's GND pad to D1. Leave its 5V and 3V3 pads empty.
- [ ] **Beep test, before any power.** Meter on beep. V to G: no beep. Each GP pad to its S pin: beep (all nine). Neighbouring S pins: no beep. RP2040 GND to G: beep.

<p><a href="../media/photos/4-electronics/01_header-card-on-rp2040.jpg"><img src="../media/photos/4-electronics/thumbs/01_header-card-on-rp2040.jpg" alt="The finished header card with the RP2040 bridged onto it" width="150"></a> <a href="../media/photos/4-electronics/04_header-card-side.jpg"><img src="../media/photos/4-electronics/thumbs/04_header-card-side.jpg" alt="The card from the side, the long pins pointing back" width="150"></a> <a href="../media/photos/4-electronics/02_controller-bay-dry-fit.jpg"><img src="../media/photos/4-electronics/thumbs/02_controller-bay-dry-fit.jpg" alt="The card and RP2040 dry-fitted in the printed bay" width="150"></a></p>

*Mine: the finished card, the pins from the side, and the card dry-fitted in the electronics bay.*

**Make it fit the bay.** The card stands upright in two slotted posts in the printed electronics bay, about 38.5 mm long and 13 mm tall. Keep it to 15 x 5 holes and the parts inside the drawing's outline. The bay has some margin, so a card a little up, down or to one side still fits. Push it into the bay once now to check.

<img src="../site/build/img/electronics/bay-2-posts.svg" alt="The card standing in the bay's two slotted posts, terminal at the front, pins facing back" width="420">

## 2. Power

Test before you connect anything. A wrong sign here can kill the servos or the board.

<img src="img/adapter.svg" alt="Adapter plugged into a panel jack with three lugs: centre pin plus, sleeve minus, switch lug unused; multimeter on centre and sleeve reads 5.0 volts" width="600">

- [ ] **Check the adapter.** Meter on DC volts. Red probe inside the plug (the centre), black on the outside. It should read 5.0-5.2 V. A minus sign means the centre is negative: don't use that adapter.
- [ ] **Find the jack's centre lug.** The jack has three lugs. Nothing plugged in, meter on beep: one probe on the metal pin inside the jack, touch each lug. The one that beeps is the centre (+). Mark it red.
- [ ] **Find the sleeve.** Plug the adapter in, meter on DC volts, red on the centre lug, black on each other lug. The one reading 5.0 V is the sleeve (−). The one reading about 0 is the switch lug: leave it empty.
- [ ] **Solder the power pair.** Jack − to the black wire. Jack + to the switch, and the switch to the red wire. Heat-shrink every joint.
- [ ] **Test the pair.** Switch on: red to black reads +5 V. Switch off: 0 V.
- [ ] **Into the card.** Red into the KF301's + (C12), black into − (C14). Switch on and measure a V pin to a G pin: +5 V. Switch off.
- [ ] **The USB lead.** Cut a USB-A-to-C data cable, keeping about 70 cm on the USB-C end. Solder its wires to the USB-C board by the names printed on the board: red to VBUS, black to GND, green to D+, white to D−. Heat-shrink each one.
- [ ] **Test the USB lead.** Laptop into the USB-C board, the cable's USB-C end into the hub. The hub's light comes on.

<img src="img/hublead.svg" alt="Hub lead: a cut USB-A to C cable's four wires soldered to the USB-C board's VBUS, D minus, D plus and GND pads; its USB-C plug goes into the hub" width="600">

Use a data cable, not a charge-only one: a charge-only cable has 2 wires inside, not 4.

## 3. Sound

<img src="img/audio.svg" alt="Audio: sound card green jack, AUX cable's tip, sleeve and ring to the PAM8403 L, GND and R inputs, 5 volt power on top, speaker on L plus and L minus" width="600">

- [ ] **Cut the AUX cable** to 50-60 cm and strip the cut end.
- [ ] **Find which wire is which.** Meter on beep, one probe on the plug: the tip is left (L), the ring is right (R), the sleeve is ground. Don't trust the colours; on mine, red was the tip and white the ring.
- [ ] **AUX to the amp.** Solder tip to the PAM8403's L input, sleeve to its GND, ring to R.
- [ ] **Speaker to the amp.** Two wires from the speaker to L OUT + and L OUT −. Never connect a speaker wire to ground. R OUT stays empty.
- [ ] **Amp power.** A red and black pair on the amp's + and −. On the desk, screw it into the KF301 with the adapter's pair; in the robot it goes to the ends of the V and G buses.
- [ ] **Beep test.** Nothing on the amp's input may beep to its +.
- [ ] **Mic.** Into the sound card's pink jack. The sound card wants a 3-pole plug: use the Y splitter from the BOM, or swap the mic's plug for a 3-pole one. Push it fully in; a half-in plug records silence.

<p><a href="../media/photos/4-electronics/08_amp-wired.jpg"><img src="../media/photos/4-electronics/thumbs/08_amp-wired.jpg" alt="The PAM8403 with its power and speaker leads soldered on" width="150"></a> <a href="../media/photos/1-parts/09_speaker-back.jpg"><img src="../media/photos/1-parts/thumbs/09_speaker-back.jpg" alt="The 2-inch speaker from the back, its solder tabs" width="150"></a></p>

The amp hisses with nothing plugged into its input. That's normal; it stops once the AUX cable is in.

## 4. Test everything together

Everything on the desk, connected the way it will be in the robot. Commands run in `5-software/` ([software](../5-software/README.md)).

<img src="img/bench.svg" alt="Bench test: adapter to the card's terminal, laptop USB to the RP2040, one servo on column 1" width="600">

- [ ] **Flash the RP2040.** MicroPython, then the firmware, as in [Flash the RP2040](../5-software/README.md#flash-the-rp2040-step-13).
- [ ] **Plug in the USB side.** Camera, sound card and RP2040 into the hub; the hub into the USB lead; the USB-C board into the laptop.
- [ ] **The laptop sees it all.** `uv run tools/bench.py --find` prints the RP2040's port. The camera and a "USB Audio Device" show up.
- [ ] **One servo.** Plug a servo into column 1: brown on G, red on V, orange on S. Adapter in, switch on. `uv run tools/bench.py --sweep 0`: it swings about ±27° and holds.
- [ ] **All nine.** Plug in every servo. `uv run tools/bench.py --home` centres them all. Mark each servo's top spline tooth with a pen.
- [ ] **Sound.** Play some speech: it comes out of the speaker. Record a few seconds: the mic picks you up.
- [ ] **Unplug.** Switch off and unplug the adapter first, then the USB.

Plug the adapter in last and unplug it first. All boxes ticked? Now go to the [assembly](../4-assembly/ASSEMBLY.md).

## Reference

### Pin map

| Header column | RP2040 pin | Servo | Where |
| --- | --- | --- | --- |
| 1 (farthest from the KF301) | GP0 | head arm | body |
| 2-6 | GP1-GP5 | head arms | body |
| 7 | GP6 | body yaw | foot (its whole lead comes up) |
| 8 | GP7 | right antenna | head, 300 mm extension |
| 9 | GP8 | left antenna | head, 300 mm extension |

Plug every servo with **brown = G, red = V (middle), orange = S**. Which head servo sits on which column doesn't matter: `calibration.json`'s `channel_of` maps it, and the drive test finds it.

### Power

| | Current |
| --- | --- |
| At rest | 1-2 A |
| Everyday motion | bursts of 4.5-5 A |
| All nine servos starting at once | 8-10 A |

I run it on a 5 V 5 A adapter. The firmware starts the servos 150 ms apart so the power-on surge doesn't add up.

### Rules learned the hard way

1. **Change wires only with everything unplugged.** A wire touching 5 V during a swap overheated my first sound card.
2. **No second ground wire** between two boards that are both on USB: it makes a ground loop (buzz, and the sound card resets).
3. **Use a USB data cable** for the hub lead.
4. **Unplug 5 V, then replug USB**, if the RP2040 stops answering. It has no power LED, so "no lights" means nothing.
5. **Never join the RP2040's 5V pad to the V row.** The adapter's 5 V and the laptop's 5 V must never meet.

### Known issue

A faint buzz from the speaker while the head servos hold a pose: the amplifier shares the servo 5 V rail. Quieter in the rest pose. Fixes to try: power the amp from the hub's free USB port, add a 1000 µF capacitor across the servo rail, or use a ground-loop isolator on the AUX line.

### How we got here

- **No computer in the robot.** A Raspberry Pi, then an ESP32 with a battery and Wi-Fi, were dropped for one USB-C cable to the laptop, as Pollen's Lite does.
- **RP2040-Zero** over an ESP32-S3-Zero or a PCA9685 board: only the 9 signal wires go to the controller, and it has 16 hardware PWM channels.
- **The power split.** Two supplies and one ground wire; the capacitor and fuse dropped, the switch kept.
- **The header card**, because 3-row right-angle servo headers aren't sold in India.
- **15 holes, terminal in front, header-strip bridge.** The first 19-hole layout hit the bay's wall. The RP2040 GND wire was missing from the first build and added.
- **5 A instead of 10 A**, so the firmware starts the servos 150 ms apart.
- **The hub's USB-C input**: fed by a cut USB-A-to-C data cable instead of a PH2.0 lead.
- **The first desk test**: the AUX colours, the overheated sound card, and the ground loop from an extra ground wire (removed). Rules 1 and 2 above.
- **Mic plug and sound card**: the splitter was swapped for a 3-pole plug; the first sound card was replaced.
- **The buzz** traced to the amp sharing the servo rail: see Known issue.

There's also an older [electronics web page](../site/build/electronics.html) with more drawings; it's optional and may be out of date.
