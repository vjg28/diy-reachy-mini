# App API contract (v2)

The browser app (`src/reachy/dashboard/static/`) talks only to these endpoints. Backend: `src/reachy/dashboard/app.py` + modules. Existing endpoints keep working unchanged: `GET /api/limits`, `GET /api/info`, `POST /api/pose`, `POST /api/behavior/{name}`, `POST /api/neutral`, `POST /api/stop`, `POST /api/say {text}`, `GET /api/moves`, `POST /api/moves/{name}?speed=&sound=`.

## Status (polled every \~1 s)

`GET /api/status` (existing fields stay) adds:

```json
{
  "connected": true,                 // servo board on USB and answering
  "power": "on" | "off" | "unknown", // the robot's 5 V switch (power monitor, below)
  "power_checked_at": 1732280000.0,  // unix time of the last probe
  "state": "asleep" | "waking" | "awake" | "busy" | "disconnected",
  "running": "move:amazed1" | null,
  "devices": {"sound_card": true, "camera": true, "board": true},
  "listening": false, "talking": false
}
```

`POST /api/power/check` probes now; returns `{"power": ..., "ratio": 9100.0, "checked_at": ..., "skipped": false}` (`skipped`: a move or the speaker was busy, nothing measured; `ratio`: how strongly the tone was heard, \~2-9 off, 80-140 on at 19 kHz amp 0.1; threshold 30; `null` when the probe failed). One call can confirm on, but not off (that takes probes over a minute). `POST /api/wake`, `POST /api/sleep`: wake up / go to sleep (behaviours); each stops whatever runs first. The power reading never blocks them. In simulation (`reachy dashboard --sim`) the monitor does not probe by itself (`power` stays `"unknown"` until `POST /api/power/check`).

Power monitor: display only by default (owner). Every \~20 s, when no move or behaviour runs, the speaker is free and neither has been in use for 5 s, play a 0.25 s 19 kHz tone (amplitude 0.1) on the robot's card and listen on its mic; tone heard = power on. Each probe is on (ratio >= 30), off (< 10) or unknown: a failed probe (an exception or PortAudio error, an empty, short, all-zero or near-silent recording, a ratio of 0) and an ambiguous ratio (10-30) are unknown and never count. Going on takes 2 on probes in a row; going off takes 3 or more consecutive off probes spanning at least 60 s and, while the robot is awake, no move in the last 60 s and no speech or move sound in the last 10 s. Three failed probes in a row reopen the sound card's streams. The reading sets `power` in the status and the pill; it does not move the robot. Only with the setting `power_actions` (default false, experimental) does a confirmed off send the robot to its sleep pose at `goto_sleep`'s own pace (never while a move runs, nor within 60 s of one) and an off -> on wake it up (when `auto_wake` is on).

## Settings (first-run pop-up and Settings page)

`GET /api/settings` ->
```json
{"first_run_done": false, "name": "Reachy", "location": "", "personality_preset": "friendly",
 "personality": "", "voice": "Samantha", "api_key_set": false, "auto_wake": true, "power_actions": false,
 "presets": [{"id": "friendly", "label": "Friendly greeter", "text": "..."}, ...]}
```
`PUT /api/settings` with any subset of the writable fields; `api_key` is write-only (never returned; `api_key_set` tells if one is stored; `""` or `null` clears it). Stored in `~/.reachy/settings.json` (chmod 600). Read-only fields sent back (`presets`, `api_key_set`) are ignored; a bad value gets 422 `{"detail": "..."}`. `personality_preset` is one of the presets' ids (`friendly`, `playful`, `calm`, `shop`) or `"custom"`; `personality` is extra free text added to the preset's (or used alone with `"custom"`). `name_aliases` (default `[]`): how speech-to-text writes the name in the owner's voice ("Cutu" -> `["cute too", "q2"]`), learned by "Teach me my name" (below); lower case, no punctuation, at most 8. They wake the robot like the name. Changing `name` clears them unless the same request sets `name_aliases` too. `GET /api/voices` -> `[{"name": "Samantha", "lang": "en_US", "sample": "..."}]`; `POST /api/voices/try {voice}` speaks a short line on the robot (404 unknown voice, 409 speaker busy).

## Camera

`GET /api/camera.mjpg`: multipart MJPEG of the robot's eye, upright, \~10 fps, 640 px wide (503 with a JSON error if no camera: `{"error": "no_camera", "detail": "..."}`). `GET /api/camera.jpg`: one frame. Use the MJPEG URL directly as an `<img src>`.

## Listen (no AI needed)

`WS /api/listen`: server pushes JSON messages:
- `{"type": "audio", "rate": 16000, "pcm16": "<base64 mono int16>"}` every \~100 ms (play in the browser with Web Audio)
- `{"type": "level", "rms": 0.02}`
- `{"type": "transcript", "text": "...", "final": true}` (local whisper, per utterance)
- `{"type": "error", "code": "no_mic" | "no_stt", "message": "..."}` (`no_stt`: audio keeps flowing, only transcripts stop) Closing the socket stops listening. The page sends nothing.

