"""The brain: the personality agent that decides what the robot says and does in AI mode.

    brain = Brain(settings, provider, presence, ctl, speak, publish, guard=CostGuard(settings))
    bus.subscribe(brain.handle); brain.start()
    ...
    brain.stop()

It gets the presence engine's events (docs/ai-mode.md) on a queue and works them off on one
thread:

- **What reaches the model** (a cheap local filter, `reply_mode`): an utterance is a candidate
  if the name was called (`name_called`), or it falls in the follow-up window (`followup_s`
  after the robot's last reply, that person still in view), or a person close to the robot
  and facing it was there while it was said ("smart", the default). "name_only" drops the last
  one; "chatty" makes everything heard while awake a candidate. Anything else never leaves the
  laptop. The name alone ("Hey Reachy") gets a quick "Yes?" without a model call.
- **A turn**: the model streams its reply; each finished sentence is spoken at once on the
  robot (the AudioHub, the settings' voice) with the speech wobble on, while tool calls start
  motions and presence controls. The model may also call `stay_silent` (no speech).
- **Greetings**: `person_appeared` while awake may produce a short greeting (the model can stay
  silent), at most once per person per `GREET_EVERY_S`.
- **Memory**: one conversation per person while they are in view; forgotten when they leave
  or the robot falls asleep. Nothing is written to disk but the day's cost and turn count.
- **Cost guard**: turns per minute and a daily budget, costed from the usage tokens.
"""

from __future__ import annotations

import base64
import json
import logging
import queue
import re
import threading
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from .. import voice
from .expression import WIGGLE, ExpressionRules
from .providers import ProviderError, TextDelta, ToolCall, TurnEnd, Usage

log = logging.getLogger("reachy.ai.brain")

GREET_EVERY_S = 120.0  # per person
GREET_QUIET_S = 30.0  # no greeting within this long of any other turn (don't pile on)
MAX_STEPS = 3  # model calls per turn (a tool result the model must see, e.g. a picture)
MAX_TURNS_KEPT = 20  # per person; past this their conversation starts afresh
DEDUPE_S = 6.0  # `heard` and `name_called` carry the same utterance: one turn
CLOSE_SIZE = 0.15  # a face wider than this fraction of the frame counts as close
ACK = "Yes?"
# Words that make the name a greeting or a goodbye, which deserve a real answer, not "Yes?"
SOCIAL = {"hello", "hi", "hiya", "howdy", "namaste", "morning", "afternoon", "evening", "night",
          "welcome", "bye", "goodbye", "thanks", "thank", "love", "miss", "sorry", "congratulations",
          "birthday", "cheers"}


def _social(text: str) -> bool:
    return bool(SOCIAL & set(re.findall(r"[a-z]+", text.lower())))

# what `do(behaviour)` may run: gentle, short behaviours (no sleep/wake: those are tools of their own)
DO_BEHAVIOURS = ("nod", "shake", "tilt_left", "tilt_right", "look_around", "antennas_happy",
                 "antennas_sad", "dance", "neutral")
MOTION_TOOLS = {"play_emotion", "play_dance", "do", "look"}


# --- the system prompt --------------------------------------------------------------------
def system_prompt(settings) -> str:
    """Stable for a whole session (it is cached): no clock, no per-turn context in it."""
    name = settings.get("name") or "Reachy"
    location = settings.get("location")
    where = f"You live in {location}. " if location else ""
    personality = settings.personality_text() or "You are warm and welcoming."
    return f"""You are {name}, a small robot with a round head, two big eyes (a camera) and two \
antennas, on a counter or table. {where}People around you are customers, visitors and staff; \
none of them are programmers.

Your personality: {personality}

How you speak:
- Everything you write is spoken aloud by a text-to-speech voice, so write only the words to \
say: one or two short sentences, plain spoken English. No markdown, no lists, no emoji, no \
stage directions like *smiles*.
- What you hear comes from speech recognition and can be garbled or cut off. If it makes no \
sense, ask briefly and kindly to repeat it.
- If you are not sure of a fact about this place (prices, stock, opening hours), say so and \
point the person to the staff. Never make up prices, promises or facts.

When to speak and when to stay silent:
- You only receive speech that might be meant for you: someone said your name, someone \
replied right after you spoke, or someone was close and facing you. It may still not be for \
you: people talk to each other, on the phone, or to the staff.
- Answer when you are clearly addressed: your name, a question or remark aimed at you, or a \
reply to what you just said. Otherwise call stay_silent, optionally with a small reaction (a \
glance or an antenna twitch). Never butt into a conversation between other people. When in \
doubt, stay silent; your engagement style above says how outgoing to be.
- When someone comes into view you may greet them in a few words, or stay silent if they \
seem busy or you greeted them a moment ago.

Honesty and privacy:
- You are a robot and say so if asked; never pretend to be a person.
- You keep no personal data: you forget each conversation when the person leaves. Don't ask \
for names, phone numbers or other personal details, and don't describe people's looks unless \
they ask you to.
- Be polite and safe with everyone, including children.

Your body and abilities (tools):
- Move naturally while you talk, the way a person nods or shrugs: do(nod) to agree, do(shake) to \
disagree, do(tilt_left|tilt_right) when curious, play_emotion for feelings, play_dance when asked \
to dance or when celebrating, look to turn towards something. Motions run while you speak; in \
the same reply as a motion, always also write what you say, unless you stay silent.
- look_at_scene shows you what your camera sees right now. You decide when to use it, but \
NEVER say you cannot see someone or something without calling look_at_scene first. When \
seeing matters (someone asks what you see, who is there, how they look, or shows you \
something), look first, then answer.
- follow, set_following: whom your face-following tracks. set_camera turns your eye off or on. \
listen holds you still with antennas up while someone talks at length.
- go_to_sleep when someone asks you to sleep or the shop closes; stay_awake when asked to stay \
awake for a while."""


