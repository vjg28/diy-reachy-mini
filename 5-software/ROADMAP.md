# Roadmap

Goal: the robot lives in a shop. It notices and follows people, converses with them when they talk, sees through its camera, and acts from a library of moves. The brain is pluggable: Claude, ChatGPT, or a small local model.

Work went phase by phase. A finished phase was tested on the robot, committed and tagged `software-phase-N` (tags in this repo: `software-phase-1`, `software-phase-2`, `software-phase-2.1`; in the old `reachy-mini-software` repo they were `phase-N`), so an older phase always works (`git checkout software-phase-2.1`). Phases 3 to 7 were built in one push and are untagged; their commits are listed below.

Last checked: 394 tests pass, no hardware.

| Phase | What | Status |
| --- | --- | --- |
| 1 | Motion core, Stewart IK, calibration, mesh collision guard, behaviours, dashboard, voice code | done |
| 2 | Pollen's emotions + dances (retargeted), face tracking, trim calibration | done: home pose set live, first smoothing |
| 3 | Smooth motion: research, laptop-side trajectory shaping, firmware-side interpolation | **Laptop side done** (own-tick playback, coordinated caps, damped follower; 2.5-16x less jerk in sim, running on the robot). **Firmware v2 parked**: it ignored the robot loop's commands, cause not found. The robot runs `firmware/main_v1.py` v1.1, which boots into the calibrated sleep pose. |
| 4 | Shop presence: notice a person, turn and greet, follow, return to idle; no LLM | done: faces at \~10 fps, follow the closest, listening pose, wake on the robot's name with learned aliases, sleep after 15 min unaddressed. "Reflexes only" in the app needs no key. |
| 5 | Conversation: voice in/out, pluggable brain, tools = the action library | **Done with Claude**: one personality "brain" agent on an Anthropic key (default `claude-haiku-5-5`) with tools for emotions, dances, gestures, looking, following and sleep; smart replies (it may stay silent); local whisper speech-to-text with a hallucination guard; a daily budget. First real conversations followed. OpenAI provider stubbed ("coming soon"); a local brain (Ollama) not started. |
| 6 | Vision to the brain: camera snapshots in the conversation | done: the `look_at_scene` tool sends a camera frame when the brain asks; look-before-claiming rule. |
| 7 | Shop-ready: shop settings, autostart, logs, recovery | **Mostly done**: App v2 with first-run setup (name, place, personality, voice, key), status bar (connection, power), moves gallery, camera, listen, talk, say, and Dev mode with the log; reconnect after a USB re-plug; the **Mac app** `Reachy.app` / `.dmg` (`0792145`, sim-tested). Open: autostart, audio auto-recovery, and the **Windows app (installer written, never built or run)**. |
| - | MCP server: Claude Desktop / Claude Code drive the robot (`reachy mcp`) | done, sim-tested; set aside for the shop because the robot cannot start a turn through it (`docs/claude-brain.md`). |

## Open

| Item | Notes |
| --- | --- |
| Firmware v2 | ramps and tenth-µs pulses; why it ignored the control loop's commands is undiagnosed |
| Windows app | `packaging/windows/` written (Inno Setup), never built or run |
| Mac app on the robot | `.dmg` sim-tested only; unsigned |
| Speaker buzz | servo current on the shared 5 V rail reaches the PAM8403 amp; hardware fix (isolator, separate supply or LC filter) not done |
| Audio recovery | PortAudio sometimes loses the sound card after start; the app does not recover by itself |
| Robot voice | macOS voices only (V1 uses "Shelley"); Kokoro / Piper suggested |
| Power detector | the 19 kHz tone probe is display only, and the owner can still hear it |
| Other brains | OpenAI (stubbed), local / no-key conversation |
| Calibration tooling | the docs name `reachy calibrate` and `reachy firmware boot-pose`, which don't exist; see [SETUP.md](SETUP.md) for what to run instead |
| Smoother hardware | MG90S deadband: digital servos (MG90D / ES08MD II) and a 1000-2200 µF capacitor on the servo rail (`docs/smoothness-research.md`) |

Safety rule for every phase: the servos have no feedback, so every pose goes through the collision guard (`collision.py`); no phase may weaken it without a test on the robot with the owner watching.
