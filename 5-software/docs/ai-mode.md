# AI mode: design and contract

Owner's requirement: in the shop the robot SEES, LISTENS, SPEAKS and ACTS on its own. One **agent with the personality is the brain** and controls everything: which abilities run, when the camera looks, whom to follow, what to say, which expressions to play. MCP is set aside (the robot cannot start a turn through it). Brain = our own loop + an API key (Claude first; OpenAI later); a no-key option (local or Hugging Face realtime) is a later phase.

## Layers

```
 Reflexes (local, fast, no AI)          Brain (AI agent, ~1-2 s per turn)
 - seeing: faces -> people list         - personality from settings
 - following: body-led gaze             - gets events, decides, calls tools
 - hearing: voice activity + STT        - speaks (TTS sentence by sentence)
 - listening pose / speech wobble       - acts (emotions, dances, looks)
            \                                /
             -> ONE motion arbiter: the robot's control loop + collision guard
                layers: base gaze/idle < brain moves < speech wobble
```

## Module ownership (one owner each)

| Module | Owner | What |
| --- | --- | --- |
| `src/reachy/ai/bus.py` | presence agent | `EventBus`: `publish(event: dict)`, `subscribe(fn) -> unsubscribe`; thread-safe; events are dicts with `type` and `t` |
| `src/reachy/ai/presence.py` | presence agent | `PresenceEngine`: the reflexes and the awake/asleep state machine |
| `src/reachy/ai/brain.py` (+ `providers/`) | brain agent | `Brain`: the personality agent; LLM provider abstraction (Anthropic now, OpenAI stub) |
| `src/reachy/ai/expression.py` | brain agent | rule-based expressions while speaking (safety net) |
| `src/reachy/ai/service.py` | brain agent | `AIService`: wires bus + presence + brain + audio; start/stop |
| `/api/ai/*` endpoints in `dashboard/app.py` | brain agent | see below |
| AI mode panel in `dashboard/static/` | UI agent | see below |

## PresenceEngine (reflexes) API

```python
eng = PresenceEngine(controller, bus, camera_factory, hub, settings)  # camera_factory: the app's CameraHub
eng.start(); eng.stop()                       # stop() leaves the robot where it is
eng.state            # "asleep" | "idle" | "engaged" | "conversing"
eng.people()         # [{"id": 3, "yaw": -12.0, "pitch": 4.0, "size": 0.18, "seen_for": 2.4,
                     #   "close": True, "facing": True, "box": [x, y, w, h]}]
                     # yaw/pitch: robot frame, degrees, yaw + = robot's left, pitch + = UP (same as look());
                     # size = face width / frame width; close = size > CLOSE_SIZE (0.15);
                     # facing = frontal face (YuNet landmarks: both eyes, nose between them);
                     # box = face box in the upright frame, 0..1
eng.speaker_candidate()  # the close + facing person seen in the last 1 s (largest), or None
eng.following        # id followed now, or None;  eng.camera_on, eng.listening, eng.speaking: bools
eng.status()         # {presence, people, following, camera, listening, speaking}
# controls the brain uses (all safe to call any time; motion goes through the controller):
eng.set_following(True|False)     # face following on/off
eng.follow(person_id | "closest" | None)   # -> False if that id is not in view now
eng.look(yaw_deg, pitch_deg, hold_s=2.0)   # body-led, pitch + = up; following pauses for hold_s
eng.set_camera(True|False)        # stop the detector to save CPU (people() empties; no face/motion wake)
eng.set_listening_pose(True|False)  # still, antennas up (also on by itself while voice activity lasts)
eng.set_deaf(True|False)          # ignore the mic ("Teach me my name" is recording the owner)
eng.set_speaking(True|False)      # speech wobble layer on/off; the mic is ignored meanwhile (+0.4 s)
eng.set_conversing(True|False)    # the brain: state "conversing" (no sleep timer while on)
eng.note_interaction()            # the brain: someone talked to it (an addressed turn): sleep timer restarts
eng.stay_awake(minutes)           # no sleep for that long (the brain's stay_awake tool)
eng.wake(); eng.sleep()           # through the controller's wake_up / goto_sleep
eng.snapshot() -> bytes (JPEG)    # for the brain's "look" tool
```