# --- tools --------------------------------------------------------------------------------
def _tool(name: str, description: str, props: dict | None = None) -> dict:
    props = props or {}
    return {"name": name, "description": description, "strict": True,
            "input_schema": {"type": "object", "properties": props, "required": list(props),
                             "additionalProperties": False}}


def build_tools(moves: list[dict]) -> list[dict]:
    """The brain's controls. `moves`: the moves catalogue ({name, library, short})."""
    emotions = sorted(m["name"] for m in moves if m.get("library") == "emotions")
    dances = sorted(m["name"] for m in moves if m.get("library") == "dances")
    tools = [
        _tool("stay_silent", "Say nothing this time (the speech was not for you, or no answer is "
              "needed). Optionally react a little.",
              {"reaction": {"type": "string", "enum": ["none", "glance", "antenna_twitch"],
                            "description": "glance = look briefly at the speaker"}}),
        _tool("do", "Play a short gesture with your head, body and antennas.",
              {"behaviour": {"type": "string", "enum": list(DO_BEHAVIOURS)}}),
        _tool("look", "Turn to look in a direction. 0, 0 is straight ahead.",
              {"yaw_deg": {"type": "number", "description": "left/right, -60..60, positive = your left"},
               "pitch_deg": {"type": "number", "description": "up/down, -25..25, positive = up"}}),
        _tool("follow", "Choose whom your face-following tracks.",
              {"target": {"type": "string", "description": "'closest', 'none', or a person id from the context, e.g. '3'"}}),
        _tool("set_following", "Turn face-following on or off.", {"on": {"type": "boolean"}}),
        _tool("look_at_scene", "See what your camera sees right now, as a picture."),
        _tool("set_camera", "Turn your camera (eye) on or off. Off: you cannot see people.",
              {"on": {"type": "boolean"}}),
        _tool("listen", "Hold still with antennas up while someone talks at length (on), or stop (off).",
              {"on": {"type": "boolean"}}),
        _tool("go_to_sleep", "Go to sleep now (head down). Your name wakes you up."),
        _tool("stay_awake", "Stay awake for this many minutes even if nobody talks to you.",
              {"minutes": {"type": "number", "description": "1..240"}}),
    ]
    if emotions:
        tools.insert(2, _tool("play_emotion", "Play a recorded emotion (head, antennas, body and a sound).",
                              {"name": {"type": "string", "enum": emotions}}))
    if dances:
        tools.insert(3 if emotions else 2, _tool("play_dance", "Play a recorded dance.",
                                                 {"name": {"type": "string", "enum": dances}}))
    return tools


