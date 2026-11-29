# Simulation and rod length: every number

The short, readable version is [SIMULATION.md](SIMULATION.md). This page keeps every table, the method and the open issues.

![The same head motion on 85 mm and 105 mm rods](../media/sim/rods_85_vs_105.gif)

## The short version

The head sits on a **Stewart platform**: six MG90S servos on a deck inside the body each turn a 40 mm arm, and a threaded rod joins each arm's ball to a ball under the head. Turn the six arms together and the head tilts, turns, nods and lifts. The software works out the six arm angles for every head pose, and to do that it needs to know **how long the rods are**.

Pollen's rods are 85 mm. Ours came out **105 mm** (a shop cut them; they could only be lengthened, not shortened), and yours will be whatever you end up with. That's fine: the rod length is a setting.

**What to do:**

1. Measure each rod **ball centre to ball centre**. Get all six to within about 0.5 mm of each other (half a turn of the ball end on an M3 rod is 0.25 mm).
2. Put the number in `5-software/calibration.json`: `"rod_mm": 105.0`.
3. Restart the app. Every pose, the collision check and Pollen's recorded moves follow it.

> **The default is 105 mm** (this build). If you built Pollen's 85 mm rods and leave it, your head really sits about 22.6 mm *lower* than the software thinks, and the collision check believes there is more room than there is. Set `rod_mm`.

**What longer rods change**, at a glance (numbers from the study below):

| | Pollen's 85 mm | Our 105 mm |
| --- | ---: | ---: |
| Head height at rest (table to head origin) | 149.6 mm | 172.1 mm (+22.6) |
| Head-to-body gap at rest (full CAD shells) | 7.2 mm | 18.4 mm |
| Pitch / roll / yaw before the shells meet, at rest height | -5 to +10° / ±11° / ±8° | -28 to +27° / ±33° / ±32° |
| Arm turn for 1° of head yaw | 0.42° | 0.32° |

Longer rods lift the head out of the body's top opening, which gives it room to move. The tilts cost the servos the same; turns need less servo travel.

---

## Contents