Motion: gaze is streamed with `controller.stream_target()` (set_target, refused while a behaviour runs), so a brain move always wins; gaze resumes from wherever the move left the head. Every streamed pose is lifted clear of the body (`collision.lift_to_safe`) first. Asleep, nothing is streamed. `python -m reachy.ai.presence` runs the reflexes on a simulated robot with the real camera.

State machine:
- **asleep**: sleep pose. Camera at \~2 fps motion check + face check; mic voice activity. Wakes on the triggers in `wake_on` (default: its name). Optional: a face seen for >= 1 s, or motion AND voice within 3 s.
- **idle**: awake, slow look-around / breathing; faces trigger **engaged**.
- **engaged**: follows the chosen person (closest/largest, stays on them until lost 2 s, then looks where they were, then next person). Publishes `person_appeared` / `person_left`.
- **conversing**: set by the brain while a conversation is active.
- back to **asleep** after `sleep_after_min` (setting, **default 15**) in which **nobody talked to it** (no `name_called`, no `note_interaction()`, not conversing, not speaking); faces alone never keep it awake. `stay_awake(minutes)` postpones it.

**Wake word (owner):** "Hey <name>" (or the name alone) wakes it from asleep and gets its attention when awake, like Siri/Alexa. The name comes from settings and can change, so no per-word trained model: a small local recogniser (whisper tiny/base, gated by voice activity) transcribes short utterances and fuzzy-matches the name (phonetic/edit distance). Publishes `name_called {text, after}` (`after` = the words that followed, e.g. "what time is it").

**Wake on any name.** Short or unusual names come out of whisper as other words ("Cutu" -> "Q2", "cute too", "YouTube", "you too"). Four things make it reliable:
- *The hint reaches whisper.* `presence.whisper_hint(name, aliases)` puts the name (and its learned aliases) in whisper's `initial_prompt`, passed per call through `voice.transcribe`, so it also reaches the dashboard's shared model (`SharedSTT`). Before, the prompt was set only on an STT with a `PROMPT` attribute, which the shared model lacks, so whisper was told "Reachy" whatever the name. Measured with macOS voices saying "Hey Cutu" / "Cutu" (base.en, int8, this M5 Mac): old prompt -> "Hey Q2.", "Hey, YouTube.", "You too."; name prompt -> "Hey Cutu!" 12/12. The hint is now greetings only: "Hey Cutu! Hi Cutu (q2, cute too)." (aliases in the parenthesis; listing them as "q2! cute too!" made whisper echo the prompt back). The old sentence "A chat with Cutu (also written ...), a small friendly robot. Hey Cutu!" was parroted on silence ("A chat with Cutu.", each one a turn) and, on a chair scrape, as "Hey Cutu!" (a false wake). See "Speech-to-text quality" below. `hotwords` (faster-whisper >= 1.0.2, installed 1.2.1) is supported but OFF (`presence.USE_HOTWORDS`): with it, "You are cute" became "You are cutu." (a false wake). Model: base.en for waking (\~0.27 s per utterance); conversation uses the `stt_model` setting.
- *Sound matching* (`presence.match_name`): digits and letter names are read out first ("Q2" -> kyu too, "2" -> too, "QT" -> kyu tee; fillers dropped); the heard words are compared as sounds across word boundaries ("cute" + "too" = kutu): half a consonant skeleton (KATA), half a "sounded spelling" (kutu: oo/ou/ew -> u, ee/ea/ie/final y -> i, silent e, ch/sh -> X, c -> k, double letters once), each by normalised edit distance; a different first sound costs a quarter. The score needed scales with the name: <= 3 sounds 0.9, 4 sounds 0.82, 5-6 0.75, longer 0.7. Position rules are unchanged (start, after a greeting, or at the end). "Cutu": cute too / kutu / cootoo / coo too / cuttu 1.0, Q2 0.90, cutie 0.88 wake; kitty, cute, cuckoo 0.75, cool too 0.80, you too 0.56 do not.
- *Learned aliases* (settings `name_aliases`): "Teach me my name" (`ai/name_learn.py`, `POST /api/name/learn/start`, docs/app-api.md) records three tries with the same VAD, whisper and prompt, and stores the distinct transcriptions (normalised, not the name itself, not only everyday words); presence matches them like the name, fuzzily. Changing the name clears them.
- *Diagnostics*: asleep, every transcription is logged at INFO (`reachy.ai.presence`: "heard 'hey cute too' -> name score 1.00 (match)") and published as `wake_heard {text, score, matched}`; `last_heard` is in `GET /api/ai/state`. The dashboard sets `reachy.ai` to INFO, so the lines show in Dev mode's log. Settings `wake_on`: list of `"name"`, `"face"`, `"motion_voice"`; default `["name"]` (owner: seeing people is constant in a shop and does not mean they are talking to it; "face" stays an option, off).