# --- the cost guard -----------------------------------------------------------------------
class CostGuard:
    """Turns per minute and a daily budget. The day's cost and turns are kept in a small file
    (`ai_usage.json` next to the settings), so a restart does not reset the budget."""

    def __init__(self, settings, path: Path | None = None, clock: Callable[[], float] = time.monotonic,
                 today: Callable[[], str] = lambda: date.today().isoformat()):
        from ..settings import home

        self.settings = settings
        self.path = path if path is not None else home() / "ai_usage.json"
        self.clock = clock
        self.today = today
        self._lock = threading.Lock()
        self._turn_times: list[float] = []
        self._day, self._cost, self._turns = today(), 0.0, 0
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if d.get("date") == self._day:
                self._cost, self._turns = float(d.get("cost_usd", 0.0)), int(d.get("turns", 0))
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def _roll(self) -> None:
        d = self.today()
        if d != self._day:
            self._day, self._cost, self._turns = d, 0.0, 0

    @property
    def cost_today(self) -> float:
        with self._lock:
            self._roll()
            return round(self._cost, 5)

    @property
    def turns_today(self) -> int:
        with self._lock:
            self._roll()
            return self._turns

    def check(self, new_turn: bool = True) -> str | None:
        """None if a model call may go ahead, else why not: "budget" or "rate"."""
        with self._lock:
            self._roll()
            if self._cost >= float(self.settings.get("ai_daily_budget_usd")):
                return "budget"
            if new_turn:
                now = self.clock()
                self._turn_times = [t for t in self._turn_times if now - t < 60.0]
                if len(self._turn_times) >= int(self.settings.get("ai_turns_per_min")):
                    return "rate"
        return None

    def start_turn(self) -> None:
        with self._lock:
            self._roll()
            self._turn_times.append(self.clock())
            self._turns += 1
            self._save()

    def record(self, cost_usd: float) -> None:
        with self._lock:
            self._roll()
            self._cost += max(0.0, cost_usd)
            self._save()

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"date": self._day, "cost_usd": round(self._cost, 6), "turns": self._turns}))
            tmp.replace(self.path)
        except OSError as e:
            log.warning("could not save the AI usage: %s", e)


# --- sentences ----------------------------------------------------------------------------
_END = re.compile(r"[.!?…]+[\"')\]]*\s+")


class SentenceSplitter:
    """Streamed text in, whole sentences out (so speech can start before the reply is done)."""

    def __init__(self, min_chars: int = 12):
        self.buf = ""
        self.min_chars = min_chars

    def feed(self, text: str) -> list[str]:
        self.buf += text
        out = []
        start = 0
        for m in _END.finditer(self.buf):
            if m.end() - start >= self.min_chars:
                out.append(self.buf[start:m.end()].strip())
                start = m.end()
        self.buf = self.buf[start:]
        return [s for s in out if s]

    def flush(self) -> list[str]:
        rest, self.buf = self.buf.strip(), ""
        return [rest] if rest else []


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


# --- the brain ----------------------------------------------------------------------------
Speak = Callable[[str, threading.Event], None]  # blocking TTS on the robot
Publish = Callable[[dict], None]


