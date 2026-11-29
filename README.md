<!-- Values wrapped in var markers come from project.json: edit them there, then run
     `python3 tools/sync_vars.py`. The banner is made by tools/readme_art/.
     Keep each paragraph on one line: a line that starts with a var marker breaks the paragraph. -->

<p align="center">
  <img src="media/readme/banner.png" alt="Build your own Reachy Mini. Redesigned around generic parts you can buy in India and around the world, and made as affordable as possible. No custom PCBs or electronics, no kit to buy. Order parts, 3D print, assemble." width="100%">
</p>

**This is a DIY [Reachy Mini](https://pollen-robotics.com/reachy-mini/), built from generic parts you can buy in India and around the world.** Affordable motors and sensors, no custom PCBs or electronics, and no kit to buy. Just order the parts, 3D print the body and put it together.

**What it is: a desktop AI companion.** It talks with you, tracks your face, plays emotions, dances and goes to sleep when you're done. Drive it from the app on your laptop, or build your own robot harness, apps and more.

Reachy Mini comes from [Pollen Robotics](https://www.pollen-robotics.com/) × [Hugging Face](https://huggingface.co/) ([website](https://pollen-robotics.com/reachy-mini/) · [GitHub](https://github.com/pollen-robotics/reachy_mini)), who open-sourced its design and software so anyone can learn from it, hack on it and make their own. Their hardware kits start from $399 (\~₹55,000 in India). Recreating their kit and PCBs yourself, as some alternatives do, costs significantly more, often more than the kit itself. **I redesigned it completely around generic parts available in India, so the whole robot comes to <!--var:cost_inr-->\~₹8,800<!--/var--> (<!--var:cost_usd-->\~$93<!--/var-->).**

> [!WARNING]
> **🚧 Work in progress. Expect daily updates.**
>
> - The build is still being improved to make assembly easier, and some hand fixes (with a cutter or soldering iron) aren't in the 3D STL files yet.
> - The software still needs work, especially the AI mode.

<table>
  <tr>
    <td width="33%"><img src="media/gif/emotions.gif" alt="The robot playing an emotion with its head and antennas" width="100%"></td>
    <td width="33%"><img src="media/gif/face-tracking.gif" alt="The robot turning its head to keep facing the camera as it moves around" width="100%"></td>
    <td width="33%"><img src="media/gif/sleep-wake.gif" alt="The robot waking up: its antennas spring up and it looks ahead" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><b>Plays many emotions</b></td>
    <td align="center"><b>Tracks your face</b></td>
    <td align="center"><b>Wakes up from sleep</b></td>
  </tr>
</table>

<p align="center"><b><!--var:cost_inr-->~₹8,800<!--/var--> (<!--var:cost_usd-->~$93<!--/var-->)</b> &nbsp;·&nbsp; <b>Open source</b> &nbsp;·&nbsp; <b>Experiment</b> with it however you like &nbsp;·&nbsp; <a href="site/index.html"><b>Interactive guide ↗</b></a></p>

## How it works

**The robot has no computer of its own.** It plugs into your laptop with one USB cable: the laptop does the thinking, and the robot moves, sees, hears and speaks.

### Hardware

Six servos in the body push six rods that tilt and turn the head. A seventh in the foot turns the whole body on a bearing, and two more move the antennas.

<p align="center"><img src="docs/how_it_works/inside.svg" alt="What sits where. Head: camera, USB hub, sound card, mic, two antenna servos. Neck: six rods. Body: speaker, the RP2040 and header card, the amplifier, six head servos. Foot: the body servo, the bearing, the USB-C socket, the DC jack and the switch." width="90%"></p>

### Electronics

No custom circuit board. One USB cable from your laptop runs the camera, the sound and a small RP2040 board that drives the servos. A 5 V adapter powers the servos and the amplifier.

<p align="center"><img src="docs/how_it_works/electronics.svg" alt="How the electronics connect: laptop USB up to the hub in the head (camera, sound card, RP2040); the 5 V adapter up to the header card in the body (servos, amplifier); the sound card's AUX cable down the neck to the amplifier and speaker." width="90%"></p>

### Software

Everything runs on your laptop, in the app: emotions, dances, face tracking and an AI mode that listens, looks and talks back. The camera feeds both face tracking and the AI, so the AI can see who it's talking to. This makes development on the robot extremely fast, and you can do all your testing on the laptop even when the robot isn't connected.

<p align="center"><img src="docs/how_it_works/software.svg" alt="How the software works, a work in progress. Pick a mode: in auto mode the robot listens, looks and decides; in manual you tap a move, type words or switch the camera or mic on. Either one picks moves and what to say. Moves go over USB to the RP2040, which drives the servos; the voice goes to the speaker." width="90%"></p>

It's also a great playground for building your own robot harness: the code that decides when to look, listen, speak and move. Getting that right for a fully autonomous AI mode is hard and full of small nuances. And I believe there is a lot to be learnt in the process.

More detail, and why it's built this way: [How it works →](docs/HOW_IT_WORKS.md)

## Build it in five steps

<table>
  <tr>
    <td align="center" width="20%"><a href="1-parts/BOM.md"><img src="media/readme/step1.jpg" alt="An MG90S servo" width="100%"></a></td>
    <td align="center" width="20%"><a href="2-print/README.md"><img src="media/readme/step2.jpg" alt="All the printed parts" width="100%"></a></td>
    <td align="center" width="20%"><a href="3-electronics/WIRING.md"><img src="media/readme/step3.jpg" alt="The soldered header card on the RP2040" width="100%"></a></td>
    <td align="center" width="20%"><a href="4-assembly/ASSEMBLY.md"><img src="media/readme/step4.jpg" alt="The Stewart platform assembled" width="100%"></a></td>
    <td align="center" width="20%"><a href="5-software/SETUP.md"><img src="media/readme/step5.jpg" alt="The finished robot with its app" width="100%"></a></td>
  </tr>
  <tr>
    <td align="center"><b>1 · <a href="1-parts/BOM.md">Get the parts</a></b></td>
    <td align="center"><b>2 · <a href="2-print/README.md">Print</a></b></td>
    <td align="center"><b>3 · <a href="3-electronics/WIRING.md">Solder &amp; test</a></b></td>
    <td align="center"><b>4 · <a href="4-assembly/ASSEMBLY.md">Assemble</a></b></td>
    <td align="center"><b>5 · <a href="5-software/SETUP.md">Set up &amp; run</a></b></td>
  </tr>
</table>

1. **Get the parts.** Every part, screws included, with real prices and online Indian shops: [BOM](1-parts/BOM.md).
2. **Print.** The most affordable finish is one spool of PLA+, plus primer and spray paint. If you'd rather spend more, print in coloured filament: the plates work both ways. [Print guide](2-print/README.md) · [colour ideas](2-print/COLOURWAYS.md).
3. **Solder and test the electronics.** One small header card, the power and the sound, then everything tested together on the desk before you build anything ([electronics](3-electronics/WIRING.md)).
4. **Assemble.** Base → drive → head → close up ([assembly](4-assembly/ASSEMBLY.md)).
5. **Set up and run.** Install the app, flash the board, measure your rods, level the arms and set home ([set up and first run](5-software/SETUP.md)).

**You need:** a 220 × 220 mm FDM printer, a soldering iron, a multimeter, small screwdrivers and a laptop.

> [!TIP]
> **Your build doesn't have to match mine exactly.** Generic parts vary: the six rods that lift the head may come out a different length, or a servo may sit a few degrees off. That's fine. You measure them once, write the numbers in a settings file, and the software adapts. See [set up and first run](5-software/SETUP.md) and [why the rod length matters](docs/SIMULATION.md).

## How it was built

<table>
  <tr>
    <td width="33%"><img src="media/readme/made1_cad.jpg" alt="The CAD model, with the new parts inside Pollen's shells" width="100%"></td>
    <td width="33%"><img src="media/readme/made2_sim.jpg" alt="The robot in the MuJoCo simulation" width="100%"></td>
    <td width="33%"><img src="media/readme/made3_real.jpg" alt="The real Stewart platform" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><b>Designed in code</b><br><sub>every new part is Python CAD</sub></td>
    <td align="center"><b>Tested in simulation</b><br><sub>fit, torque and motion</sub></td>
    <td align="center"><b>Then printed and built</b><br><sub>and fixed where reality disagreed</sub></td>
  </tr>
</table>

I designed the new parts with Claude Code and [text-to-cad](https://github.com/earthtojake/text-to-cad), checked them against Pollen's shells in simulation, then printed and built it. The short version, with pictures: [How it was made](docs/HOW_IT_WAS_MADE.md).

## Contribute

I would love for you to build one and make it your own. Share your build, your colours, your rod length and whatever you got it to do.

Found a problem? Open an issue with what you saw, a photo and which step you were on. Better docs, better parts, better software: pull requests are very welcome.

How to help, and how to send a change: [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits and licence

This build is based on [Reachy Mini](https://github.com/pollen-robotics/reachy_mini) by [Pollen Robotics](https://www.pollen-robotics.com/) and [Hugging Face](https://huggingface.co/). They open-sourced the design, the shells and the software, and every printed part here derives from theirs. This is a hobby build, not affiliated with Pollen Robotics or Hugging Face.

The new parts were designed with Claude Code and [text-to-cad](https://github.com/earthtojake/text-to-cad), open-sourced by Jake Fitzgerald.

From the bottom of my heart, thank you to Pollen Robotics, Hugging Face and Jake Fitzgerald for open-sourcing your work. This build wouldn't exist without it.

Hardware **CC BY-NC-SA 4.0** (every printed part derives from Pollen's), software **Apache-2.0**. See [LICENSE.md](LICENSE.md).
