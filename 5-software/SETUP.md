# Set up and first run

The hobby Reachy Mini has nine MG90S servos and **no feedback**: the laptop never learns where a servo really is. Everything the robot knows about its own body is in one file, `calibration.json`. This guide fills that file in for a new robot, step by step, then shows how V1's file came to be.

You need the robot assembled up to the step you are calibrating (the steps below say when), the 5 V servo supply, a data USB-C cable (not charge-only), a ruler or calipers, and a laptop (macOS was used for V1; Linux works the same way; Windows needs the port name from `--find`).

**Power-up order, every time:** servo switch off, USB into the foot, then switch the 5 V on. Power down in the reverse order. Never move servo plugs with the 5 V on.

| Step | What | Robot state |
| --- | --- | --- |
| 1 | [Install the software](#1-install-the-software) | laptop only |
| 2 | [Flash the RP2040](#2-flash-the-rp2040) | bare RP2040 |
| 3 | [Find the board](#3-find-the-board) | RP2040 on USB |
| 4 | [Centre the servos before fitting horns](#4-centre-the-servos-before-fitting-horns) | servos on the header card |
| 5 | [Map pins to channels](#5-map-pins-to-channels) | arms on, no rods |
| 6 | [Level the arms](#6-level-the-arms) | arms on, no rods |
| 7 | [Measure the rods, set `rod_mm`](#7-measure-the-rods-set-rod_mm) | rods on |
| 8 | [Body yaw and antennas](#8-body-yaw-and-antennas) | body on the foot, antennas on |
| 9 | [Check directions, set the home pose](#9-check-directions-set-the-home-pose) | fully assembled |
| 10 | [Check with the bench tools and the moves](#10-check-with-the-bench-tools-and-the-moves) | fully assembled |
| 11 | [Save](#11-save) | |

All commands run in `5-software/`.

## 1. Install the software

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

```bash
cd 5-software
uv sync --all-extras          # Python, numpy, pyserial, mpremote, and every optional part
uv run reachy --sim status    # no hardware needed
```

You should see:

```
board: sim (simulated)
pulses: [...]
calibration: .../5-software/calibration.json
```

`uv sync --extra dev` is enough for steps 2 to 7 (it brings `mpremote` and `pytest`); the other extras are for the moves, camera, voice, dashboard and MCP server. `uv run --extra dev pytest` runs the tests without hardware.

**Start your own file.** `calibration.json` in this folder is V1's. Keep it as the worked example and start yours from the template:

```bash
cp calibration.json calibration.v1.json      # keep V1's for reference
cp calibration.example.json calibration.json
```

Or leave V1's file alone and point the code at yours: `export REACHY_CALIBRATION=$HOME/my-reachy/calibration.json` (every command, `tools/drive_test.py` excepted, reads that variable; see [Bugs and gaps](#bugs-and-gaps-found-while-writing-this)).

## 2. Flash the RP2040

1. Download MicroPython for the Waveshare RP2040-Zero, `WAVESHARE_RP2040_ZERO-20260824-v1.29.0.uf2`, from <https://micropython.org/download/WAVESHARE_RP2040_ZERO/> into `firmware/micropython/`.
2. Hold **BOOT**, plug the RP2040 into the laptop, release BOOT. A drive called `RPI-RP2` appears. Copy the `.uf2` onto it. The drive disappears by itself when it is done.
3. Copy the firmware onto the board as `main.py`. **Use `firmware/main_v1.py`**: it is the firmware V1 runs (v1.1: boots into the saved sleep pose). `firmware/main.py` is v2, which is parked because the robot loop's commands did not reach the servos with it.

```bash
uv run mpremote cp firmware/main_v1.py :main.py
uv run mpremote reset
```

What you should see: `mpremote` prints `cp firmware/main_v1.py :main.py` and returns. The RP2040-Zero has no power LED, so "no lights" means nothing.

To copy a new `main.py` (or `boot.json`, step 11) later, **unplug and replug the RP2040 first**: once the laptop has sent it a command its watchdog is armed, and stopping the loop then resets the board 2 s later.

## 3. Find the board

```bash
uv run tools/bench.py --find       # prints the port, e.g. /dev/cu.usbmodem1101
uv run tools/drive_test.py ping    # board alive, pulses now sent
```

You should see:

```
/dev/cu.usbmodem1101
pulses now: stewart_1=1500 stewart_2=1500 ... antenna_left=1500
link OK
```

The port is found by the Raspberry Pi USB id (0x2E8A), so its name can change after a replug (`usbmodem1101` became `usbmodem2101` on V1); you never need to type it. If nothing is found: data cable, macOS's "Allow accessory" prompt, and do not hold BOOT.

## 4. Centre the servos before fitting horns

Every servo must be at the centre of its travel (1500 µs) when its horn, arm, coupler or antenna goes on, so that the software has room both ways.

1. Plug the servos onto the header card: brown = G, red = V (middle row), orange = S. Column 1, the one farthest from the KF301 power terminal, is GP0. Plan: GP0-GP5 the six head arms, GP6 the body yaw, GP7 the right antenna, GP8 the left antenna.
2. Servo power on, then:

```bash
uv run tools/bench.py --sweep 0   # the servo on GP0 swings gently, about +-27 deg
uv run tools/bench.py --home      # all nine to 1500 us; Ctrl-C, and the board holds them there
```

What you should see: `RP2040 on /dev/cu.usbmodem1101 - Ctrl-C to stop`, the swing on `--sweep`, and on `--home` nothing much (new servos already sit near centre). After Ctrl-C the board prints `HOLD`: it keeps sending the last pulses.

3. With the servos held at 1500 µs, fit each crank arm on its spline at the tooth that leaves it **closest to horizontal, pointing away from its partner** on the same wall. The MG90S spline has 20 teeth, so the arm only seats in 18° steps; the software corrects the rest in step 6. Fit the yaw horn into the coupler with the body facing the foot's front (the lone plate-spacer post at the back). Mark the top tooth of each spline with a pen.
4. Screw the arms down. The screw pushes the arm round a little; that is fine.

## 5. Map pins to channels

The code names the arms after Pollen's CAD, `stewart_1` to `stewart_6`. Looking down on the body, +X forward (the face), the six motors sit in three pairs:

| Arm | Wall | Its arm points |
| --- | --- | --- |
| `stewart_1` | front-left | forward |
| `stewart_2` | front-left | back |
| `stewart_3` | back | to the robot's left |
| `stewart_4` | back | to the robot's right |
| `stewart_5` | front-right | back |
| `stewart_6` | front-right | forward |

Wiggle each channel and write down which arm moves:

```bash
uv run tools/drive_test.py wiggle 0     # GP0 nods +-80 us three times
uv run tools/drive_test.py wiggle 1
# ... up to 5
```

Put the answer in `channel_of` (`"stewart_k": <GP number>`). The template assumes `stewart_k` is on GP(k-1). V1's own labels ran the other way round, so its file says `"stewart_1": 5`, and so on: fixed in the file, no rewiring.

**Signs.** `lower_tip_sign_by_gp` says, per GP, whether **more** microseconds **lower** that arm's tip (+1) or raise it (-1). Check each:

```bash
uv run tools/drive_test.py set 0 1600   # GP0 to +100 us: did the tip go down (+1) or up (-1)?
uv run tools/drive_test.py set 0 1500
```

The sign belongs to the arm, not the pin: on V1 the odd arms (`stewart_1`, `3`, `5`) are -1 and the even ones +1, which is what the template has for the GP(k-1) wiring. If you change `channel_of`, move the signs with it.

## 6. Level the arms

Do this with the arms on and **no rods**, so each arm is free. "Level" (joint 0) is an arm that is horizontal. Find each arm's level pulse, then save it:

```bash
uv run tools/drive_test.py set 3 1540     # GP3 ramps to 1540 us and holds; look from the side
uv run tools/drive_test.py set 3 1525     # closer
uv run tools/drive_test.py save 3 1525    # writes home_us_by_gp.GP3 into calibration.json
uv run tools/drive_test.py level          # all six to their saved level pulses
```

`set` refuses anything outside 1500 ± 300 µs. 11.1 µs is about 1°. Then, with all six saved:

```bash
uv run tools/drive_test.py sweep 3 --amp 200   # each arm to +-18 deg and back: nothing may touch
uv run tools/drive_test.py load                 # all six together: must say "PASS, no reset"
```

**Gear play:** a 2° step may do nothing. Go a little past the value and come back, always from the same side, before you judge.

## 7. Measure the rods, set `rod_mm`

Pollen's rods are 85 mm, ball centre to ball centre. Hand-cut rods never come out exactly at that, and the software does not need them to: **`rod_mm` is a calibration parameter.** Every pose, the collision check and the move plans are computed from it (`kinematics.set_rod_length`, called when `calibration.json` loads). A longer rod lifts the head: V1's 105 mm rods put the neutral head 22.6 mm higher than Pollen's.

1. Make the six rods the same length, ball centre to ball centre, to within about 0.5 mm. (On V1's M3 rods, one turn of a ball end is 0.5 mm.)
2. Measure each with calipers. Write the common length into `calibration.json`:

```json
"rod_mm": 105.0
```

3. Check that the code took it (60 to 160 mm is accepted; anything else is refused):

```bash
uv run python -c "from reachy import kinematics as K; print(K.ROD_MM, round(K.NEUTRAL_Z, 1))"
```

You should see your length and the neutral head height (85 mm gives 149.6; 105 mm gives 172.1).

4. Fit the rods, re-check `level`, and sweep each arm again (`sweep N --amp 100`) with the rods on. Move plans are cached by rod length, so the first `reachy play` after a change re-plans.

What the rod length does to reach and safety, and the simulation behind it: [`docs/SIMULATION.md`](../docs/SIMULATION.md) and the site's [Simulation page](../site/story/simulation.html).

## 8. Body yaw and antennas

**Yaw.** At 1500 µs the body should face the foot's front (step 4). Then:

```bash
uv run reachy pose --body_yaw 15 --yaw 15   # body (and head with it) must turn to the ROBOT's left
uv run reachy pose                   # back to neutral
```

Anticlockwise seen from above. If it turns the other way, flip `yaw_sign` (V1: -1). If the body is not straight at neutral, set `yaw_home_us` to the pulse that makes it straight.

**Antennas.** The MG90S turns only about 160° in the usable range, so an antenna cannot point both straight up and straight down unless it is seated at one end. V1's final answer: `antenna_home_us` `[612, 2388]` is "up", and `±160°` (the other end of travel) is "down", for sleep. The template already has these values.

```bash
uv run reachy pose                   # antennas to "up": 612 us right, 2388 us left
```

Pull each antenna off its shaft and push it back on pointing **straight up**, at the nearest tooth. Then:

```bash
uv run reachy do goto_sleep          # both antennas must point down
uv run reachy do antennas_happy      # both must wiggle as mirror images
```

If one antenna turns the wrong way, flip its `antenna_sign` and swap its home to the other end (612 ↔ 2388), then re-seat it.

## 9. Check directions, set the home pose

Fully assembled now. Small moves first, watching the head:

```bash
uv run reachy pose --pitch 8         # nose DOWN
uv run reachy pose --yaw 15          # head turns to the robot's LEFT
uv run reachy pose --roll 8          # left side UP
uv run reachy pose --z 5             # head UP
uv run reachy pose                   # neutral: arms level, head straight
```

Any one wrong means a wrong `channel_of` entry or sign (step 5): fix it before going on. The robot's own camera is a good judge: `uv run --extra vision reachy snapshot view.jpg`, and a head yaw of +20 pans the view to the robot's left.

**Home pose.** At neutral the head should sit level and square to the body. Arms levelled by eye are never perfect, so it usually doesn't: V1's sat a little low and twisted to its right. Find the pose that **looks** right with small `reachy pose` moves (for example `uv run reachy pose --z 5 --yaw -6`), then make that pose the new neutral by turning it into home pulses:

```bash
uv run python - <<'EOF'
from reachy import kinematics as K
from reachy.calibration import Calibration
cal = Calibration.load()
r = K.ik(K.create_head_pose(z=5, yaw=-6), 0.0)     # the pose that looked right
assert r.ok, r.reason
print({f"GP{gp}": us for gp, us in enumerate(cal.pulses(r.joints, 0.0, [0, 0])[:6])})
EOF
```

Paste the printed numbers over `home_us_by_gp`. Run `uv run reachy pose` again: the head now rests where the corrected pose was. (With V1's old homes and `z=5, yaw=-6`, this prints exactly V1's homes 1499/1509/1424/1584/1461/1551.)

Leave `head_trim` at zeros. It describes a measured offset of the real head from the model, and V1's one attempt (ruler heights, ±5 mm) made the motion clearly worse.

## 10. Check with the bench tools and the moves

```bash
uv run tools/drive_test.py ping        # link OK
uv run tools/drive_test.py watchdog    # "watchdog: PASS, HOLD seen", "still holding: True"
uv run reachy status                   # board, pulses, which calibration file
uv run reachy do wake_up nod shake look_around goto_sleep
uv run --extra moves reachy play anxiety1   # V1's hardest move for clearance: watch the gap
```

**Clearance.** The collision guard (`collision.py`) checks every pose against Pollen's shell meshes before it is sent, keeping `Limits.min_gap_mm` (3 mm) of real gap. Because the model never matches the real robot exactly, it subtracts `clearance_offset_mm` from every modelled gap. Start at the template's 17 mm. If the head never comes near the body and the moves look cramped, lower it a millimetre or two at a time, re-running `goto_sleep` and `anxiety1` each time with your hand near the switch. On V1, 12 mm is the lowest that never touched; 10 mm let `anxiety1` touch.

The dashboard's **Dev mode** (`uv run --extra dashboard reachy dashboard`, footer toggle) shows the nine pulses, the live head-to-body clearance and the calibration that was loaded, and has pose sliders: a good way to look at a pose before you commit it.

## 11. Save

1. `calibration.json` in `5-software/` is what every `reachy` command in this checkout reads.
2. The desktop app reads `~/.reachy/calibration.json` instead (it copies its built-in default there only if the file is missing). After calibrating, copy yours:

```bash
mkdir -p ~/.reachy && cp calibration.json ~/.reachy/calibration.json
```

3. Write the boot pose, so a replug or a board reset starts in your sleep pose instead of jumping every servo to 1500 µs. **Servo power off**, unplug and replug the RP2040's USB, then:

```bash
uv run python -c "from reachy.firmware_tools import write_boot_pose; print(write_boot_pose())"
```

It prints the nine sleep pulses and copies them to `/boot.json` on the board (V1's: `[1856, 1176, 1683, 1325, 1794, 1194, 1500, 2388, 612]`). Do this again whenever the homes, the rods or the sleep pose change.

4. Keep a copy of the file with the robot: it is the only record of how this body is put together.

## Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| No board found | charge-only cable; BOOT held; macOS "Allow accessory" not answered | data cable, plug without BOOT, allow |
| Board silent to `?` | servo plugs moved with the 5 V on | 5 V off, replug USB, 5 V on |
| `uv run mpremote` not found | only `uv sync` was run | `uv sync --extra dev` |
| Copying `main.py` resets the board | watchdog armed by an earlier command | unplug and replug the RP2040 first |
| A different arm moves than expected | plugs swapped, or labels mirrored against the CAD | fix `channel_of` (or the plug) |
| Arm won't sit level | 18° spline steps | nearest tooth, then the software level (step 6) |
| Small pulse change does nothing | gear play | go past and come back from the same side |
| Every servo jumps to centre after a replug | no `/boot.json` on the board, or firmware v1 without boot pose | step 11.3 with `firmware/main_v1.py` |
| Body turns stiffly or sticks | stiff cables through the bearing bore | slack, routed up through slot C, untied at the joint |
| Head touches the body | `clearance_offset_mm` too low, or `rod_mm` wrong | back to 17 mm; measure the rods again |
| Antennas move together, or point inward | sign wrong for how the servo is mounted | flip `antenna_sign`, re-seat (step 8) |
| The app moves differently from `reachy` commands | the app reads `~/.reachy/calibration.json` | copy the file (step 11.2) |
| Face tracking turns away from faces | the camera image is rotated and mirrored | already handled in `vision.upright`; check the camera sits in the right eye, rotated 90° |

## What each key means

`calibration.json` is plain JSON; `calibration.example.json` is the blank template. Keys starting with `_` are notes and are ignored. What `src/reachy/calibration.py` reads:

```text
channel_of            {"stewart_1".."stewart_6": GP}  which GP pin drives each CAD arm.
                      The keys "yaw", "antenna_right", "antenna_left" are kept for reference:
                      those are fixed at GP6, GP7, GP8 in code and firmware.
rod_mm                rod length, ball centre to ball centre, mm (60-160). Pollen: 85. V1: 105.
                      Drives the IK, the collision guard and the move plans.
home_us_by_gp         {"GP0".."GP5": us}  the pulse that holds each arm level (joint 0) — after
                      step 9, the pulse of the pose that looks level.
lower_tip_sign_by_gp  {"GP0".."GP5": +1|-1}  +1 when MORE us LOWERS that arm's tip.
yaw_home_us           pulse with the body straight (default 1500).
yaw_sign              +1|-1  +1 when more us turns the body to the robot's left. V1: -1.
antenna_home_us       [right, left] pulses with the antennas up (0 deg). V1: [612, 2388].
antenna_sign          [right, left] +1|-1, Pollen's convention: sleep = right -160, left +160.
us_per_deg            microseconds per degree (default 11.1: 2000 us over 180 deg, MG90S).
head_trim             {"x","y","z","roll","pitch","yaw"} measured offset of the real head from
                      the model at neutral (mm, deg). Leave at zeros (see step 9).
clearance_offset_mm   mm taken off every modelled head-to-body gap (default 17; V1: 12).
```

Pulses are always clamped to 600-2400 µs by the laptop and 500-2500 µs by the firmware. `ball_centre_above_arm_front_mm` in V1's file is a measurement note; no code reads it. The sleep pose itself (`SLEEP = z -17 mm, pitch 5°`, antennas ±160°) is in `src/reachy/behaviors.py`, not in the calibration.

## How we got here: V1's calibration, iteration by iteration

V1 was calibrated in these steps, with the owner at the robot and Claude at the laptop. The comments inside `calibration.json` record the same values.

1. **Flash and bench.** MicroPython v1.29.0 flashed, `main.py` copied; `?` answered nine times 1500 µs and the board printed `HOLD` after 0.5 s. One servo on GP0 swept ±27° on video (`bench.py --sweep 0`), then all nine were centred one at a time with `--home`. The port moved from `usbmodem1101` to `usbmodem2101` after a replug, which is why every tool finds it by USB id. Column 9's servo felt stiff and the board once reset from the stall current; the next run was clean, and that servo became the left antenna, the lightest job.
2. **Yaw zero.** At 1500 µs the body must face the foot's front; the yaw horn went into the coupler that way.
3. **Pin map.** The first wiggle moved the owner's servo 2, not 1: plugs swapped and re-seated. Then the owner's labels 1-6 turned out to run the opposite way to the CAD (GP n drives `stewart_(6-n)`). Fixed in `channel_of`, no rewiring. The board went silent once after plugs were moved with the 5 V on: 5 V off, USB replugged, 5 V on.
4. **Safety tests.** Link, pin map, a power-load test (six servos ±13° together, no reset on the 5 A supply) and the watchdog (HOLD, pulses kept). `tools/drive_test.py` was written for this.
5. **Arms and levelling.** Arms fitted at the tooth nearest level with the servos held at centre, then clearance sweeps to ±27°. Levelling by eye, motor by motor: first pass 1615/1450/1545/1490/1530/1455 µs, re-tuned to **1598/1450/1523/1525/1560/1492**. 2° steps did nothing on motor 5 (gear play: go past and back), and the first guess of motor 1's direction was wrong, which is how the alternating sign pattern was found.
6. **Ball and rods.** The ball pivot sits 2.0 mm above the arm face (CAD 2.5): within 0.5 mm, no change. The rods had already been tied at about 105 mm by the shop and could only be lengthened: 105, \~105, 105, 105, 105, 103.5 mm; rod 6 got three turns to 105. The IK was re-run for **105 mm**: head \~23 mm higher, travel +48/-24 mm, tilt and turn still beyond ±60°, holding torque unchanged.
7. **Yaw tests.** ±5°, ±10°, ±18°. The yaw stuck: the stiff USB cable out of the bearing bore, not the motor. And the board had restarted while wiring, sending every servo to 1500 µs: calibration lived only on the laptop. (Fixed later by the boot pose, step 15.)
8. **Directions by camera.** Robot fully assembled. The `reachy` package checked pitch, roll, head yaw and lift through the laptop camera: all right except the body yaw, reversed. **`yaw_sign: -1`.**
9. **The collision guard.** The sleep pose touched the rim on the right. The 15 mm "safe depth" was a guess and the servos don't come back to the same place (±1.5°), so every pose now goes through a mesh collision check against Pollen's shells, with a 17 mm allowance for the model being wrong.
10. **The head trim that failed.** Ruler heights to the head's four corners (175/170/170/180 mm against a model's 181) gave a trim of -7.6 mm and a 5° twist, with the allowance cut to 9.4 mm. The owner: "it's bad". Reverted; the ruler was too coarse. `head_trim` has stayed at zeros since.
11. **The home pose set live.** Shifts of 2 and 6 mm were invisible; tilts of ±4° looked worse; twists of 4, 7, 10 and 12° to the right looked square at +10 mm, but not at +5 mm: the twist is not a fixed offset (arm-level errors, backlash). Back to the committed file, then straight down +10 → +8 → +5 mm with a 6° twist to the right. That pose became the new neutral: **homes 1499/1509/1424/1584/1461/1551**, and the allowance went from 17 to 12 mm because the head now sits \~5 mm higher than the model thinks. Phase 2.1 (`software-phase-2.1`).
12. **The margin that was too thin.** In the all-moves show, `anxiety1` touched the body at a 10 mm allowance and 2 mm minimum gap, although the model flagged nothing. Back to **12 mm / 3 mm**, written into the file so it isn't tried again.
13. **Antennas.** Both antennas moved the same way (both servos mounted the same way round): signs 1, 1. Then `anxiety1` pointed them inward instead of down: -1, -1. Pollen's sleep has them at ±175°, but an MG90S has only about ±80° from centre, so the owner **re-seated both antennas** pointing down at one end of travel, which left them vertical at the other: **up = 612/2388 µs**, sleep = ±160°, every move re-planned.
14. **The rest pose.** The servo hiss is quieter when the head holds less load, so the owner set a lower rest in the app: z -17 mm, chin 5°, antennas centred. That is `SLEEP` in `behaviors.py`, and the app starts and ends there.
15. **The boot pose.** Firmware v1.1 boots into `/boot.json`, the calibrated sleep pulses (1856/1176/1683/1325/1794/1194, antennas 2388/612), so a replug no longer jerks the head to the uncalibrated centre. Flashed with the power off and the USB replugged.
16. **Rod length as a parameter.** Other builders' rods won't be 105 mm either, so the length moved out of the code into `rod_mm`; 85 mm reproduces Pollen's head height exactly.

What V1 learned, in one line each: map pins in software, not with a soldering iron; level the arms before the rods go on; judge the head by eye or camera, not with a ruler; never lower the clearance allowance below the last value that touched; write the boot pose last.

## Bugs and gaps found while writing this

Reported to the lead, not fixed here (this guide changes no code):

- `README.md` used to say `uv sync` installs `mpremote`; it is in the `dev` extra.
- `README.md` used to flash `firmware/main.py` (v2, parked); V1 runs `firmware/main_v1.py` (v1.1).
- `firmware/main_v1.py` mentions `reachy firmware boot-pose` and `calibration.py` mentions `reachy calibrate`; neither command exists. The boot pose is written with `reachy.firmware_tools.write_boot_pose()` (step 11); `docs/calibration-session.md` describes the head-trim session around the missing `reachy calibrate`.
- `tools/drive_test.py` always reads and writes `5-software/calibration.json`; it ignores `REACHY_CALIBRATION`. Its `level` sends the yaw and antennas to 1500 µs, not to their homes.
- No tool writes `lower_tip_sign_by_gp`, `channel_of`, `yaw_sign` or the antenna keys: edit the file by hand.