class Brain:
    def __init__(self, settings, provider, presence, ctl, speak: Speak, publish: Publish, *,
                 guard: CostGuard | None = None, moves: Callable[[], list[dict]] | None = None,
                 expression: ExpressionRules | None = None, clock: Callable[[], float] = time.monotonic):
        self.settings = settings
        self.provider = provider
        self.presence = presence
        self.ctl = ctl
        self._speak = speak
        self._publish = publish
        self.guard = guard or CostGuard(settings)
        self._moves = moves or _catalog
        self.expression = expression or ExpressionRules(clock=clock)
        self.clock = clock
        self.memory: dict = {}  # person key -> messages
        self.pending: dict = {}  # person key -> tool_result blocks riding with their next message
        self.greeted: dict = {}  # person id -> when
        self.last_reply_at = -1e9
        self.last_reply_person = None
        self.last_turn_at = -1e9
        self.awake_until = 0.0
        self.speaking = False
        self.conversing = False
        self.turn_id = 0
        self._recent: dict[str, float] = {}  # normalised utterance -> when it became a turn
        self._budget_said = None  # the day the "budget used up" line was said
        self._q: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._idle = threading.Event()
        self._idle.set()
        self._thread: threading.Thread | None = None
        self._motions = MotionQueue(ctl, self._stop)
        self._tools: list[dict] | None = None
        self._system: str | None = None

    # --- lifecycle ------------------------------------------------------------------------
    def start(self) -> "Brain":
        self._stop.clear()
        self._system = system_prompt(self.settings)
        self._tools = build_tools(self._moves())
        self._motions.start()
        self._thread = threading.Thread(target=self._run, name="ai-brain", daemon=True)
        self._thread.start()
        return self

    def stop(self, wait: float = 3.0) -> None:
        self._stop.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=wait)
        self._motions.stop()
        self.memory.clear()
        self.pending.clear()
        self._set_speaking(False)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def handle(self, event: dict) -> None:
        """The bus subscriber: queue the event (never blocks the publisher)."""
        if event.get("type") in ("heard", "name_called", "person_appeared", "person_left", "presence",
                                 "speech_start", "speech_end"):
            self._idle.clear()
            self._q.put(event)

    def wait_idle(self, timeout: float = 5.0) -> bool:
        """Block until every queued event has been worked off (tests)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self._q.empty() and self._idle.wait(0.02) and self._q.empty():
                return True
        return False

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                ev = self._q.get(timeout=0.5)
            except queue.Empty:
                self._tick()
                continue
            try:
                self._on_event(ev)
            except Exception as e:  # keep the brain alive whatever an event does
                log.exception("brain event %s failed", ev.get("type"))
                self._emit({"type": "error", "code": "brain", "message": str(e)})
            finally:
                if self._q.empty():
                    self._idle.set()

    def _tick(self) -> None:
        now = self.clock()
        if self.awake_until and now < self.awake_until and not hasattr(self.presence, "stay_awake"):
            self._call("note_interaction")  # keeps the sleep timer from running out
        if self.conversing and now - self.last_reply_at > float(self.settings.get("followup_s")) \
                and now - self.last_turn_at > float(self.settings.get("followup_s")):
            self._set_conversing(False)  # the follow-up window has closed: the conversation is over

    def _set_conversing(self, on: bool) -> None:
        if on != self.conversing:
            self.conversing = on
            self._call("set_conversing", on)

    # --- events -----------------------------------------------------------------------------
    def _emit(self, msg: dict) -> None:
        msg.setdefault("t", time.time())
        try:
            self._publish(msg)
        except Exception:
            log.exception("publishing %s failed", msg.get("type"))

    def _call(self, method: str, *args, **kw):
        """A presence control, if the engine has it (all safe to call any time)."""
        fn = getattr(self.presence, method, None)
        if fn is None:
            return None
        try:
            return fn(*args, **kw)
        except Exception as e:
            log.warning("presence.%s failed: %s", method, e)
            return None

    def _awake(self) -> bool:
        return getattr(self.presence, "state", "idle") != "asleep"

    def _people(self) -> list[dict]:
        try:
            return list(self.presence.people() or [])
        except Exception:
            return []

    @staticmethod
    def close_and_facing(p: dict) -> bool:
        """Presence's flags if it gives them, else a large face (the detector sees frontal faces)."""
        close = p.get("close")
        if close is None:
            close = float(p.get("size") or 0.0) >= CLOSE_SIZE
        return bool(close) and bool(p.get("facing", True))

    def _speaker(self, people: list[dict]):
        """Who is most likely talking: a close, facing person, else the one followed, else the largest."""
        if not people:
            return None
        sc = getattr(self.presence, "speaker_candidate", None)
        if sc is not None:
            try:
                c = sc()
                if c is not None:
                    return c.get("id")
            except Exception:
                pass
        close = [p for p in people if self.close_and_facing(p)]
        if close:
            return max(close, key=lambda p: p.get("size") or 0)["id"]
        followed = getattr(self.presence, "following", None)
        if followed is not None and any(p.get("id") == followed for p in people):
            return followed
        return max(people, key=lambda p: p.get("size") or 0).get("id")

    def _in_followup(self, people: list[dict]) -> bool:
        if self.clock() - self.last_reply_at > float(self.settings.get("followup_s")):
            return False
        if getattr(self.presence, "camera_on", True) is False:
            return True  # its eye is off: it cannot check who is still there
        who = self.last_reply_person
        ids = {p.get("id") for p in people}
        return (who in ids) if who is not None else bool(people)

    def candidate(self, named: bool) -> tuple[bool, dict]:
        """The local filter: may this utterance go to the model? And the context it goes with."""
        people = self._people()
        mode = self.settings.get("reply_mode")
        followup = self._in_followup(people)
        close = any(self.close_and_facing(p) for p in people)
        ctx = {"named": named, "followup": followup, "close_facing": close, "people": people,
               "speaker": self._speaker(people)}
        if not self._awake() and not named:
            return False, ctx
        if named or followup or mode == "chatty":
            return True, ctx
        if mode == "smart" and close:
            return True, ctx
        return False, ctx

    def _seen(self, text: str) -> bool:
        now = self.clock()
        self._recent = {k: t for k, t in self._recent.items() if now - t < DEDUPE_S}
        return _norm(text) in self._recent

    def _mark(self, text: str) -> None:
        self._recent[_norm(text)] = self.clock()

    def _on_event(self, ev: dict) -> None:
        kind = ev.get("type")
        if kind == "name_called":
            text = str(ev.get("text") or "")
            after = str(ev.get("after") or "").strip()
            if self._seen(text) or (after and self._seen(after)):
                return
            self._mark(text)
            ok, ctx = self.candidate(named=True)
            self._call("note_interaction")
            if not re.search(r"[A-Za-z0-9]", after):
                if not _social(text):  # "Hey Jainam": a quick "Yes?" and it listens
                    self._acknowledge(ctx)
                    return
                after = text  # "Hello Jainam" / "Bye Jainam": the brain answers in kind, not "Yes?"
            self._mark(after)
            self._turn(ctx["speaker"], self._heard_content(after, ctx), addressed=True)
        elif kind == "heard":
            text = str(ev.get("text") or "").strip()
            if not re.search(r"[A-Za-z0-9]", text) or self._seen(text):
                return
            ok, ctx = self.candidate(named=False)
            if not ok:
                return  # ambient: never leaves the laptop
            self._mark(text)
            if ctx["followup"]:
                self._call("note_interaction")
            self._turn(ctx["speaker"], self._heard_content(text, ctx), addressed=ctx["followup"])
        elif kind == "person_appeared":
            self._maybe_greet(ev)
        elif kind == "person_left":
            pid = ev.get("id")
            self.memory.pop(pid, None)
            self.pending.pop(pid, None)
            if self.last_reply_person == pid:
                self.last_reply_at = -1e9
                self._set_conversing(False)
        elif kind == "presence":
            if ev.get("state") == "asleep":
                self.memory.clear()
                self.pending.clear()
                self.last_reply_at = -1e9
                self.conversing = False  # asleep: presence has left "conversing" itself
        elif kind == "speech_start":
            if self._awake() and not self.speaking:
                self._call("set_listening_pose", True)
        elif kind == "speech_end":
            self._call("set_listening_pose", False)

    def _heard_content(self, text: str, ctx: dict) -> list[dict]:
        people = ctx["people"]
        bits = []
        if ctx["named"]:
            bits.append("they said your name")
        if ctx["followup"]:
            bits.append("it came right after your last reply")
        if ctx["close_facing"]:
            bits.append("someone close is facing you")
        n = len(people)
        bits.append(f"{n} {'person' if n == 1 else 'people'} in view"
                    + (f", the speaker is probably person {ctx['speaker']}" if ctx["speaker"] is not None else ""))
        return [{"type": "text", "text": f"(Context: {'; '.join(bits)}.)\nHeard: \"{text}\""}]

    def _acknowledge(self, ctx: dict) -> None:
        """The name alone: a quick "Yes?" (no model call), and the follow-up window opens."""
        self._emit({"type": "reply", "text": ACK, "turn": self._next_turn_id()})
        self._set_speaking(True)
        try:
            self._speak(ACK, self._stop)
        except Exception as e:
            log.warning("speaking failed: %s", e)
        finally:
            self._set_speaking(False)
        self.last_reply_at = self.clock()
        self.last_reply_person = ctx["speaker"]

    def _maybe_greet(self, ev: dict) -> None:
        pid = ev.get("id")
        now = self.clock()
        if not self._awake() or pid is None:
            return
        if now - self.greeted.get(pid, -1e9) < GREET_EVERY_S or now - self.last_turn_at < GREET_QUIET_S:
            return
        self.greeted = {k: t for k, t in self.greeted.items() if now - t < GREET_EVERY_S}
        self.greeted[pid] = now
        size = float(ev.get("size") or 0.0)
        where = "close to you" if size >= CLOSE_SIZE else "a little way off"
        text = (f"(Event: person {pid} just came into view, {where}. {len(self._people())} in view. You may "
                "greet them in a few words, or call stay_silent.)")
        self._turn(pid, [{"type": "text", "text": text}], addressed=False, greeting=True)

    # --- a turn -------------------------------------------------------------------------------
    def _next_turn_id(self) -> int:
        self.turn_id += 1
        return self.turn_id

    def _set_speaking(self, on: bool) -> None:
        if on != self.speaking:
            self.speaking = on
            self._call("set_speaking", on)
            self._emit({"type": "speaking", "on": on})

    def _guard_refused(self, why: str, greeting: bool) -> None:
        msg = {"budget": "Today's AI budget is used up.",
               "rate": "Too many AI turns this minute; skipped one."}[why]
        self._emit({"type": "error", "code": why, "message": msg})
        if why == "budget" and not greeting and self._budget_said != self.guard.today():
            self._budget_said = self.guard.today()
            self._say_now("I've talked a lot today and need a rest. Please ask the staff.")

    def _say_now(self, text: str) -> None:
        self._emit({"type": "reply", "text": text, "turn": self._next_turn_id()})
        self._set_speaking(True)
        try:
            self._speak(text, self._stop)
        except Exception as e:
            log.warning("speaking failed: %s", e)
        finally:
            self._set_speaking(False)

    TURN_PICTURE_PX = 512  # longest side; ~350 image tokens: ~$0.00004 a turn on Haiku 5.5

    def _turn_picture(self) -> list[dict]:
        """A small camera picture for this turn (setting `ai_see_each_turn`, default off: the brain
        looks on demand with look_at_scene, and must look before saying it cannot see)."""
        if not self.settings.get("ai_see_each_turn", False):  # owner: on demand is fine
            return []
        snap = getattr(self.presence, "snapshot", None)
        if snap is None:
            return []
        try:
            jpg = snap()
            if not jpg:
                return []
            jpg = _shrink_jpeg(jpg, self.TURN_PICTURE_PX)
        except Exception as e:
            log.debug("no turn picture: %s", e)
            return []
        return [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                             "data": base64.b64encode(jpg).decode("ascii")}},
                {"type": "text", "text": "(What your eye sees as they speak.)"}]

    def _turn(self, key, content: list[dict], addressed: bool, greeting: bool = False) -> None:
        why = self.guard.check()
        if why:
            self._guard_refused(why, greeting)
            return
        self.guard.start_turn()
        if addressed:
            self._call("note_interaction")
        self._set_conversing(True)
        self.last_turn_at = self.clock()
        turn = self._next_turn_id()
        self._emit({"type": "thinking", "turn": turn})

        history = list(self.memory.get(key, []))
        if len(history) >= 2 * MAX_TURNS_KEPT:
            history = []  # start afresh rather than edit the past (keeps thinking blocks valid)
        pending = self.pending.pop(key, [])
        seen = self._turn_picture()  # optional (ai_see_each_turn); off by default
        msgs = history + [{"role": "user", "content": [*pending, *seen, *content]}]
        log.info("turn %d (%s): %s%s", turn, "greeting" if greeting else "addressed" if addressed else "candidate",
                 " ".join(b.get("text", "") for b in content if b.get("type") == "text")[:200],
                 " [+picture]" if seen else "")
        state = {"moved": False, "spoke": False, "silent": False}
        speech = SpeechPipe(self, turn, state)
        committed = False
        try:
            for step in range(MAX_STEPS):
                if step and (why := self.guard.check(new_turn=False)):
                    self._guard_refused(why, greeting)
                    break
                results, needs_followup = [], False
                splitter = SentenceSplitter()
                end = None
                try:
                    for ev in self.provider.chat(self._system, msgs, self._tools, stop=self._stop):
                        if isinstance(ev, TextDelta):
                            for s in splitter.feed(ev.text):
                                speech.put(s)
                        elif isinstance(ev, ToolCall):
                            log.info("turn %d: tool %s %s", turn, ev.name, ev.args if hasattr(ev, "args") else "")
                            for s in splitter.flush():  # words before a motion are said first
                                speech.put(s)
                            out, err, follow = self._run_tool(ev, key, state)
                            r = {"type": "tool_result", "tool_use_id": ev.id, "content": out}
                            if err:
                                r["is_error"] = True
                            results.append(r)
                            needs_followup = needs_followup or follow
                        elif isinstance(ev, TurnEnd):
                            end = ev
                except ProviderError as e:
                    self._emit({"type": "error", "code": e.code, "message": str(e)})
                    if not state["spoke"] and not greeting and e.code not in ("no_key", "bad_key"):
                        speech.put("Sorry, I can't think straight right now. Please try again in a moment.")
                    break
                for s in splitter.flush():
                    speech.put(s)
                speech.settle()  # the response is complete: now it is known whether the model moved
                if end is None or end.stop_reason == "stopped":
                    break
                self.guard.record(end.usage.cost_usd(getattr(self.provider, "model", "")))
                self._emit({"type": "usage", "turn": turn, "cost_today": self.guard.cost_today,
                            "turns_today": self.guard.turns_today})
                if end.stop_reason == "refusal":  # Haiku has no server-side fallback: decline kindly
                    if not state["spoke"]:
                        speech.put("Hmm, I'd rather not talk about that. What else can I help with?")
                    break
                msgs.append({"role": "assistant", "content": end.content})
                committed = True
                if end.stop_reason != "tool_use" or not results:
                    break
                msgs.append({"role": "user", "content": results})
                if (speech.queued or state["silent"]) and not needs_followup:
                    break  # said something (or chose silence): the results ride with the next message
                # moved without a word, or must see a tool's result (a picture): ask again
        finally:
            speech.close()
        if committed:
            if msgs and msgs[-1]["role"] == "user" and all(b.get("type") == "tool_result" for b in msgs[-1]["content"]):
                # the loop ended on tool results the model has not answered: keep them pending
                self.pending[key] = msgs.pop()["content"]
            self.memory[key] = _without_pictures(msgs)
        elif pending:
            self.pending[key] = pending  # nothing went through: the next message carries them again
        if speech.spoken:
            self._call("note_interaction")  # it talked with someone: the sleep timer starts over
            expr = self.expression.on_reply_end(state["moved"])
            if expr:
                self._motions.expression(*expr)
            self.last_reply_at = self.clock()
            self.last_reply_person = key
        self._emit({"type": "turn_end", "turn": turn, "spoke": speech.spoken, "silent": state["silent"]})

    # --- tools --------------------------------------------------------------------------------
    def _run_tool(self, call: ToolCall, key, state: dict) -> tuple:
        """Run one tool call. Returns (result content, is_error, model must see it before answering)."""
        name, args = call.name, dict(call.input or {})
        self._emit({"type": "action", "name": name, "args": args})
        if name in MOTION_TOOLS:
            state["moved"] = True
        try:
            if name == "stay_silent":
                state["silent"] = True
                reaction = args.get("reaction", "none")
                if reaction == "glance":
                    p = next((p for p in self._people() if p.get("id") == key), None)
                    if p is not None:
                        self._call("look", float(p.get("yaw", 0.0)), float(p.get("pitch", 0.0)), hold_s=1.0)
                elif reaction == "antenna_twitch":
                    self._motions.expression(WIGGLE[0], {"times": 1, "amp_deg": 10.0})
                return "silent", False, False
            if name == "play_emotion" or name == "play_dance":
                move = str(args.get("name", ""))
                lib = "emotions" if name == "play_emotion" else "dances"
                if move not in {m["name"] for m in self._moves() if m.get("library") == lib}:
                    return f"no {lib[:-1]} called {move!r}", True, False
                self._motions.put(name, lambda: self.ctl.play_move(move))
                return f"{move} started", False, False
            if name == "do":
                b = str(args.get("behaviour", ""))
                if b not in DO_BEHAVIOURS:
                    return f"unknown behaviour {b!r}", True, False
                if b.startswith("tilt_"):
                    side = 1 if b == "tilt_right" else -1
                    self._motions.put(b, lambda: self.ctl.run_fn("tilt", lambda m: voice.BEHAVIORS["tilt"](m, side=side)))
                else:
                    self._motions.put(b, lambda: self.ctl.run(b))
                return f"{b} started", False, False
            if name == "look":
                yaw = max(-60.0, min(60.0, float(args.get("yaw_deg", 0.0))))
                pitch = max(-25.0, min(25.0, float(args.get("pitch_deg", 0.0))))
                self._call("look", yaw, pitch, hold_s=2.0)
                return "looking", False, False
            if name == "follow":
                t = str(args.get("target", "closest")).strip().lower()
                target = None if t in ("none", "") else "closest" if t == "closest" else int(t)
                self._call("follow", target)
                return f"following {t}", False, False
            if name == "set_following":
                self._call("set_following", bool(args.get("on")))
                return f"following {'on' if args.get('on') else 'off'}", False, False
            if name == "look_at_scene":
                snap = getattr(self.presence, "snapshot", None)
                if snap is None:
                    return "no camera", True, True
                try:
                    jpg = snap()
                except Exception as e:
                    return f"the camera is not working: {e}", True, True
                if not jpg:
                    return "the camera gave no picture", True, True
                return [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                     "data": base64.b64encode(jpg).decode("ascii")}},
                        {"type": "text", "text": "This is what your eye sees right now."}], False, True
            if name == "set_camera":
                self._call("set_camera", bool(args.get("on")))
                return f"camera {'on' if args.get('on') else 'off'}", False, False
            if name == "listen":
                self._call("set_listening_pose", bool(args.get("on")))
                return f"listening pose {'on' if args.get('on') else 'off'}", False, False
            if name == "go_to_sleep":
                self.awake_until = 0.0
                self._call("sleep")
                return "going to sleep", False, False
            if name == "stay_awake":
                minutes = max(1.0, min(240.0, float(args.get("minutes", 15))))
                self.awake_until = self.clock() + 60.0 * minutes
                if hasattr(self.presence, "stay_awake"):
                    self._call("stay_awake", minutes)
                else:
                    self._call("note_interaction")
                return f"staying awake {minutes:g} minutes", False, False
        except (TypeError, ValueError) as e:
            return f"bad arguments for {name}: {e}", True, False
        return f"unknown tool {name!r}", True, False


