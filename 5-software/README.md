# Reachy Mini (hobby build): software

Everything that runs the robot, kept apart from the CAD in `text-to-cad` (`models/reachy_mini_hobby`, branch `reachy-mini-hobby`).

| Path | What it is |
| --- | --- |
| `firmware/main_v1.py` | MicroPython servo controller for the RP2040-Zero (v1.1, **the one the robot runs**): nine servos on GP0-GP8, targets over USB at 50 Hz, boots into the saved sleep pose |
| `firmware/main.py` | firmware v2 (ramps, tenth-µs pulses): parked, the robot loop's commands did not reach the servos with it |
| `firmware/micropython/` | the MicroPython `.uf2` for the board (not in git; download link below) |
| `firmware/wokwi/diagram.json` | the same nine servos in the Wokwi simulator |
| `tools/bench.py` | bench test from the laptop: find the board, sweep one servo, centre all |
| `src/reachy/` | the `reachy` package: Pollen-style `ReachyMini` API, Stewart IK, behaviours, CLI, dashboard, voice |
| `calibration.json` | V1's calibration: pin map, rod length, per-servo home pulses and directions, checked on the robot through its cameras |
| `calibration.example.json` | blank template for a new robot |
| `SETUP.md` | flash, calibrate and run a new robot, step by step, and how V1 was calibrated |
| `packaging/` | the desktop apps: `Reachy.app` in a `.dmg` (macOS) and a Windows installer, for the owner |

## Using the robot (`reachy`)

Power-up order: switch off, USB into the foot, then switch the 5 V supply on.

```bash
uv sync --extra dev
uv run reachy status                   # board found, pulses now
uv run reachy do wake_up nod dance     # behaviours (`reachy list`)
uv run reachy pose --pitch 10 --yaw 20 # one pose: mm and degrees
uv run --extra dashboard reachy dashboard   # web page for phone/laptop
uv run reachy --sim do dance           # anything without hardware
uv run --extra vision reachy track --sim --show   # follow a face with the robot camera
uv run --extra vision reachy snapshot out.jpg     # one upright frame from the robot camera
uv run --extra dev pytest              # tests, no hardware
```

```python
import numpy as np
from reachy import ReachyMini, create_head_pose

with ReachyMini() as mini:            # ReachyMini(sim=True) without hardware
    mini.wake_up()
    mini.goto_target(head=create_head_pose(pitch=-10, yaw=20), antennas=np.radians([20, -20]), duration=1.0)
    mini.goto_target(body_yaw=np.radians(15), duration=1.0)
    mini.goto_sleep()
```

Conventions are Pollen's: head pose relative to neutral (arms level), world frame, +X forward, +Z up; +pitch = nose down, +yaw = turn left, +roll = left side up. With the 105 mm rods the neutral head sits 22.6 mm above Pollen's. Every target is clamped to `Limits`, interpolated (min-jerk) and slew-limited to 900 us/s per servo.

## Moves (Pollen's emotions and dances)

Pollen's recorded moves (Apache-2.0, on Hugging Face): about 85 emotions, each with a sound, and 19 dances. They download into `data/hf/` the first time (gitignored; `REACHY_DATA` points elsewhere). Our head can't reach as far as Pollen's without touching the body, so each move is retargeted once (`src/reachy/moves.py`): the body does the turning and the head stays within 6 deg of it, tilts and shifts are scaled down, and every frame is checked against the shell meshes and lifted where needed. The plans are cached in `data/hf/plans/`.

```bash
uv run --extra moves reachy moves               # list them: name, length, what it's for
uv run --extra moves reachy moves dances
uv run --extra moves reachy play cheerful1      # one move (--speed 1.5, --no-sound)
uv run --extra moves reachy play --random emotions
uv run --extra moves reachy --sim play chicken_peck   # no hardware
```

The dashboard has a **Moves** panel (Emotions / Dances tabs, search, the description on each button). One move runs at a time and **Stop / hold** ends it within a tick, holding the pose. API: `GET /api/moves`, `POST /api/moves/{name}?speed=1&sound=true`. Sounds play only at speed 1.

## Setup (once per laptop)

Install [uv](https://docs.astral.sh/uv/), then in this folder:

```bash
uv sync --extra dev    # .venv with numpy, pyserial, and mpremote + pytest (the dev extra)
uv sync --all-extras   # or everything: moves, camera, voice, dashboard, MCP
```

A new robot: follow [SETUP.md](SETUP.md) from here (flash, map the pins, level the arms, measure the rods, set the home pose, save).

## Flash the RP2040 (step 1.3)

1. MicroPython: download `WAVESHARE_RP2040_ZERO-20260824-v1.29.0.uf2` from <https://micropython.org/download/WAVESHARE_RP2040_ZERO/> into `firmware/micropython/`. Hold BOOT, plug the RP2040 in, copy the `.uf2` onto the `RPI-RP2` drive. The drive disappears when it's done.
2. The firmware (`main_v1.py` is the one the robot runs; `main.py` is the parked v2):

   ```bash
   uv run mpremote cp firmware/main_v1.py :main.py
   uv run mpremote reset
   uv run tools/bench.py --find     # prints the port, e.g. /dev/cu.usbmodem1101
   ```

To update `main.py` later, unplug and replug the RP2040 first: once the laptop has sent it a command its watchdog is armed, and a stopped loop resets the board 2 s later.

## Bench test (step 1.4)

```bash
uv run tools/bench.py --sweep 0   # servo on column 1 (GP0) swings gently
uv run tools/bench.py --home      # all servos to centre (1500 us)
uv run tools/bench.py --demo      # the board sweeps all nine on its own
```

## Firmware protocol

One line per tick from the laptop: `T <us0> ... <us8>`, pulse widths in microseconds (clamped to 500-2500), GP0-GP5 `stewart_1`-`stewart_6`, GP6 `yaw`, GP7 `antenna_right`, GP8 `antenna_left`. `?` replies with the pulses now sent; `D` sweeps every servo slowly. After 0.5 s without a `T` line the board holds the last pulses and prints `HOLD`. The yaw channel moves at most 26 us per 20 ms tick. At power-up the servos start one at a time, 150 ms apart, so they never all jump at once. Calibration lives on the laptop.

## More

| Doc | What |
| --- | --- |
| [SETUP.md](SETUP.md) | flash, calibrate and run a new robot; V1's calibration history |
| [ROADMAP.md](ROADMAP.md) | phases, what is done and what is open |
| [docs/ai-mode.md](docs/ai-mode.md) | AI mode: reflexes plus a Claude "brain" with tools (needs an Anthropic key in Settings) |
| [docs/claude-brain.md](docs/claude-brain.md) | the robot as an MCP server for Claude Desktop / Claude Code (`reachy mcp`, `reachy mcp-config`) |
| [docs/app-api.md](docs/app-api.md) | the app's HTTP API |
| [docs/PRODUCT_PLAN.md](docs/PRODUCT_PLAN.md) | the owner's requirements for the app |
| [docs/smoothness-research.md](docs/smoothness-research.md) | why motion was jerky and what was done |
| [packaging/README.md](packaging/README.md) | the Mac app (`Reachy.app` / `.dmg`) and the unbuilt Windows installer |

Hardware: CC BY-NC-SA 4.0 design by Pollen Robotics; this build is non-commercial.