## Talk (needs an API key; local fallback later)

`POST /api/talk/start`, `POST /api/talk/stop`. `WS /api/talk/events` pushes `{"type": "heard"|"reply"|"action"|"state"|"error", ...}`. The conversation uses the settings (name, location, personality, voice) and the action library (behaviours, emotions, dances, look, a camera snapshot) as tools. Without a key: `POST /api/talk/start` answers 409 `{"ok": false, "type": "error", "code": "no_key", "detail": "..."}` and the event socket gets `{"type":"error","code":"no_key","message":"..."}`. `POST /api/talk/start` otherwise answers `{"ok": true, "talking": true}`; `/stop` `{"ok": true, ...}`.

Events (the socket first sends the current state):
- `{"type": "state", "state": "starting" | "listening" | "thinking" | "speaking" | "stopped"}`
- `{"type": "heard", "text": "..."}` what the robot understood
- `{"type": "reply", "text": "..."}` what it says (each sentence group as it is spoken)
- `{"type": "action", "name": "nod" | "play_move" | "look" | "look_with_camera" | ..., "args": {...}}`
- `{"type": "error", "code": "no_key" | "no_mic" | "no_stt" | "brain", "message": "..."}` Saying "goodbye" ends the conversation (state `stopped`).

## Teach me my name (no AI needed)

The robot records the owner saying its name three times and learns how local whisper writes it, so wake-on-name works for short or unusual names.

- `POST /api/name/learn/start` with an optional body `{"name": "Cutu"}` (default: the saved name; first-run setup sends the name being typed) -> `{"ok": true, "running": true, "step", "attempt", "total": 3, "say", "name", "heard": [], "aliases": [...]}`. 409 `{"code": "busy"}` while a session runs, 409 `{"code": "talk_running"}` during Manual Talk, 422 for a name over 40 characters. While it runs, AI mode's hearing is paused (no waking, no replies).
- `POST /api/name/learn/stop` cancels; nothing is saved. -> the state.
- `GET /api/name/learn` -> the state (as above; `heard` lists every try so far).
- `WS /api/name/learn/events`: first `{"type": "name_learn", "step": "state", "state": {...}}`, then `{"type": "name_learn", "step": ...}`: `start {name, total}`, `wait` (the mic settles), `listen {attempt, total, say}` (light green: say "Hey Cutu", then "Cutu", then "Hey Cutu"), `speech {attempt}`, `transcribing {attempt}`, `heard {attempt, text, alias, score, matched, kept, note}`, `missed {attempt, note}` (nothing within 8 s), `done {aliases, added, saved}`, `stopped`, `error {code: "no_mic" | "no_stt" | "save_failed" | "failed", message}`.

Each try is cut by the same voice-activity detector and transcribed by the same whisper with the same prompt (the name and its aliases) as AI mode uses while asleep. `alias` is the text with punctuation, fillers and the greeting removed; it is kept unless it is the name itself, more than 4 words, only everyday words ("you too") or nothing like the name. `matched`: the name alone already wakes it on that text; `score`: that match's 0..1 score. Kept aliases are saved (newest first, merged with the old ones) when the session ends; with a typed `name` that differs from the saved one, the name is saved with them.

## Dev mode

`GET /api/dev` ->
```json
{"firmware_version": 2,                 // board.version (null in simulation)
 "simulated": false,
 "loop_hz": 50.0,                       // the control loop's measured rate
 "loop_jitter_ms": 0.8,                 // p95 of |tick interval - target|
 "loop_target_hz": 50.0,
 "power_probe": {"state": "on", "ratio": 120.0, "result": "on", "at": 1732280000.0, "threshold": 30.0,
                 "ambiguous_below": 10.0, "pending_on": 0, "pending_off": 0, "failures_in_a_row": 0,
                 "skipped": 4, "reopens": 0, "actions": false,
                 "history": [{"at": 1732279980.0, "ratio": null, "result": "unknown", "failed": true,
                              "why": "empty recording"}, ...]},  // the last 10 probes
 "clearance_mm": 12.3, "min_gap_mm": 3.0,  // real head-to-body gap of the commanded pose
 "calibration": {"path": ".../calibration.json", "home_us": [6], "lower_sign": [6],
                 "channel_of_arm": [6], "yaw_home_us": 1500, "yaw_sign": 1,
                 "antenna_home_us": [2], "antenna_sign": [2], "us_per_deg": 11.1,
                 "head_trim": [6], "clearance_offset_mm": 17.0},
 "audio_devices": {"input": "USB Audio Device", "output": "USB Audio Device", "mic_open": true,
                   "speaker_busy": false},  // input/output null until first used
 "camera_index": 0, "camera_open": true,    // open only while someone watches
 "log": [{"t": 1732280000.1, "level": "INFO", "logger": "reachy.power", "msg": "power: off -> on"}]}
```
`log` holds the last 20 lines of the `reachy` loggers (INFO and up).