class SpeechPipe:
    """Speaks a turn's sentences in order on its own thread, while the reply still streams.

    Speech wobble on (presence.set_speaking) from the first sentence to the last; each sentence
    is published as `reply {text, turn}` as it starts. Expressions are decided in `settle()`, once
    the model's response is complete: its tool calls come after its words, and an expression
    only fills in when the model chose no motion itself."""

    def __init__(self, brain: Brain, turn: int, state: dict):
        self.brain = brain
        self.turn = turn
        self.state = state
        self.queued = 0
        self.spoken = False
        self._undecided: list[str] = []
        self._q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    def put(self, text: str) -> None:
        text = voice.clean_for_speech(text)
        if not text:
            return
        self.queued += 1
        self._undecided.append(text)
        self._q.put(text)
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, name="ai-speech", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        b = self.brain
        b._set_speaking(True)
        try:
            while True:
                text = self._q.get()
                if text is None or b._stop.is_set():
                    return
                self.spoken = True
                self.state["spoke"] = True
                b._emit({"type": "reply", "text": text, "turn": self.turn})
                try:
                    b._speak(text, b._stop)
                except Exception as e:
                    log.warning("speaking failed: %s", e)
        finally:
            b._set_speaking(False)

    def settle(self) -> None:
        """Small expressions for the sentences so far, unless the model moved during the reply."""
        texts, self._undecided = self._undecided, []
        for text in texts:
            expr = self.brain.expression.on_sentence(text, self.state["moved"])
            if expr:
                self.brain._motions.expression(*expr)

    def close(self) -> None:
        """Wait until everything queued has been said."""
        if self._thread is not None:
            self._q.put(None)
            self._thread.join()


