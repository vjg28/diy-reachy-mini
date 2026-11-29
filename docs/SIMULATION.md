# Simulation and rod length

<p align="center"><img src="../media/sim/rods_85_vs_105.gif" alt="The same head motion on Pollen's 85 mm rods (left) and this build's 105 mm rods (right)" width="100%"></p>

<p align="center"><sub>The same head motion on Pollen's 85 mm rods (left) and my 105 mm rods (right).</sub></p>

## The idea in one minute

The head sits on six rods. Six servos in the body each turn a small arm, and each arm pushes a rod up to the head. Move the six arms together and the head nods, tilts, turns and lifts.

To do that, the software has to know **how long your rods are**. Pollen's are 85 mm. Mine came out 105 mm, because the shop cut them long. Yours can be anything: the rod length is just a setting.

## What to do

1. Measure each rod from **ball centre to ball centre**. Get all six within about 0.5 mm of each other.
2. Write the number in `5-software/calibration.json`, like `"rod_mm": 105.0`.
3. Restart the app. Every move follows it.

> [!WARNING]
> The default is 105 mm. If your rods are 85 mm and you don't change it, the software thinks the head is 22 mm higher than it really is, and the head can bump into the body. Always set `rod_mm`.

## What longer rods change

<p align="center"><img src="../media/sim/side_view_85_vs_105.png" alt="Side view of the legs at rest, 85 mm against 105 mm" width="70%"></p>

| | Pollen's 85 mm | My 105 mm |
| --- | :---: | :---: |
| Head height at rest | 150 mm | 172 mm |
| Gap between head and body | 7 mm | 18 mm |
| How far it can nod before touching | -5° to +10° | -28° to +27° |
| How far it can tilt | ±11° | ±33° |
| How far it can turn | ±8° | ±32° |

**Longer rods lift the head out of the body, so it has much more room to move.** The servos work just as hard for nods and tilts, and turns need a little less travel.

<p align="center"><img src="../media/sim/pitch_roll_map.png" alt="Where the head can reach when nodding and tilting together, 85 mm against 105 mm" width="90%"></p>

<p align="center"><sub>The dark area is where the head can nod and tilt at the same time without lifting. The 105 mm head reaches about 15 times more.</sub></p>

## If the setting is wrong

<video src="../media/sim/wrong_rod_setting.mp4" poster="../media/sim/wrong_rod_setting_poster.jpg" controls width="100%"></video>

<sub>Left: what the software thinks (85 mm). Right: the real 105 mm robot. [Open the video](../media/sim/wrong_rod_setting.mp4).</sub>

- **Turns come out the wrong size.** Nods and tilts stay almost right, but a 30° turn can become 40° or 22°.
- **The head is at the wrong height.** Too high is harmless. Too low is the risky one: the software thinks there's room when there isn't.

## Check your own rods

With [uv](https://docs.astral.sh/uv/) installed, run this from the repo root with your rod length:

```bash
cd tools/sim_study
uv run --no-project --python 3.12 --with numpy --with scipy --with matplotlib --with trimesh \
  --with pillow --with mujoco python study.py --rod 98.5
```

In about 30 seconds it shows your rest height, how far your head can move, and what goes wrong if the setting is off.

## How it was checked

Everything here comes from the robot's own code and 3D model, so it's the same maths that drives the real robot. The software keeps Pollen's interface, so Pollen's recorded emotions and dances load unchanged.

Every table, the full 75-125 mm sweep, the method and the open issues: [Simulation and rod length: every number](SIMULATION_DETAILS.md).
