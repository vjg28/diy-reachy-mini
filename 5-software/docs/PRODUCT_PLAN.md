# Reachy Mini (hobby build): product plan

The owner's requirements, written down so they can keep growing. Add to any section; the **Status** column is updated as things land.

## 1. Who it is for

A layman: the robot's owner (non-coder), at home or in a shop where customers walk in. Setup and daily use must feel like an appliance: plug in, open the app, it works.

## 2. Packaging

| Requirement | Notes | Status |
| --- | --- | --- |
| A local app: a macOS `.dmg` and a Windows installer | Launcher apps in `packaging/` (README there): they install the pinned software on first launch, run `reachy dashboard` and open the browser; Quit puts the robot to sleep. Unsigned for now | macOS dmg built and tested in simulation; Windows installer written, untested |

## 3. Base requirement: connection and power, always visible

| Requirement | How | Status |
| --- | --- | --- |
| Show **Connected / Not connected to laptop** | The servo board on USB (and sound card, camera) | to build in the new UI (today: a "connected" dot) |
| Show **Power on / off** (the robot's 5 V switch) | No sensor wired. Software heuristic: every few seconds play a short **17 kHz** tone on the robot's speaker and listen on its mic. The amp runs on the robot's 5 V, the card on USB, so no tone heard = power off. Measured: tone heard at 114x the background with power on. Backup: the camera view shifts when the servos engage or droop. Optional later: one wire (5 V via a divider to a spare RP2040 pin) makes it exact Display only by default (owner): the reading shows on/off/unknown and never acts on the robot; `power_actions` (off by default) re-enables sleep-on-off and wake-on-on. Failed or ambiguous probes are unknown; off needs 3+ probes over 60 s | power-on half measured; power-off half to confirm; display only by default (owner) |
| Reconnects by itself when the USB is unplugged and plugged back | Done in the control loop | done |

## 4. Power-up without a jerk; sleep-to-awake

| Requirement | How | Status |
| --- | --- | --- |
| No jerk when the power is switched on | The servos jump to whatever pulse the board sends. So: the board always sends the calibrated **sleep** pose when idle (the app holds it), and the firmware boots into the sleep pulses instead of 1500 us. Left: a small settle from where the head drooped while unpowered (servos have no soft start) | app holds sleep: done; firmware boot pose: to do |
| When power comes on, the robot visibly **wakes up** (sleep to awake) so the user sees it is active | The power detector (section 3) triggers a slow wake-up, only with `power_actions` on (display only by default, owner) | built, off by default |

## 5. First-run setup (shown once, editable later in Settings)

A simple pop-up, no jargon:

| Field | Meaning | Status |
| --- | --- | --- |
| Robot's name | What it calls itself | to build |
| Where it lives | e.g. "my shop, a bakery in Bangalore": context for conversation | to build |
| Personality | A few friendly presets plus a free-text box (this becomes the system prompt, never called that) | to build |
| Voice | Pick from the laptop's voices, with a "Try it" button | to build |
| AI key (optional) | Anthropic API key, for conversation (section 7) | to build |

## 6. Modes

### Mode 1: Manual (first)

| Requirement | Status |
| --- | --- |
| Quick moves, emotions and dances (104 of Pollen's), presented like Pollen's moves page (https://pollen-robotics.com/reachy-mini/moves/): cards, simple, beautiful | moves work; new UI to build |
| Pose control (head, body, antennas) | moved to Dev mode (owner) |
| Say something (text to the robot's voice) | works; restyle |
| **Camera feed** (live, from the robot's eye) | to build |
| **Listen**: hear the shop live through the robot's mic in the browser, with a running transcript | to build |
| **Talk**: converse with the robot by voice (see section 7) | to build in the app (`reachy talk` exists on the command line) |
| Stop / hold, always visible | works; restyle |

### Dev mode (for the owner as developer; hidden for the layman)

| Requirement | Status |
| --- | --- |
| Toggle in Settings (off by default) | to build |
| Status card as today: board port, link, doing, board restarts, the nine servo pulses | to build (exists in the old page) |
| Pose sliders live here (not in Manual) | to build |
| Developer info: firmware version, control loop rate/jitter, power probe ratio, head-to-body clearance, calibration summary, audio/camera devices, recent log lines (`GET /api/dev`) | to build |

### Mode 2: AI mode (design: `docs/ai-mode.md`)

The robot sees, listens, speaks and acts on its own. One agent with the personality is the brain and controls everything (which abilities run, when the camera looks, whom to follow, what to say, which expressions). Fast local reflexes (face following, listening pose, speech wobble, wake/sleep) run without AI and are the brain's to steer. MCP set aside (the robot can't start a turn through it). Brain: own loop + Anthropic key (OpenAI later); no-key option later.

| Requirement | Status |
| --- | --- |
| Reflexes: face detection, curious following, idle look-around (Phase 4) | building |
| Wake on a face, or motion + voices; sleep after N min with nobody (Phase 4) | building |
| Brain agent with personality, tools = all controls, cost guard (Phase 5) | building |
| Speaks sentence by sentence while acting; expression rules as a safety net (Phase 5) | building |
| AI mode panel in the app (state, camera, transcript, cost) | building |
| No-key brain (local or HF realtime) | later |

## 7. Conversation: the brain

| Option | Notes | Status |
| --- | --- | --- |
| **Anthropic API key** (default, simplest): paste the key in Settings, it works | Allowed for a shop robot. Uses Claude with the camera and the action library as tools | voice loop exists (`reachy talk`); wire into the app |
| **No key** | Claude Pro/Max subscriptions may NOT power a robot that talks to customers (Anthropic's terms; see `docs/claude-brain.md`); fine only for the owner's own use via Claude Desktop/Code (`reachy mcp`). A small local model (e.g. via Ollama) is the no-key fallback for the shop: weaker, offline, free | to evaluate |
| Listen-only (no AI) | Live audio + local transcript, works without any key | to build |

## 8. Look and feel

Beautiful, simple and clean, like the robot. Calm colours, big touch targets, works on a laptop and a phone, light and dark.

## 9. Safety (fixed rule)

The servos have no feedback. Every pose goes through the collision guard; the app never offers a way around it.