- [How the kinematics got into our software](#how-the-kinematics-got-into-our-software)
- [What changed for MG90S hobby servos](#what-changed-for-mg90s-hobby-servos)
- [How it was checked](#how-it-was-checked)
- [The study: 85 mm against 105 mm](#the-study-85-mm-against-105-mm)
- [A wrong rod setting](#a-wrong-rod-setting)
- [The sweep, 75 to 125 mm](#the-sweep-75-to-125-mm)
- [Run the study for your rods](#run-the-study-for-your-rods)
- [Findings and open issues](#findings-and-open-issues)
- [The MuJoCo physics model](#the-mujoco-physics-model)

---

## How the kinematics got into our software

**Pollen's geometry, our solver, Pollen's interface.**

- **At design time.** Pollen publishes its robot as a MuJoCo model (MJCF) and meshes, not CAD. `cad/src/lib/stewart.py` reads the six legs out of that MJCF at its home pose (every joint 0): each servo shaft's anchor and axis, the arm ball (`passive_1..6`), the head balls (the `closing_*` sites) and each rod's length. With option A's 40 mm arms kept on Pollen's layout (a 16 mm crank reaches only 34 % of expressive poses, so 40 mm stays and Pollen's kinematics work unchanged), Pollen's SDK inverse kinematics apply as they are. That module also does the statics (rod forces, servo torque, `torque_report.py`) and drives the MuJoCo check in `cad/src/sim_run.py`.
- **On the robot.** The robot's own package, `5-software/src/reachy/`, needs none of the CAD tooling, so [`kinematics.py`](../5-software/src/reachy/kinematics.py) carries the geometry as constants: `ANCHORS`, `AXES`, `TIPS0` (arm balls with the arms level) and `HEAD_POINTS` (head balls in the head's frame), copied from the MJCF's home pose to 0.01 mm. It keeps the **interface of Pollen's `reachy_mini` SDK**: `create_head_pose(x, y, z, roll, pitch, yaw)` gives a 4x4 pose *relative to the neutral pose* (identity = head straight at rest height, arms level), roll/pitch/yaw applied as Rz·Ry·Rx, positive pitch nods down, positive yaw turns left; `ReachyMini.goto_target(head=..., antennas=..., body_yaw=...)` has Pollen's arguments. Pollen's recorded emotions and dances, which are stored as those 4x4 poses, therefore load unchanged.
- **The IK is closed form**, one arm at a time (`kinematics.ik`). An arm's ball moves on a circle of radius 40 mm about the servo shaft: `tip(q) = centre + r0·cos q + w·sin q`. The rod is rigid, so `|head_ball - tip(q)| = rod`, which expands to `a·cos q + b·sin q = c` with `a = 2 d·r0`, `b = 2 d·w`, `c = rod² - |d|² - r²` and `d = centre - head_ball`. If `|c| > √(a²+b²)` the arm can't reach; otherwise `q = atan2(b, a) ± acos(c / √(a²+b²))`, and of the two the one nearer level is taken, then checked against the CAD joint limits. Body yaw is handled by rotating the head's balls into the turning body's frame.
- **The FK is numeric** (`kinematics.fk`): Newton's method on the six rod-length equations, with a finite-difference Jacobian, from the neutral pose (or a guess). It is used to know where the head *is* from the servo angles: at start-up from the board's pulses, and in this study for "what does a wrong setting really do".
- **Rod length becomes a setting.** Until then the 105 mm was built in. `DEFAULT_ROD_MM`, `neutral_head_z(rod_mm)` and `set_rod_length(rod_mm)` now recompute the rest height (`NEUTRAL_Z`) and the six rod lengths (`RODS`); `calibration.py` reads `rod_mm` from `calibration.json` and applies it; `collision.py` reads the height live; the move-plan cache key in `moves.py` includes the rod length. Test: `5-software/tests/test_rod_length.py`.

Why the rest height rises by more than the 20 mm added: the rods lean. At rest each rod spans a fixed 43.6 mm sideways (arm ball to head ball, seen from above), so the height is `76.63 + √(rod² - 43.6²)`: 149.57 mm for 85 mm rods, 172.13 mm for 105 mm (+22.56). The rods stand up straighter as they get longer (30.9° from vertical at 85 mm, 24.6° at 105 mm).

## What changed for MG90S hobby servos

Pollen's head runs on Dynamixel smart servos; ours on MG90S hobby servos, which take a pulse and report nothing. What that changed ([`calibration.py`](../5-software/src/reachy/calibration.py), [`robot.py`](../5-software/src/reachy/robot.py), [`hardware.py`](../5-software/src/reachy/hardware.py)):

- **Zero is set by eye.** "Joint 0" means the arm is level, as in the CAD. `home_us_by_gp` holds the pulse that levels each arm, set with the arms on the robot (live: 1499, 1509, 1424, 1584, 1461, 1551 µs).
- **Angles to pulses.** `pulse = home - lower_sign · (angle in the "tip up" sense) · 11.1 µs/deg` (MG90S: about 2000 µs over 180°), clamped to 600-2400 µs. `lower_tip_sign_by_gp` records, per channel, whether more microseconds lower the arm's tip (the arms are mirrored in pairs).
- **Channel map.** The bench labels run the other way round from the CAD: GP n drives CAD arm `stewart_(6-n)`. That is `channel_of` in `calibration.json`, so nothing was rewired. GP6 is the body's yaw servo, GP7/GP8 the antennas.
- **No feedback.** The "present position" is the last command (`get_current_head_pose`). Because nothing tells the software that the head touched the body, every pose is checked against the shells *before* it is sent (`collision.py`), and a pose that would come too close is lifted or refused.
- **Limits the software owns.** Each arm at most ±45° from level (`Limits.joint`), head within pitch ±30°, roll ±25°, yaw ±40° of the body, z ±20 mm.
- **Motion.** The RP2040 in the body holds nine pulses at 50 Hz (`T us0 .. us8` lines over USB; it holds the last pose after 0.5 s of silence). The laptop's control loop eases towards each target with a speed cap (3000 µs/s, \~270°/s) and acceleration cap, and slows the six head servos *together* when one would exceed the cap, so the head keeps its shape on the way.

## How it was checked

- **Unit tests** ([`test_kinematics.py`](../5-software/tests/test_kinematics.py), [`test_rod_length.py`](../5-software/tests/test_rod_length.py)): IK then FK returns the pose to 1e-6 for lifts, tilts, turns, a combined pose and a turned body; every rod keeps its length; level arms give exactly the calibrated home pulses; pulses convert back to angles; nodding down lowers the front arms (checked on the robot); turning body and head together leaves the arms level; an unreachable pose is reported; at 85 mm the rest height is Pollen's 149.57 mm, at 105 mm 172.13 (+22.56), for 85/98/105/112 mm the IK and FK still close. Run them: `cd 5-software && uv run --all-extras pytest` (the two files: 30 tests, all passing).
- **On the robot, through its camera**: pitch, roll, head yaw and lift went the right way; the body's yaw was reversed (`yaw_sign: -1`).
- **Collision guard.** The first sleep pose touched the rim, so `collision.py` was added: Pollen's head and body shells as point clouds (`shells.npz`), the gap computed for every pose before it is sent. The real robot sat lower than the model said (it touched at z -6 / pitch 10, where the model gave 17 mm), so a measured allowance (`clearance_offset_mm`, 17 then 12 mm) is subtracted, with a 3 mm margin on top. See [Findings](#findings-and-open-issues) for what this study found about the clouds.
- **Move-plan cache.** Pollen's 104 recorded moves are retargeted once (scaled, the body takes the big turns, every frame checked and lifted clear of the body, then smoothed) and cached in `data/hf/plans/`. The cache key holds every number that changes the result, rod length included, so changing `rod_mm` re-plans everything on the next play.
- **The MuJoCo physics check** of option A with Pollen's 85 mm rods (see [below](#the-mujoco-physics-model)): the loops stay closed, the head lands within about 1 mm and 1° of the IK's pose, the MG90S at most 41 % of stall.

---

## The study: 85 mm against 105 mm

Everything here is computed from the robot's own code (`5-software/src/reachy`) and model (`media/robot_a.glb`) by [`tools/sim_study/`](../tools/sim_study/README.md); the raw numbers are in [`media/sim/study.json`](../media/sim/study.json).

**Reachable** means: the IK solves the pose inside the CAD joint limits, every arm stays within ±45°, and the head and body shells stay at least 3 mm apart. The shells used are the **full** CAD shells (head front, head back, neck, mic top against the body top, vertex to vertex). "May lift" means the head is also allowed to rise up to 20 mm to clear the body, which is what the robot's software does.

### At rest

![Side view of the legs at rest](../media/sim/side_view_85_vs_105.png)

| At rest (arms level) | 85 mm | 105 mm |
| --- | ---: | ---: |
| Head height, table to head origin | 149.57 mm | 172.13 mm |
| Higher than Pollen's | 0 | +22.56 mm |
| Arm angles | 0° (all six level) | 0° (all six level) |
| Rod lean from vertical | 30.9° | 24.6° |
| Head-to-body gap, full shells | 7.2 mm | 18.4 mm |
| Head-to-body gap, `collision.py`'s cloud | 15.4 mm | 22.1 mm |
| Arm degrees per degree of pitch / roll / yaw | 0.73 / 0.72 / 0.42 | 0.73 / 0.72 / 0.32 |
| Arm degrees per mm of lift | 1.42 | 1.42 |

To put a 105 mm robot's head at Pollen's rest height you'd need every arm at ±41.4°: nearly the ±45° limit, with no travel left. So the longer rods are a different rest pose, not something to trim out.

![Head height and rod lean against rod length](../media/sim/neutral_height.png)

### How far the head goes

One axis at a time, the others at rest:

| Axis | 85 mm, at rest height | 85 mm, may lift 20 mm | 105 mm, at rest height | 105 mm, may lift 20 mm | Servos alone (85 / 105) |
| --- | --- | --- | --- | --- | --- |
| pitch (+ = nod down) | -5.4 to +9.8° | -25.4 to +24.8° | -28.5 to +26.9° | -45.9 to +38.2° | -60.6 to ≥70° / -66.2 to ≥70° |
| roll | ±11.2° | ±28.3° | ±32.9° | ±42.9° | ±67.8° / ±68.8° |
| yaw (head, body still) | ±8.5° | ±27.2° | ±31.8° | ≥ ±90° | ±85.8° / ≥ ±90° |
| z (lift) | -9.1 to +34.0 mm | - | -23.8 to +32.7 mm | - | -22.5 to +34.0 / -23.8 to +32.7 mm |

Every limit at rest height is the shells meeting, except z on 105 mm (the servos). The servos alone are never the limit for tilts or turns: the shells are.

Pitch and roll together:

![Pitch and roll maps for 85 and 105 mm](../media/sim/pitch_roll_map.png)

Of the pitch/roll square ±50°, the 85 mm head reaches 2 % at rest height (23 % if it may lift); the 105 mm head 30 % (63 %).

> **Why so little at 85 mm?** In the CAD, with the arms level and 85 mm rods, the bottom of the head's shell hangs inside the body's top opening with about 7 mm to spare, so any tilt over \~10° brings an edge to the rim. Our robot's software lifts the head to clear it. We have not checked how Pollen's own software handles this (its rest pose may sit higher than the arms-level pose); this study only looks at the CAD.

### Arm angles for everyday poses

Degrees from level, arms 1-6 as in the CAD (`stewart_1..6`; on this build GP5..GP0). At 11.1 µs per degree, 10° is 111 µs of pulse. "Gap" is the full-shell head-to-body gap; ✗ marks a pose closer than 3 mm (the robot would lift it).

| Pose | 85 mm: arms 1 to 6 | gap | 105 mm: arms 1 to 6 | gap |
| --- | --- | ---: | --- | ---: |
| Rest | 0, 0, 0, 0, 0, 0 | 7.2 | 0, 0, 0, 0, 0, 0 | 18.4 |
| Sleep (z -17, pitch 5) | -34.0, +31.6, -24.2, +24.2, -31.6, +34.0 | 0.0 ✗ | -32.2, +30.0, -23.4, +23.4, -30.0, +32.2 | 7.9 |
| Nod down 15° | -7.4, +3.4, +10.5, -10.5, -3.4, +7.4 | 0.6 ✗ | -7.5, +3.3, +10.6, -10.6, -3.3, +7.5 | 9.9 |
| Look up 15° | +7.9, -2.9, -11.4, +11.4, +2.9, -7.9 | 0.2 ✗ | +7.9, -3.0, -11.3, +11.3, +3.0, -7.9 | 13.1 |
| Tilt 15° | +7.6, -10.7, +2.8, +2.4, -10.8, +8.7 | 1.2 ✗ | +7.7, -10.7, +2.7, +2.5, -10.8, +8.5 | 12.1 |
| Turn 25° | +12.4, +7.3, +12.4, +7.3, +12.4, +7.3 | 0.1 ✗ | +9.5, +5.6, +9.5, +5.6, +9.5, +5.6 | 5.6 |
| Up 10 mm | +13.5, -13.5, +13.5, -13.5, +13.5, -13.5 | 12.7 | +13.7, -13.7, +13.7, -13.7, +13.7, -13.7 | 23.1 |
| Curious (z 5, pitch 10, yaw 20) | +11.7, +1.2, +21.9, -8.2, +13.9, +4.0 | 0.3 ✗ | +9.5, -0.2, +20.4, -9.5, +12.0, +2.6 | 6.3 |

![Largest arm angle per pose](../media/sim/pose_arm_angles.png)

Tilts and lifts cost the same arm travel on either rod; turns cost about a quarter less on 105 mm. The sleep pose (set by hand on the 105 mm robot) would sink into the body on 85 mm rods.

---

## A wrong rod setting

<video src="../media/sim/wrong_rod_setting.mp4" poster="../media/sim/wrong_rod_setting_poster.jpg" controls width="100%"></video>

[wrong_rod_setting.mp4](../media/sim/wrong_rod_setting.mp4): left, what the software believes (85 mm); right, the real 105 mm robot given the same servo angles, with the pose asked for as a blue ghost.

The arms are levelled at "home" whatever the rods, so at rest the head is only at a different *height*. Away from rest the same servo angles give:

**Software set to 85 mm, rods really 105 mm:**

| Asked | Got: pitch, roll, yaw; z from real rest | Angle error | Head height vs belief | Gap (shells) where it thinks the head is | Real gap |
| --- | --- | ---: | ---: | ---: | ---: |
| Rest | 0, 0, 0; 0 | 0° | +22.6 mm | 7.2 mm | 18.4 mm |
| Nod down 20° | +19.9, 0, 0; 0 | 0.1° | +22.5 mm | 0.3 mm | 7.1 mm |
| Tilt 20° | +0.1, +20.0, +0.1; 0 | 0.2° | +22.5 mm | 0.2 mm | 9.4 mm |
| Turn 30° | 0, 0, **+40.4**; -1.0 | **10.4°** | +21.6 mm | 0.3 mm | 0.2 mm |
| Up 10 mm | 0, 0, 0; +9.8 | 0° | +22.4 mm | 12.7 mm | 23.0 mm |
| Sleep (z -17, pitch 5) | +5.4, 0, 0; -17.7 | 0.4° | +21.9 mm | 0.0 mm | 7.4 mm |

**Software left at 105 mm (the default), rods really 85 mm (Pollen's):**

| Asked | Got: pitch, roll, yaw; z from real rest | Angle error | Head height vs belief | Gap (shells) where it thinks the head is | Real gap |
| --- | --- | ---: | ---: | ---: | ---: |
| Rest | 0, 0, 0; 0 | 0° | -22.6 mm | 18.4 mm | 7.2 mm |
| Nod down 20° | +20.1, 0, 0; 0 | 0.1° | -22.5 mm | 6.9 mm | **0.2 mm** |
| Tilt 20° | -0.1, +20.0, 0; 0 | 0.2° | -22.5 mm | 9.7 mm | **0.1 mm** |
| Turn 30° | 0, 0, **+22.6**; +0.5 | **7.4°** | -22.1 mm | 3.6 mm | **0.2 mm** |
| Up 10 mm | 0, 0, 0; +10.2 | 0° | -22.4 mm | 23.1 mm | 12.7 mm |
| Sleep (z -17, pitch 5) | +4.6, 0, 0; -16.4 | 0.4° | -21.9 mm | 7.9 mm | **0.1 mm** |

What goes wrong:

- **Turns are the wrong size.** Tilts and lifts are almost unaffected (0.1-0.4°), but the arm travel for a turn depends on how the rods lean, so a turn overshoots by about a third when the software thinks the rods are shorter than they are, and undershoots when it thinks they're longer. Face tracking and the body/head split in Pollen's moves will look off.
- **The head is at the wrong height,** by the full rest-height difference (22.6 mm here). Too high is harmless. **Too low is the dangerous case**: the collision check works on where it thinks the head is, so with the software set longer than the real rods it sees room that isn't there (nods, tilts and the sleep pose above come within 0.2 mm while it believes 7-10 mm). That is the case of a Pollen-length build that leaves the default.

![Wrong rod setting: turn, nod and height errors against the real rod length](../media/sim/wrong_rod_error.png)

---

## The sweep, 75 to 125 mm

| Rod (mm) | Head at rest (mm) | Lean | Pitch at rest | Pitch, may lift | Roll at rest | Yaw at rest | Yaw, may lift | z range (mm) | A 30° turn if set to 85 | if set to 105 |
| ---: | ---: | ---: | --- | --- | --- | --- | --- | --- | ---: | ---: |
| 75 | 137.6 | 35.6° | 0 / 0° | -13 / +16° | ±0° | ±0° | ±14° | 0 / 0 | 24.9° | 18.9° |
| 80 | 143.7 | 33.1° | -2 / +6° | -19 / +21° | ±6° | ±5° | ±19° | -3 / +34 | 27.5° | 20.8° |
| 85 | 149.6 | 30.9° | -5 / +10° | -25 / +25° | ±11° | ±8° | ±27° | -9 / +34 | 30.0° | 22.6° |
| 90 | 155.3 | 29.0° | -11 / +15° | -33 / +28° | ±16° | ±12° | ±40° | -15 / +34 | 32.5° | 24.5° |
| 95 | 161.0 | 27.3° | -16 / +19° | -37 / +31° | ±22° | ±17° | ±54° | -20 / +33 | 35.1° | 26.3° |
| 100 | 166.6 | 25.9° | -22 / +23° | -41 / +34° | ±27° | ±22° | ±67° | -24 / +33 | 37.7° | 28.1° |
| 105 | 172.1 | 24.6° | -28 / +27° | -46 / +38° | ±33° | ±32° | ≥±90° | -24 / +33 | 40.4° | 30.0° |
| 110 | 177.6 | 23.4° | -36 / +31° | -51 / +42° | ±38° | ±52° | ≥±90° | -24 / +32 | 43.1° | 31.9° |
| 115 | 183.0 | 22.3° | -42 / +37° | -57 / +47° | ±44° | ≥±90° | ≥±90° | -24 / +32 | 46.0° | 33.8° |
| 120 | 188.4 | 21.3° | -49 / +42° | -61 / +51° | ±49° | ≥±90° | ≥±90° | -24 / +32 | 48.9° | 35.7° |
| 125 | 193.8 | 20.4° | -56 / +48° | -65 / +56° | ±56° | ≥±90° | ≥±90° | -25 / +32 | 52.0° | 37.6° |

(Every 2.5 mm is in `study.json`. "≥ ±90°" is where the search stops.)

![Reachable range against rod length](../media/sim/range_vs_rod_length.png)

![Servo travel per degree and per mm against rod length](../media/sim/servo_gain_vs_rod_length.png)

Reading it:

- Below about 80 mm the head rests in the body; the software would have to lift it for everything.
- Longer rods always give more room before the shells meet. Arm travel per degree of pitch and roll hardly changes (0.72-0.73), so the servos work the same; yaw needs less arm travel the longer the rods.
- What the study does not cover: rods touching the body's opening or each other, the look of a tall neck (at 125 mm the head sits 44 mm above Pollen's), and torque (the rods stand straighter as they get longer, which slightly helps the servos hold the head; `cad/src/torque_report.py` has the statics for 85 mm).

---

## Run the study for your rods

You need [uv](https://docs.astral.sh/uv/). From the repo root:

```bash
cd tools/sim_study
uv run --no-project --python 3.12 --with numpy --with scipy --with matplotlib --with trimesh \
  --with pillow --with mujoco python study.py --rod 98.5
```

It prints, in about half a minute, for your length next to 85 and 105 mm: the rest height, the reachable ranges, the arm angles for the everyday poses, and what happens if the software is set to 85 or 105 instead of your length. Then set `"rod_mm"` in `5-software/calibration.json` and re-check `clearance_offset_mm` there: drive the head slowly toward the rim (`reachy pose --pitch 15`, `reachy pose --z -10`, ...) and note where it really touches.

To regenerate everything on this page (tables in `study.json`, the plots, the videos and the GIF), see [`tools/sim_study/README.md`](../tools/sim_study/README.md): `study.py` (\~7 min), then `videos.py` (\~5 min, needs `ffmpeg`).

The videos are rendered with MuJoCo from `media/robot_a.glb`: the body fixed, each arm turned by the IK's angle about its servo shaft, each rod a rigid body from arm ball to head ball with its threaded shaft stretched to the chosen length, the head placed at its pose. It is kinematic playback (no physics): the poses come straight from `kinematics.ik` / `fk`. In the side-by-side, each robot clears its own body the way the software does, by lifting the head; on 85 mm rods it has to lift on most of the motion (up to 19 mm), on 105 mm never.

---

## Findings and open issues

Found while doing this study. Nothing in `5-software` was changed.

1. **The collision guard's point cloud covers only the bottom of the head.** `collision.py` says its head cloud is head front + head back + neck. In `shells.npz` the head cloud (685 points) spans only -3.5 to +10 mm of the head's frame: 82 % of the neck's vertices are near it, 11 % of the head front's, 1 % of the head back's, none of the mic top. The full shells come much closer in some poses than the guard says, e.g. on 105 mm rods at rest height: pitch +30° full shells 0.9 mm, guard 16.0 mm; yaw 40° 0.5 mm vs 3.4 mm; roll 40° 0.2 mm vs 18.1 mm. Minus the 12 mm allowance in `calibration.json`, the guard still lets pitch +30° through (4 mm) and is stricter than needed on yaw (±14° vs ±32° in the full shells). The measured allowance has been hiding this on our robot, but it was fitted to two touches on this one robot; another build (or rod length) starts without it, and the raw cloud alone allows tilts the full shells say touch (85 mm rods: pitch to the servo limit, where the full shells meet at +10°). Worth rebuilding `shells.npz` from the full shells (the study's `common.shell_gap` does this from `media/robot_a.glb`) and re-measuring the allowance.
2. **A missing calibration file leaves the old rod length in place.** `Calibration.load(path)` returns early when the file does not exist, without calling `set_rod_length`, so `cal.rod_mm` reads 105 while `kinematics.ROD_MM` keeps whatever was set before (checked: after `set_rod_length(97.5)`, loading a missing file gives `cal.rod_mm 105.0`, `K.ROD_MM 97.5`). Minor; only matters if code switches calibrations in one process.
3. **`reachy clearance` and `reachy calibrate` don't exist.** `collision.py` and `calibration.py` tell you to re-measure with them; the CLI has no such commands. Clearance is set by hand in `calibration.json` for now.
4. **The default `DEFAULT_ROD_MM` is 105 mm**, this build's. It is the risky direction for anyone with Pollen's 85 mm rods (see [A wrong rod setting](#a-wrong-rod-setting)). A check at first run ("what is your rod length?") would remove the trap.
5. **The physics model still has 85 mm rods.** `cad/src/sim_a.py` rebuilds Pollen's MJCF, whose rods and loop closures are 85 mm. A 105 mm physics model would need the rods' bodies and the five `connect` equalities moved; not done here (the videos are kinematic, see above).

## The MuJoCo physics model

`cad/src/sim_a.py` and `cad/src/sim_run.py` ([`cad/SIM.md`](../cad/SIM.md)) model option A with physics, on Pollen's MJCF: MG90S position servos with their stall torque at 5 V and speed limit, light ball-link friction, option A's masses. They were written for text-to-cad's `cadgen` runner: `sim_a.py` needs it (it places option A's printed parts and reads their masses) and writes the `MJCF/` folder, which is not in this repo. `sim_run.py` needs only MuJoCo and numpy. Re-run with MuJoCo 3 against the `MJCF/` built in the text-to-cad workspace, with Pollen's 85 mm rods:

| Check | Result |
| --- | --- |
| Home, 2 s | head 0.74 mm below its pose (servo droop), loops closed (0.000 mm), servos at 15 % of stall |
| Lift +10 / -5 mm, shift 5 mm | head within 0.5-1.1 mm and 0.2-0.4° of the IK's pose, peak 19-25 % of stall |
| Roll / pitch ±15° | within 0.7-0.9 mm and 0.8-1.1°, peak 27-37 % |
| Yaw ±30° | within 0.9-1.0 mm and 1.0-1.2°, peak 38-39 % |
| All at once (z 5, roll 15, pitch 15, yaw 30) | 1.8 mm and 3.0°, servos 3.3° behind, peak 41 % |
| Body turn 90°, step / 0.75 s ramp | 100 % of stall, there in 0.28 s / 73 %, there in 0.63 s |

So an MG90S has the torque for the head on Pollen's geometry with room to spare. The rest-pose torque with 105 mm rods was estimated at 1.9 N·cm, unchanged.
