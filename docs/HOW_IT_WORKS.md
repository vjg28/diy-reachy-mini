# How it works

A quick tour of the robot before you order anything: what each part is called, where it sits and what it does. Once you understand how the robot works, the [bill of materials](../1-parts/BOM.md) is much easier to follow.

**The short version:** there is no computer inside the robot. Your laptop is its brain. It does the thinking, seeing and talking, and sends moves down one USB cable. The robot itself is nine small motors, a camera, a mic and a speaker in a 3D-printed body.

## 1. The hardware

The robot has four parts, stacked: **head**, **neck**, **body** and **foot**. The outer shells (the white head, the green body) are Pollen's design. The body shell is printed as it is; the head shell has a few changes. Everything inside is designed from scratch, around motors and boards you can buy online in India.

<p align="center"><img src="how_it_works/inside.svg" alt="Diagram of the robot. Head: camera in the right eye, USB hub, sound card, mic, two antenna servos. Neck: six rods with ball joints. Body: the speaker, the RP2040 and header card, the amplifier and six head servos with crank arms. Foot: the body servo, the bearing, the USB-C socket, the DC jack and the switch." width="100%"></p>

**The neck is the clever part.** Six servos sit in the body in a ring. Each one swings a short arm, and each arm pushes a rod up to the head. Moving all six together tilts, turns, raises and lowers the head. This is called a Stewart platform, and it is how Pollen's Reachy Mini moves its head too.

<p align="center"><a href="../media/photos/6-assembly-drive/02_deck-six-servos.jpg"><img src="../media/photos/6-assembly-drive/thumbs/02_deck-six-servos.jpg" alt="Six servos on the deck in the body" height="240"></a> <a href="../media/photos/6-assembly-drive/07_six-rods-upright.jpg"><img src="../media/photos/6-assembly-drive/thumbs/07_six-rods-upright.jpg" alt="Six rods standing up from the arms" height="240"></a> <a href="../media/photos/6-assembly-drive/12_stewart-platform.jpg"><img src="../media/photos/6-assembly-drive/thumbs/12_stewart-platform.jpg" alt="The finished Stewart platform holding the head base" height="240"></a></p>

<p align="center"><sub>Six servos in the body → six rods → the head on top.</sub></p>

**The body turns on a bearing.** A seventh servo in the foot turns the whole body left and right. A large ball bearing carries the weight, so the servo only has to turn it.

**The antennas** are two more servos in the back of the head. That makes **nine servos** in all, all the same small, affordable model.

Every part, with a link to buy it, is in the [BOM](../1-parts/BOM.md).

## 2. The electronics

Every board is bought ready-made. The only soldering is one small **header card** that the servos plug into, with the RP2040 on it.

<p align="center"><img src="how_it_works/electronics.svg" alt="Wiring diagram. The laptop's USB cable goes into the foot and up the middle to the USB hub in the head. The hub feeds the camera, the sound card and, back down the neck, the RP2040 in the body. The 5 V adapter goes into the foot and up the middle to the header card, which powers the nine servos and the amplifier. The sound card's AUX cable runs down the neck to the amplifier in the body, which drives the speaker." width="100%"></p>

- **Laptop USB** powers the hub, camera, sound card and RP2040.
- **A 5 V adapter** powers the servos and the amplifier. Servos need more current than a laptop can give.
- **Sound** goes from the sound card in the head, down the neck on a thin AUX cable, to the amplifier and speaker in the body.

<p align="center"><a href="../media/photos/4-electronics/01_header-card-on-rp2040.jpg"><img src="how_it_works/photos/header-card.jpg" alt="The header card with the RP2040 on it" height="240"></a> <a href="../media/photos/6-assembly-drive/03_deck-wired.jpg"><img src="../media/photos/6-assembly-drive/thumbs/03_deck-wired.jpg" alt="All servo leads plugged into the header card in the body" height="240"></a> <a href="../media/photos/4-electronics/07_usb-hub-wired.jpg"><img src="../media/photos/4-electronics/thumbs/07_usb-hub-wired.jpg" alt="The USB hub with the camera and sound card plugged in" height="240"></a></p>

<p align="center"><sub>The header card, every servo plugged in, and the hub with the camera and sound card.</sub></p>

The full wiring, pin by pin, is in [WIRING.md](../3-electronics/WIRING.md).

## 3. The software

Everything runs on your laptop, in the app. The robot itself only runs a short program on the RP2040 that takes servo positions over USB and moves the servos.

<p align="center"><img src="how_it_works/software.svg" alt="How the software works, a work in progress. The camera feeds face tracking and AI mode. The mic goes through speech to text into AI mode. AI mode picks moves and speaks through the voice to the speaker. Moves go over USB to the RP2040, which drives the servos." width="100%"></p>

- **The camera** feeds two things: face tracking, which turns the head to follow you, and the AI, which looks at what's in front of it.
- **The mic** goes through speech to text, so the AI gets what you said.
- **The AI** decides what to say and what to do. It talks back through the speaker and picks a move: an emotion, a dance, a nod.
- **Moves** become servo positions and go down the USB cable to the RP2040.

Because the robot only moves its servos, development is extremely fast: you can do all your testing on the laptop, even when the robot isn't connected (`reachy --sim`).

The software still changes every day, so this part will grow as it settles. For now: [5-software](../5-software/README.md).

## 4. Why it's built this way

| Choice | Why | What it costs you |
| --- | --- | --- |
| Your laptop is the brain | no Raspberry Pi to buy or set up, and a laptop is far faster | the robot needs the laptop next to it, on a USB cable |
| Small hobby servos instead of Dynamixels | about ₹126 each instead of several thousand | no position feedback: you [calibrate](../5-software/SETUP.md) them once, and a stuck servo goes unnoticed (rare here) |
| Ready-made boards, no PCB | everything comes from online shops, and the only soldering is one small card | a few more wires inside |
| An off-the-shelf ball bearing | a few hundred rupees, against ₹6,000+ for the thin bearing in Pollen's design | none that we found |
| Your own neck rods | M3 rods and ball links cut to length | they won't be exactly 85 mm like Pollen's, so you measure them and the software adjusts |

**Next:** [order the parts](../1-parts/BOM.md).
