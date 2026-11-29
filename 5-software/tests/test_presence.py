"""AI mode reflexes (reachy.ai.presence) and the event bus, with fakes and the simulated robot.

Never the real robot: the state machine runs on a fake controller, motion on ReachyMini(sim=True).
Time is a fake clock: every timed method takes `now`.
"""

from __future__ import annotations

import math
import threading
import time

import numpy as np
import pytest

from reachy import ReachyMini
from reachy import collision as C
from reachy.ai import presence as PR
from reachy.ai.bus import EventBus
from reachy.ai.presence import PresenceEngine, facing_score, find_name, wake_triggers
from reachy.dashboard.controller import Controller
from reachy.robot import Limits
from reachy.vision import Face

W, H = 108, 192  # a small upright frame (the real one is 1080 x 1920; the maths scales)


# --- fakes -----------------------------------------------------------------------------------
class Clock:
    def __init__(self, t: float = 1000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


class FakeMini:
    limits = Limits()


class FakeController:
    """The controller's surface presence uses, recording what it is asked."""

    def __init__(self, asleep: bool = True):
        self.mini = FakeMini()
        self.asleep = asleep
        self.busy = False
        self.calls: list[str] = []
        self.streamed: list[tuple] = []

    def wake(self):
        self.calls.append("wake")
        self.asleep = False

    def sleep(self):
        self.calls.append("sleep")
        self.asleep = True

    def pose(self):
        return {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0, "body_yaw": 0,
                "antenna_right": 0, "antenna_left": 0}

    def stream_target(self, head=None, antennas=None, body_yaw=None):
        if self.busy:
            return False
        self.streamed.append((head, antennas, body_yaw))
        return True


def face(cx: float, cy: float, w: float, frontal: bool = True) -> Face:
    """A synthetic detection centred at (cx, cy) px, w px wide, with YuNet-like landmarks."""
    x, y = cx - w / 2, cy - w / 2
    ey = y + 0.4 * w
    if frontal:
        lm = ((x + 0.3 * w, ey), (x + 0.7 * w, ey), (cx, y + 0.6 * w), (x + 0.35 * w, y + 0.8 * w),
              (x + 0.65 * w, y + 0.8 * w))
    else:  # profile: eyes bunched up, nose beyond them
        lm = ((x + 0.15 * w, ey), (x + 0.25 * w, ey), (x + 0.05 * w, y + 0.6 * w), (x + 0.1 * w, y + 0.8 * w),
              (x + 0.2 * w, y + 0.8 * w))
    return Face(x, y, w, w, 0.9, lm)


def make(settings=None, asleep=True, ctl=None):
    clk = Clock()
    bus = EventBus()
    ctl = ctl or FakeController(asleep=asleep)
    eng = PresenceEngine(ctl, bus, None, None, settings if settings is not None else {}, clock=clk,
                         rng=__import__("random").Random(1))
    eng._state = "asleep" if ctl.asleep else "idle"
    return eng, bus, ctl, clk


def types(bus, since=0):
    return [e["type"] for e in bus.recent()[since:]]


def feed_faces(eng, clk, faces_fn, seconds, fps=10.0):
    """Advance the clock, giving the engine a frame of faces (and a motion tick) every 1/fps."""
    end = clk.t + seconds
    while clk.t < end - 1e-9:
        clk.t += 1.0 / fps
        eng.process_faces(faces_fn(clk.t), (H, W), clk.t)
        eng.tick(clk.t)


# --- the bus ---------------------------------------------------------------------------------
def test_bus_publishes_to_subscribers_with_a_time_and_unsubscribes():
    bus = EventBus()
    got, other = [], []
    unsub = bus.subscribe(got.append)
    bus.subscribe(lambda e: (_ for _ in ()).throw(RuntimeError("bad subscriber")))  # isolated
    bus.subscribe(other.append)
    ev = bus.publish({"type": "presence", "state": "idle"})
    assert got == [ev] and other == [ev] and isinstance(ev["t"], float)
    unsub()
    bus.publish({"type": "x"})
    assert len(got) == 1 and len(other) == 2
    assert [e["type"] for e in bus.recent(type="x")] == ["x"]
    with pytest.raises(ValueError):
        bus.publish({"state": "no type"})


def test_bus_is_thread_safe():
    bus = EventBus(history=10000)
    n = []
    bus.subscribe(lambda e: n.append(1))
    ts = [threading.Thread(target=lambda: [bus.publish({"type": "x"}) for _ in range(200)]) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(n) == 1600 and len(bus.recent()) == 1600


# --- the name --------------------------------------------------------------------------------
@pytest.mark.parametrize("text,after", [
    ("Hey Reachy", ""), ("Reachy", ""), ("Reachy!", ""), ("Hey, Reachy. How are you?", "How are you"),
    ("Hey Richie, what time is it?", "what time is it"), ("hi ritchie", ""), ("okay reachy dance for me", "dance for me"),
    ("Hello Reechy", ""), ("thanks reachy", ""), ("Hey Ree Chee, look here", "look here"),
])
def test_name_variants_are_heard(text, after):
    assert find_name(text, "Reachy") == after


@pytest.mark.parametrize("text", [
    "I want to reach the shelf", "that is peachy", "are you ready", "Ready?", "really nice",
    "my reachy robot is cool", "hey peachy", "teach me", "the beach is nice", "hey there",
])
def test_similar_words_do_not_count_as_the_name(text):
    assert find_name(text, "Reachy") is None


def test_the_name_comes_from_the_settings_and_can_be_anything():
    assert find_name("Hey Pickles, sing", "Pickles") == "sing"
    assert find_name("hey tickles", "Pickles") is None
    assert find_name("Hey Mr Pickles come here", "Mr Pickles") == "come here"
    assert find_name("hey mister pickles", "Mr Pickles") == ""
    assert find_name("hey bob", "Bob") == "" and find_name("hey rob", "Bob") is None


def test_wake_on_parses_lists_and_the_old_string():
    assert wake_triggers(None) == {"name"}
    assert wake_triggers(["name", "face", "bogus"]) == {"name", "face"}
    assert wake_triggers("face_or_motion_voice") == {"face", "motion_voice"}
    assert wake_triggers([]) == set()


# --- faces: close, facing, speaker candidate -------------------------------------------------
def test_facing_from_landmarks():
    assert facing_score(face(50, 80, 30)) == 1.0
    assert facing_score(face(50, 80, 30, frontal=False)) == 0.0
    assert facing_score(Face(0, 0, 10, 10)) is None  # no landmarks (Haar)


def test_people_report_close_and_facing_and_the_speaker_candidate():
    eng, bus, ctl, clk = make(asleep=False)
    near = W * 0.25  # wider than CLOSE_SIZE of the frame
    far = W * 0.08
    feed_faces(eng, clk, lambda t: [face(30, 90, near), face(80, 90, far)], 0.5)
    ppl = {p["size"] > PR.CLOSE_SIZE: p for p in eng.people()}
    assert ppl[True]["close"] and ppl[True]["facing"] and not ppl[False]["close"]
    assert eng.speaker_candidate()["id"] == ppl[True]["id"]
    ev = bus.recent(type="people")[-1]["people"] if bus.recent(type="people") else None
    assert ev is None or all("close" in p and "facing" in p for p in ev)
    # turned away: not a candidate
    feed_faces(eng, clk, lambda t: [face(30, 90, near, frontal=False), face(80, 90, far)], 0.5)
    assert eng.speaker_candidate() is None
    # only far faces: nobody
    feed_faces(eng, clk, lambda t: [face(30, 90, far)], 0.3)
    assert all(not p["close"] for p in eng.people() if p["size"] < PR.CLOSE_SIZE)
    # close and facing but not seen for over a second: nobody
    eng2, _, _, clk2 = make(asleep=False)
    feed_faces(eng2, clk2, lambda t: [face(30, 90, near)], 0.5)
    assert eng2.speaker_candidate() is not None
    clk2.t += 1.2
    assert eng2.speaker_candidate() is None


# --- tracking --------------------------------------------------------------------------------
def test_ids_are_stable_while_people_move():
    eng, bus, ctl, clk = make(asleep=False)
    feed_faces(eng, clk, lambda t: [face(30 + 20 * math.sin(t), 90, 20), face(80, 100 + 10 * math.cos(t), 18)], 3.0)
    ids = sorted(p["id"] for p in eng.people())
    assert len(ids) == 2
    feed_faces(eng, clk, lambda t: [face(30 + 20 * math.sin(t), 90, 20), face(80, 100 + 10 * math.cos(t), 18)], 2.0)
    assert sorted(p["id"] for p in eng.people()) == ids
    appeared = [e["id"] for e in bus.recent(type="person_appeared")]
    assert sorted(appeared) == ids  # announced once each
    # a short gap (< 2 s) keeps the id; a long one gives a new person
    feed_faces(eng, clk, lambda t: [face(30, 90, 20)], 0.2)
    feed_faces(eng, clk, lambda t: [], 1.0)
    feed_faces(eng, clk, lambda t: [face(31, 90, 20)], 0.3)
    assert ids[0] in [p["id"] for p in eng.people()]
    feed_faces(eng, clk, lambda t: [], 2.5)
    feed_faces(eng, clk, lambda t: [face(31, 90, 20)], 0.3)
    assert [p["id"] for p in eng.people()] and ids[0] not in [p["id"] for p in eng.people()]
    assert ids[0] in [e["id"] for e in bus.recent(type="person_left")]


# --- the state machine -----------------------------------------------------------------------
def test_every_state_transition():
    eng, bus, ctl, clk = make(asleep=True)
    assert eng.state == "asleep"
    # asleep -> idle: the name
    eng.handle_text("Hey Reachy", clk.t)
    assert eng.state == "idle" and ctl.calls == ["wake"]
    assert bus.recent(type="name_called")[-1]["after"] == ""
    # idle -> engaged: a face
    feed_faces(eng, clk, lambda t: [face(54, 96, 20)], 0.5)
    assert eng.state == "engaged" and bus.recent(type="person_appeared")
    # engaged -> conversing -> engaged (the brain)
    eng.set_conversing(True)
    assert eng.state == "conversing"
    eng.set_conversing(False)
    assert eng.state == "engaged"
    # engaged -> idle: the face is gone for 2 s
    feed_faces(eng, clk, lambda t: [], 2.5)
    assert eng.state == "idle" and bus.recent(type="person_left")
    # idle -> asleep (asked), asleep -> idle (asked)
    eng.sleep()
    assert eng.state == "asleep" and ctl.calls[-1] == "sleep"
    assert eng.wake() and eng.state == "idle" and ctl.calls[-1] == "wake"
    # conversing -> asleep (asked)
    eng.set_conversing(True)
    eng.sleep()
    assert eng.state == "asleep"
    states = [e["state"] for e in bus.recent(type="presence")]
    assert states == ["idle", "engaged", "conversing", "engaged", "idle", "asleep", "idle", "conversing", "asleep"]


def test_asleep_by_default_only_the_name_wakes_it():
    eng, bus, ctl, clk = make(asleep=True)  # wake_on default: ["name"]
    feed_faces(eng, clk, lambda t: [face(54, 96, 30)], 3.0, fps=2)
    assert eng.state == "asleep" and ctl.calls == []
    eng.handle_text("what a nice robot", clk.t)  # not its name: nothing (and no heard while asleep)
    assert eng.state == "asleep" and not bus.recent(type="heard")
    eng.handle_text("Hey Reachy, what's your name?", clk.t)
    assert eng.state != "asleep" and ctl.calls == ["wake"]
    assert bus.recent(type="name_called")[-1]["after"] == "what's your name"


def test_name_does_not_wake_when_not_in_wake_on():
    eng, bus, ctl, clk = make({"wake_on": ["face"]}, asleep=True)
    eng.handle_text("Hey Reachy", clk.t)
    assert eng.state == "asleep" and not bus.recent(type="name_called")


def test_wake_on_face_needs_one_second():
    eng, bus, ctl, clk = make({"wake_on": ["face"]}, asleep=True)
    feed_faces(eng, clk, lambda t: [face(54, 96, 30)], 0.5, fps=2)
    assert eng.state == "asleep"
    feed_faces(eng, clk, lambda t: [face(54, 96, 30)], 1.0, fps=2)
    assert eng.state == "engaged" and ctl.calls == ["wake"]  # awake, and already following the face
    assert [e.get("reason") for e in bus.recent(type="presence")][0] == "face"


def _loud(n, amp=0.3):
    return (amp * np.sin(2 * np.pi * 300 * np.arange(n) / 16000)).astype(np.float32)


def _quiet(n):
    return (0.001 * np.random.default_rng(0).standard_normal(n)).astype(np.float32)


def feed_audio(eng, clk, blocks):
    for b in blocks:
        clk.t += len(b) / 16000
        eng.process_audio(b, clk.t)


def test_wake_on_motion_and_voice_within_3_s():
    eng, bus, ctl, clk = make({"wake_on": ["motion_voice"]}, asleep=True)
    dark, bright = np.zeros((H, W, 3), np.uint8), np.full((H, W, 3), 200, np.uint8)
    eng.process_frame(dark, clk.t, faces=[])
    eng.process_frame(bright, clk.t, faces=[])  # motion
    clk.t += 5.0  # voice too late
    feed_audio(eng, clk, [_quiet(320)] * 25 + [_loud(320)] * 10)
    assert "speech_start" in types(bus) and eng.state == "asleep"
    feed_audio(eng, clk, [_quiet(320)] * 60)
    eng.process_frame(dark, clk.t, faces=[])  # motion, then voice within 3 s
    clk.t += 1.0
    feed_audio(eng, clk, [_loud(320)] * 10)
    assert eng.state == "idle" and bus.recent(type="presence")[-1]["reason"] == "motion_voice"


def test_asleep_only_utterances_are_transcribed_and_only_for_the_name():
    eng, bus, ctl, clk = make(asleep=True)
    feed_audio(eng, clk, [_quiet(320)] * 25 + [_loud(320)] * 30 + [_quiet(320)] * 60)
    assert eng._stt_q.qsize() == 1  # one utterance queued for the name check
    utt, _ = eng._stt_q.get_nowait()
    eng._stt = lambda audio: "Hey Reachy, good morning"
    assert eng.handle_utterance(utt, clk.t) == "Hey Reachy, good morning"
    assert eng.state == "idle" and bus.recent(type="name_called")[-1]["after"] == "good morning"
    # no name in wake_on: asleep utterances are not even transcribed
    eng2, _, _, clk2 = make({"wake_on": ["face"]}, asleep=True)
    feed_audio(eng2, clk2, [_quiet(320)] * 25 + [_loud(320)] * 30 + [_quiet(320)] * 60)
    assert eng2._stt_q.qsize() == 0


def test_awake_speech_is_heard_unless_the_robot_is_talking():
    eng, bus, ctl, clk = make(asleep=False)
    eng._stt = lambda audio: "what lovely bread"
    feed_audio(eng, clk, [_quiet(320)] * 25 + [_loud(320)] * 30 + [_quiet(320)] * 60)
    utt, _ = eng._stt_q.get_nowait()
    eng.handle_utterance(utt, clk.t)
    assert bus.recent(type="heard")[-1]["text"] == "what lovely bread"
    assert "speech_start" in types(bus) and "speech_end" in types(bus)
    eng.set_speaking(True)  # its own voice is never heard
    n = len(bus.recent())
    feed_audio(eng, clk, [_loud(320)] * 30 + [_quiet(320)] * 60)
    assert eng._stt_q.qsize() == 0 and "speech_start" not in types(bus, n)


def test_sleeps_after_the_timeout_with_nobody_talking_faces_do_not_count():
    eng, bus, ctl, clk = make({"sleep_after_min": 1}, asleep=False)
    feed_faces(eng, clk, lambda t: [face(54, 96, 20)], 50.0, fps=2)  # people around, nobody talks
    assert eng.state == "engaged"
    feed_faces(eng, clk, lambda t: [face(54, 96, 20)], 15.0, fps=2)
    assert eng.state == "asleep" and ctl.calls == ["sleep"]
    assert bus.recent(type="presence")[-1]["reason"] == "nobody talked to it"


def test_talking_resets_the_sleep_timer():
    eng, bus, ctl, clk = make({"sleep_after_min": 1}, asleep=False)
    for _ in range(3):  # 3 x 45 s, each with an interaction: stays awake
        clk.t += 45
        eng.tick(clk.t)
        eng.note_interaction()
    assert eng.state == "idle"
    clk.t += 45
    eng.handle_text("Reachy, are you there?", clk.t)  # the name counts too
    clk.t += 45
    eng.tick(clk.t)
    assert eng.state == "idle"
    eng.set_conversing(True)  # a conversation: no timeout
    clk.t += 300
    eng.tick(clk.t)
    assert eng.state == "conversing"
    eng.set_conversing(False)
    eng.stay_awake(5)
    clk.t += 200
    eng.tick(clk.t)
    assert eng.state == "idle"
    clk.t += 200
    eng.tick(clk.t)
    assert eng.state == "asleep"


# --- attention -------------------------------------------------------------------------------
def test_attention_stays_then_searches_then_moves_on():
    eng, bus, ctl, clk = make(asleep=False)
    big, small = (30, 90, 30), (80, 90, 15)
    feed_faces(eng, clk, lambda t: [face(*big), face(*small)], 1.0)
    ids = {p["size"]: p["id"] for p in eng.people()}
    first = ids[max(ids)]
    assert eng.following == first  # the closest (largest)
    feed_faces(eng, clk, lambda t: [face(*small)], 1.5)  # the chosen one gone for < 2 s: stays
    assert eng.following == first
    feed_faces(eng, clk, lambda t: [face(*small)], 0.7)  # past 2 s: looks where they were
    assert eng.following is None and eng._override.kind == "search"
    feed_faces(eng, clk, lambda t: [face(*small)], PR.SEARCH_S + 0.2)  # then the next person
    assert eng.following == ids[min(ids)]
    # the brain picks someone, or nobody
    feed_faces(eng, clk, lambda t: [face(*big), face(*small)], 0.5)
    newbig = max(eng.people(), key=lambda p: p["size"])["id"]
    assert eng.follow(newbig) and eng.following == newbig
    assert eng.follow(None) and eng.following is None
    assert eng.follow(9999) is False


def test_curious_glances_while_engaged():
    eng, bus, ctl, clk = make(asleep=False)
    kinds = set()
    end = clk.t + 40
    while clk.t < end:
        clk.t += 0.1
        eng.process_faces([face(30, 90, 30)], (H, W), clk.t)
        eng.tick(clk.t)
        if eng._override:
            kinds.add(eng._override.kind)
    assert "glance" in kinds


def test_idle_looks_around_every_20_to_40_s():
    eng, bus, ctl, clk = make(asleep=False)
    starts, prev = [], None
    for _ in range(int(120 / 0.1)):
        clk.t += 0.1
        eng.tick(clk.t)
        k = eng._override.kind if eng._override else None
        if k == "idle" and prev != "idle":
            starts.append(clk.t)
        prev = k
    gaps = np.diff(starts)
    assert len(starts) >= 3 and all(18 <= g <= 45 for g in gaps)


# --- motion on the simulated robot -----------------------------------------------------------
@pytest.fixture()
def sim():
    mini = ReachyMini(sim=True)
    ctl = Controller(mini)
    sent = []
    real = mini.set_target

    def spy(head=None, antennas=None, body_yaw=None):
        sent.append((None if head is None else np.array(head), body_yaw))
        real(head=head, antennas=antennas, body_yaw=body_yaw)

    mini.set_target = spy
    yield mini, ctl, sent
    ctl.close()
    mini.close()


def test_following_pauses_during_a_move_and_resumes_after(sim):
    mini, ctl, sent = sim
    eng, bus, _, clk = make(asleep=False, ctl=ctl)
    feed_faces(eng, clk, lambda t: [face(90, 96, 20)], 1.0)  # a face on the right: the gaze turns
    assert eng.sent > 0
    n = len(sent)
    ctl.run_fn("nod", lambda m: m.goto_target(head=__import__("reachy").behaviors.P(pitch=8), duration=0.4))
    for _ in range(5):
        clk.t += 0.1
        eng.process_faces([face(90, 96, 20)], (H, W), clk.t)
        assert eng.tick(clk.t) is False
    assert len(sent) == n  # nothing streamed while the move ran
    assert ctl.wait(2.0)
    p = ctl.pose()
    clk.t += 0.04
    assert eng.tick(clk.t) is True  # resumed, starting from where the move left the head
    assert eng.gaze.pitch == pytest.approx(p["pitch"], abs=1.5)


def test_every_streamed_pose_is_safe(sim):
    mini, ctl, sent = sim
    eng, bus, _, clk = make(asleep=False, ctl=ctl)
    eng.set_speaking(True)  # wobble on top
    for yaw, pitch in ((55, -20), (-55, -20), (40, 15), (-40, 15), (0, -30)):  # pitch + = up
        eng.look(yaw, pitch, hold_s=1.5)
        for _ in range(40):
            clk.t += 0.04
            eng.tick(clk.t)
    eng.set_speaking(False)
    eng.set_listening_pose(True)
    feed_faces(eng, clk, lambda t: [face(5, 185, 20)], 2.0)  # a face far down-right
    eng.set_listening_pose(False)
    feed_faces(eng, clk, lambda t: [], 30.0)  # idle: breathing and look-around
    heads = [(h, b) for h, b in sent if h is not None]
    assert len(heads) > 300
    gap = mini.limits.min_gap_mm
    assert all(C.is_safe(h, b, gap) for h, b in heads)


def test_nothing_moves_while_asleep(sim):
    mini, ctl, sent = sim
    eng, bus, _, clk = make({"wake_on": []}, asleep=False, ctl=ctl)
    eng.sleep()
    assert ctl.wait(6.0) and ctl.asleep
    n = len(sent)
    eng.look(30, 0)
    eng.set_speaking(True)
    feed_faces(eng, clk, lambda t: [face(54, 96, 30)], 5.0, fps=2)
    feed_faces(eng, clk, lambda t: [], 60.0, fps=2)
    assert len(sent) == n and ctl.asleep and eng.state == "asleep"


def test_runs_threaded_on_the_sim_robot(sim):
    mini, ctl, sent = sim

    class Cam:  # CameraHub's interface
        def frame(self, timeout=2.0):
            time.sleep(0.02)
            return np.zeros((H, W, 3), np.uint8)

        def jpeg(self, timeout=2.0):
            return b"\xff\xd8jpeg"

    class Det:
        def detect(self, frame):
            return [face(70, 96, 25)]

    bus = EventBus()
    ctl.mini.set_target(head=__import__("reachy").behaviors.P())
    eng = PresenceEngine(ctl, bus, Cam(), None, {}, detector=Det())
    eng.start()
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not (eng.state == "engaged" and eng.sent > 10):
            time.sleep(0.05)
        assert eng.state == "engaged" and eng.sent > 10 and eng.people()
        assert eng.snapshot().startswith(b"\xff\xd8")
    finally:
        eng.stop()
    assert {"presence", "person_appeared"} <= set(types(bus))