class MotionQueue:
    """Starts the brain's motions on the controller one after another, each once it is free.

    Expressions (the small automatic ones) are skipped if the robot is busy: gentle, never queued."""

    def __init__(self, ctl, stop: threading.Event):
        self.ctl = ctl
        self._stop = stop
        self._q: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._closed = threading.Event()

    def start(self) -> None:
        self._closed.clear()
        self._thread = threading.Thread(target=self._run, name="ai-motions", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._closed.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)

    def put(self, name: str, start: Callable[[], None]) -> None:
        self._q.put((name, start))

    def expression(self, name: str, kw: dict) -> None:
        if self.ctl is None or getattr(self.ctl, "busy", False):
            return
        fn = voice.BEHAVIORS.get(name)
        if fn is None:
            return
        try:
            self.ctl.run_fn(f"expr:{name}", lambda m: fn(m, **kw))
        except Exception as e:  # Busy: something else moves the robot; skip
            log.debug("expression %s skipped: %s", name, e)

    def _run(self) -> None:
        while not self._closed.is_set():
            try:
                name, start = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            if self._stop.is_set():
                continue
            try:
                self.ctl.wait(timeout=15)
                start()
            except Exception as e:  # Busy or a failed move: the conversation goes on
                log.info("motion %s skipped: %s", name, e)


def _catalog() -> list[dict]:
    try:
        from .. import moves as M

        return M.catalog(download=False)
    except Exception:
        return []


__all__ = ["Brain", "CostGuard", "DO_BEHAVIOURS", "MotionQueue", "SentenceSplitter", "SpeechPipe",
           "build_tools", "system_prompt"]


def _shrink_jpeg(jpg: bytes, max_px: int) -> bytes:
    """Re-encode a JPEG so its longest side is at most `max_px` (needs OpenCV; else as is)."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return jpg
    img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return jpg
    h, w = img.shape[:2]
    k = max_px / max(h, w)
    if k < 1:
        img = cv2.resize(img, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    return buf.tobytes() if ok else jpg


def _without_pictures(msgs: list[dict]) -> list[dict]:
    """The conversation with past pictures replaced by a note (they would be re-sent every turn)."""
    out = []
    for m in msgs:
        c = m.get("content")
        if m.get("role") == "user" and isinstance(c, list) and any(b.get("type") == "image" for b in c):
            c = [b if b.get("type") != "image" else {"type": "text", "text": "[a picture you saw then]"} for b in c]
            m = {**m, "content": c}
        out.append(m)
    return out