Events published: `{"type": "presence", "state": ..., "reason"?}` (reason on wake/sleep: "name", "face", "motion_voice", "asked", "nobody talked to it"), `person_appeared {id, yaw, pitch, size, close, facing}`, `person_left {id}`, `people {people: [...]}` (1 Hz, awake), `speech_start`, `speech_end`, `name_called {text, after}`, `heard {text}` (local whisper per utterance, only while awake), `wake_heard {text, score, matched}` (asleep: every transcription and its name score). One utterance gives EITHER `name_called` (it contains the name) OR `heard`, never both. Asleep, utterances are transcribed only to look for the name (and only if "name" is in `wake_on`); nothing but `wake_heard` (and `name_called`) is published from them. Wake failures publish `error {code: "wake_failed", message}`.

## Brain

- Personality = settings (name, location, preset + custom text) -> system prompt; the prompt also explains its body, abilities and shop etiquette (short spoken replies, honest it is a robot, no personal data kept).
- **Smart replies (owner): the brain judges, not hard rules.** Two stages:
  1. A cheap local filter decides what reaches the brain: an utterance is a *candidate* if it contains the name (`name_called`), or falls in the follow-up window (`followup_s`, 20 s after the robot's last reply, that person still in view), or is spoken while a person is **close and facing the robot** (large frontal face, from presence). Distant ambient talk never leaves the laptop (cost, privacy).
  2. The brain gets each candidate with context (who is in view, whether it was named) and may answer or call `stay_silent()` (optionally with a small reaction: glance, antenna twitch). How outgoing it is comes from the personality text (presets carry an "engagement style": reserved / friendly / chatty), so behaviour is controlled through the prompt. Setting `reply_mode`: `"smart"` (default) | `"name_only"` | `"chatty"` (every utterance while awake is a candidate).
- Input events it reacts to: `name_called`, addressed `heard` (a turn), `person_appeared` (may greet; rate-limited), `person_left`, `presence` changes. It can also be idle (no call) to save cost.
- Tools (the brain's controls): `say(text)` is the reply itself; `play_emotion(name)`, `play_dance(name)`, `do(behaviour)`, `look(yaw, pitch)`, `follow(person|closest|none)`, `set_following(on)`, `look_at_scene()` -> camera image to the model, `set_camera(on)`, `listen(on)`, `go_to_sleep()`, `stay_awake(minutes)`.
- Speaking: stream the reply, speak sentence by sentence on the robot (AudioHub), speech wobble on; expression rules add small motions (question -> tilt, excitement -> antennas, end of reply -> nod) when the model chose none.
- Cost guard: max turns per minute, daily budget (settings), cheap model by default (load the `claude-api` skill for current model IDs), images only when the brain asks.
- Provider abstraction: `Provider.chat(system, messages, tools) -> stream of text/tool calls`; `AnthropicProvider` implemented; `OpenAIProvider` stubbed (key field exists).

## App endpoints (brain agent)

- `POST /api/ai/start`, `POST /api/ai/stop` (409 `no_key` without a key; presence-only mode `?brain=false` runs the reflexes without AI)
- `GET /api/ai/state` -> `{running, brain: bool, presence: state, people: [...], following: id|null, camera: bool, listening: bool, speaking: bool, turns_today, cost_today, last_heard: {text, score, matched, t}|null}`
- `WS /api/ai/events`: every bus event plus `reply {text}`, `action {name, args}`, `thinking`, `error {code, message}`
- Settings additions: `sleep_after_min` (15), `wake_on` (["name"]), `reply_mode` ("smart"), `followup_s` (20), `ai_daily_budget_usd` (2.0), `provider` ("anthropic" | "openai"), `openai_key` (write-only), `name_aliases` ([], learned by "Teach me my name").

## UI (UI agent)

The "On its own" mode (rename to "AI mode") becomes active: a big Start/Stop, a live state (Asleep / Watching / Following someone / Talking), a small view of who it sees (camera with face boxes when the camera is on), the conversation transcript with action chips, today's turns and cost, and a "Reflexes only (no AI)" switch. Manual mode stays as is.

## Speech-to-text quality

Owner's report: transcripts "A chat with Cutu." nobody said (whisper repeating its prompt, each one a turn); "what are you up to" heard as "I'm going to have you up there" (base.en, mic at 33 %); "the transcription is really bad". Three changes, measured with `tools/stt_eval.py`:

- **Guard** (`voice.guard_transcript`, on every transcript, in `WhisperSTT`): segments whisper itself calls silence (no_speech_prob > 0.6 with avg_logprob < -0.6, or > 0.9 alone), guessed (avg_logprob < -1.0) or looping (compression ratio > 2.4) go; a result that repeats the prompt (the old prompts' phrasing, the whole prompt, or 4+ words >= 75 % from it / difflib >= 0.75) goes; stock phrases ("Thank you.", "Thanks for watching!", "you", ".") and the prompt's own words ("Hey Cutu!") stay only over >= 0.25 s of Silero speech with no_speech_prob <= 0.5. Conversation runs Silero VAD inside whisper (`vad_filter`), so noise gives no text at all.
- **Hint**: greetings with the name, no sentence (above).
- **Two models** (`voice.STTPool`, shared by AI mode, Talk, Listen and name learning, each loaded on first use): asleep (and "Teach me my name") always base.en; awake conversation the `stt_model` setting, "accurate" (default) = small.en, "fast" = base.en (Settings > Advanced).

The test set: 22 shop sentences x 5 macOS voices (Samantha US, Daniel UK, Rishi / Tara / Aman Indian English) x 2 levels (the card at 100 % and about a third of that), with room echo, pink noise, 50 Hz hum and harmonics, 16-bit, through the real 48 -> 16 kHz Downsampler, Conditioner (12x) and EnergyVAD; plus 5 s of silence / noise / hum / fan straight into whisper and 30 short knocks, coughs, clatter, breaths and chair scrapes. int8 on CPU, this M5 Pro, 4 threads. "before" = old prompt, no VAD, no guard. Large models on the first three voices only (same subset in brackets for the others).

| model | WER 100 % / low | "Cutu" recognised | non-speech -> text (of 38) | latency per utterance (\~2 s) | RAM added |
|---|---|---|---|---|---|
| base.en before | 2.8 % / 3.8 % | 98 % | 5-7 | 0.27 s | \~370 MB |
| base.en after (wake) | 3.8 % / 4.8 % | 100 % | 0 | 0.27 s (2 threads 0.43 s) | \~370 MB |
| distil-small.en after | 7.8 % / 8.8 % | 45 % | 0 (35 before the guard) | 0.82 s | \~560 MB |
| **small.en after** | **1.8 % / 2.8 %** | **100 %** | **0** (10 before) | **0.95 s** (2 threads 1.5 s) | \~670 MB |
| large-v3-turbo after | [0.3 % / 0.7 %] | [92 %] | 0 | 4.7 s | \~1 GB |
| distil-large-v3 after | [4.3 % / 6.0 %] | [62 %] | 0 | 4.8 s | \~1 GB |

small.en is the default: the lowest error of the models that answer in about a second, every "Cutu" heard, no false wake. The large ones are slower than real time on a CPU. On an ordinary 4-core laptop expect roughly 2-3x the latencies above: small.en \~2-3 s a turn (pick "fast" there), base.en \~0.5-0.8 s; the process holds \~1 GB with both models loaded. Found on the way, not changed: EnergyVAD (min 0.3 s over max(0.02, 2x floor)) never cuts 15 of the 220 clips, 14 of them at the low level, mostly short ones ("Cutu", "hey Cutu", "good morning"): keep the mic input at 100 %. The eval then gives whisper the whole clip.
