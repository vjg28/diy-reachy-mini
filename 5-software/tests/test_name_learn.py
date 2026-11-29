"""Wake-on-name for any name: sound matching, learned aliases, the whisper hint, diagnostics,
and "Teach me my name" (reachy.ai.name_learn + /api/name/learn/*), with fakes only."""

from __future__ import annotations

import logging
import time

import numpy as np
import pytest

from reachy.ai import presence as PR
from reachy.ai.bus import EventBus
from reachy.ai.name_learn import NameLearner
from reachy.ai.presence import (PresenceEngine, find_name, match_name, normalize_alias, phonetic_key,
                                whisper_hint)
from reachy.settings import Settings


# --- matching ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "Cutu", "Hey Cutu", "cute too", "Hey, cute too!", "Q2", "Hey Q2.", "kutu", "Hey Kutu", "Cootoo",
    "hey coo too", "Cuttu", "Hey Kootoo.", "hey cutie",
])
def test_cutu_variants_wake_it(text):
    assert find_name(text, "Cutu") == ""


@pytest.mark.parametrize("text", [
    "kitty", "you too", "You too.", "Thank you too.", "I love you too", "cuckoo", "hey cute", "Hey, YouTube.",
    "go to the kitchen", "cut it out", "could you help me", "hey there", "a cute dog too",
])
def test_cutu_lookalikes_do_not(text):
    assert find_name(text, "Cutu") is None


def test_after_the_name_keeps_the_rest_and_spans_word_boundaries():
    assert find_name("Hey cute too, what time is it?", "Cutu") == "what time is it"
    assert find_name("Q2, dance for me", "Cutu") == "dance for me"
    assert find_name("hey, um, Cutu", "Cutu") == ""  # fillers vanish
    m = match_name("hey cute too", "Cutu")
    assert m.matched and m.score == 1.0 and m.heard == "cute too" and m.target == "cutu"


def test_digits_and_letter_names_fold_into_sounds():
    assert PR._norm_words("Q2") == ["kyu", "too"]
    assert PR._norm_words("2") == ["too"] and PR._norm_words("to two too") == ["too", "too", "too"]
    assert PR._norm_words("QT") == ["kyu", "tee"]
    assert PR._norm_words("R2D2") == ["ar", "too", "dee", "too"]
    assert PR._norm_words("Mr Pickles") == ["mr", "pickles"]  # a word, not the letters M R
    assert phonetic_key("Q2") == phonetic_key("Cutu") == phonetic_key("cute too") == "KATA"
    assert phonetic_key("Reachy") == phonetic_key("Richie") == "RAXA"


def test_the_threshold_scales_with_the_name_length():
    assert PR.name_threshold("Bob") > PR.name_threshold("Cutu") > PR.name_threshold("Pickles") \
        >= PR.name_threshold("Mr Pickles")
    assert find_name("hey bop", "Bob") is None  # short names: no slips at all
    assert find_name("hey reachie", "Reachy") == ""


def test_learned_aliases_count_like_the_name():
    assert find_name("Heku too.", "Cutu") is None
    assert find_name("Heku too.", "Cutu", aliases=["heku too"]) == ""
    assert find_name("hey hekutoo", "Cutu", aliases=["heku too"]) == ""  # fuzzy, across boundaries
    assert find_name("my heku too is here", "Cutu", aliases=["heku too"]) is None  # still positional
    assert find_name("Hey Reachy", "Cutu", aliases=["heku too"]) is None


def test_alias_normalisation():
    assert normalize_alias("Hey, Q2!") == "q2"
    assert normalize_alias("Um, cute too.") == "cute too"
    assert normalize_alias("Hey!") == ""
    assert normalize_alias("Okay, Kootoo's") == "kootoo"


def test_whisper_hint_has_the_name_and_aliases():
    prompt, hot = whisper_hint("Cutu", ["q2", "cute too"])
    assert "Hey Cutu!" in prompt and "q2" in prompt and "cute too" in prompt
    assert hot is None  # hotwords measured worse ("you are cute" -> "you are cutu"): off


# --- presence: aliases from the settings, the hint, diagnostics ------------------------------
class FakeController:
    asleep = True
    busy = False

    def __init__(self):
        self.calls = []

    def wake(self):
        self.calls.append("wake")
        self.asleep = False

    def sleep(self):
        self.calls.append("sleep")


def engine(settings):
    bus = EventBus()
    ctl = FakeController()
    eng = PresenceEngine(ctl, bus, None, None, settings, clock=lambda: 1000.0)
    eng._state = "asleep"
    return eng, bus, ctl


def test_presence_wakes_on_an_alias_from_the_settings(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.update({"name": "Cutu", "name_aliases": ["heku too"]})
    eng, bus, ctl = engine(s)
    eng.handle_text("Heku too.", 1000.0)
    assert ctl.calls == ["wake"] and bus.recent(type="name_called")


def test_asleep_every_transcription_is_logged_and_published_with_its_score(caplog):
    eng, bus, ctl = engine({"name": "Cutu"})
    with caplog.at_level(logging.INFO, logger="reachy.ai.presence"):
        eng.handle_text("what a nice day", 1000.0)
        eng.handle_text("hey cute too", 1000.0)
    a, b = bus.recent(type="wake_heard")
    assert a["text"] == "what a nice day" and a["matched"] is False and a["score"] < 0.5
    assert b == {**b, "text": "hey cute too", "matched": True, "score": 1.0}
    assert "heard 'hey cute too' -> name score 1.00 (match)" in caplog.text
    assert "-> name score" in caplog.text and "(no match)" in caplog.text
    assert eng.last_heard["text"] == "hey cute too" and eng.status()["last_heard"]["matched"]
    # awake: no wake_heard (the brain gets `heard`)
    n = len(bus.recent(type="wake_heard"))
    eng.handle_text("lovely bread", 1000.0)
    assert len(bus.recent(type="wake_heard")) == n


def test_the_name_hint_reaches_a_shared_whisper_too():
    from reachy.dashboard.live import SharedSTT

    got = []

    class Model:  # the real WhisperSTT's signature
        def __call__(self, audio, prompt=None, hotwords=None):
            got.append(prompt)
            return "Hey Cutu!"

    eng, bus, ctl = engine({"name": "Cutu", "name_aliases": ["q2"]})
    eng._stt = SharedSTT(Model)
    assert eng.handle_utterance(np.zeros(1600, np.float32), 1000.0) == "Hey Cutu!"
    assert "Hey Cutu!" in got[0] and "q2" in got[0] and ctl.calls == ["wake"]
    # a plain callable (no hints) still works
    eng2, _, _ = engine({"name": "Cutu"})
    eng2._stt = lambda audio: "Q2"
    assert eng2.handle_utterance(np.zeros(1600, np.float32), 1000.0) == "Q2"


def test_deaf_presence_ignores_the_mic():
    eng, bus, ctl = engine({"name": "Cutu"})
    eng.set_deaf(True)
    loud = (0.3 * np.sin(2 * np.pi * 300 * np.arange(320) / 16000)).astype(np.float32)
    for _ in range(80):
        eng.process_audio(loud, 1000.0)
    assert eng._stt_q.qsize() == 0 and not bus.recent(type="speech_start")


# --- settings ------------------------------------------------------------------------------------
def test_aliases_are_normalised_and_cleared_when_the_name_changes(tmp_path):
    s = Settings(tmp_path / "settings.json")
    assert s.public()["name_aliases"] == []
    out = s.update({"name": "Cutu", "name_aliases": ["Cute Too!", "q2", "cute too", " "]})
    assert out["name_aliases"] == ["cute too", "q2"]
    assert Settings(tmp_path / "settings.json").get("name_aliases") == ["cute too", "q2"]  # persisted
    s.update({"name": "cutu", "location": "home"})  # same name: kept
    assert s.get("name_aliases") == ["cute too", "q2"]
    s.update({"name": "Pickles"})  # a new name: the old one's aliases would wake it
    assert s.get("name_aliases") == []
    with pytest.raises(Exception):
        s.update({"name_aliases": "q2"})


# --- the learner ---------------------------------------------------------------------------------
class FakeMic:
    def __init__(self):
        self.closed = False

    def read(self, timeout=1.0):
        time.sleep(0.002)
        return np.full(320, 0.01, np.float32)

    def flush(self):
        pass

    def close(self):
        self.closed = True


class FakeVAD:
    """An 'utterance' every 5 blocks after a reset; active from the 2nd block."""

    def __init__(self):
        self.n = 0
        self.active = False

    def reset(self):
        self.n = 0
        self.active = False

    def feed(self, block):
        self.n += 1
        self.active = self.n >= 2
        if self.n >= 5:
            self.n, self.active = 0, False
            return np.ones(1600, np.float32)
        return None


class ScriptedSTT:
    def __init__(self, texts):
        self.texts = list(texts)
        self.prompts = []

    def __call__(self, audio, prompt=None, hotwords=None):
        self.prompts.append(prompt)
        return self.texts.pop(0) if self.texts else ""


def learner(settings, texts, **kw):
    mic = FakeMic()
    stt = ScriptedSTT(texts)
    kw.setdefault("warmup_s", 0.0)
    kw.setdefault("gap_s", 0.0)
    ln = NameLearner(settings, lambda: None, stt, mic_factory=lambda: mic, vad_factory=FakeVAD, **kw)
    events = []
    ln.subscribe(events.append)
    return ln, stt, mic, events


def test_learning_stores_the_distinct_transcriptions(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.update({"name": "Cutu", "name_aliases": ["kootoo"]})
    deaf = []
    ln, stt, mic, events = learner(s, ["Hey, cute too.", "Q2!", "Hey Cutu!"], deafen=deaf.append)
    ln.start()
    assert ln.wait(5)
    steps = [e["step"] for e in events]
    assert steps[:3] == ["start", "wait", "listen"] and steps[-1] == "done"
    assert [e["say"] for e in events if e["step"] == "listen"] == ["Hey Cutu", "Cutu", "Hey Cutu"]
    heard = [e for e in events if e["step"] == "heard"]
    assert [(h["text"], h["alias"], h["kept"]) for h in heard] == [
        ("Hey, cute too.", "cute too", True), ("Q2!", "q2", True), ("Hey Cutu!", "cutu", False)]
    assert all(h["matched"] for h in heard)  # all three already wake it now
    done = events[-1]
    assert done["added"] == ["cute too", "q2"] and done["saved"]
    assert s.get("name_aliases") == ["cute too", "q2", "kootoo"]  # newest first, old ones kept
    # the same whisper hint as presence uses while asleep
    assert stt.prompts == [whisper_hint("Cutu", ["kootoo"])[0]] * 3
    assert mic.closed and deaf == [True, False] and not ln.state()["running"]


def test_learning_rejects_everyday_words_and_far_off_text(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.update({"name": "Cutu"})
    ln, stt, mic, events = learner(s, ["You too.", "Thank you for watching!", ""])
    ln.start()
    assert ln.wait(5)
    heard = [e for e in events if e["step"] == "heard"]
    assert [h["kept"] for h in heard] == [False, False, False]
    assert events[-1]["step"] == "done" and events[-1]["added"] == [] and not events[-1]["saved"]
    assert s.get("name_aliases") == []


def test_first_run_learning_saves_the_typed_name_with_its_aliases(tmp_path):
    s = Settings(tmp_path / "settings.json")  # still "Reachy"
    ln, stt, mic, events = learner(s, ["Hey Q2.", "Q2", "hey Cootoo"])
    ln.start("Cutu")
    assert ln.wait(5)
    assert s.get("name") == "Cutu" and s.get("name_aliases") == ["q2", "cootoo"]
    assert "Cutu" in stt.prompts[0]


def test_stop_cancels_without_saving(tmp_path):
    s = Settings(tmp_path / "settings.json")
    s.update({"name": "Cutu"})
    ln, stt, mic, events = learner(s, ["Q2"], gap_s=5.0, attempts=3)
    ln.start()
    deadline = time.monotonic() + 5
    while not any(e["step"] == "heard" for e in events) and time.monotonic() < deadline:
        time.sleep(0.01)
    ln.stop()
    assert ln.wait(5) and events[-1]["step"] == "stopped" and s.get("name_aliases") == []


def test_nothing_heard_is_a_miss(tmp_path):
    s = Settings(tmp_path / "settings.json")

    class Quiet(FakeVAD):
        def feed(self, block):
            return None

    ln = NameLearner(s, lambda: None, ScriptedSTT([]), mic_factory=FakeMic, vad_factory=Quiet,
                     warmup_s=0, gap_s=0, listen_s=0.05)
    events = []
    ln.subscribe(events.append)
    ln.start()
    assert ln.wait(5)
    assert [e["step"] for e in events].count("missed") == 3 and events[-1]["step"] == "done"


# --- the endpoints -------------------------------------------------------------------------------
fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from reachy import ReachyMini  # noqa: E402
from reachy.dashboard import create_app  # noqa: E402
from reachy.dashboard.app import Devices  # noqa: E402
from reachy.dashboard.camera import CameraHub  # noqa: E402


class FakeSub:
    fs = 48000

    def get(self, timeout=1.0):
        time.sleep(0.005)
        return np.full(960, 0.01, np.float32)

    def flush(self):
        pass

    def close(self):
        pass


class FakeHub:
    mic_name, mic_on_robot, speaker_busy = "fake mic", False, False

    def subscribe(self):
        return FakeSub()

    def say(self, *a, **kw):
        pass


class FakeCamera:
    def read(self):
        time.sleep(0.01)
        return np.zeros((192, 108, 3), np.uint8)

    def close(self):
        pass


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    mini = ReachyMini(sim=True)
    stt = ScriptedSTT(["Hey, cute too!", "Q2.", "Hey Cutu!"] * 3)
    app = create_app(mini, hub=FakeHub(), camera=CameraHub(open_camera=FakeCamera, encode=lambda f, w: b"x", fps=50),
                     devices=Devices(sound_card=lambda: True, camera=lambda: True, interval=60), stt=stt,
                     vad_factory=FakeVAD, power_monitor=False, static_dir=tmp_path / "static")
    ln = app.state.name_learner
    ln.warmup_s, ln.gap_s = 0.0, 0.0
    with TestClient(app) as c:
        c.app_ = app
        yield c
    mini.close()


def test_learn_endpoints_and_events(client):
    client.put("/api/settings", json={"name": "Cutu"})
    assert client.get("/api/name/learn").json()["running"] is False
    with client.websocket_connect("/api/name/learn/events") as ws:
        assert ws.receive_json()["step"] == "state"
        r = client.post("/api/name/learn/start")
        assert r.status_code == 200 and r.json()["name"] == "Cutu"
        steps = []
        while not steps or steps[-1] not in ("done", "error"):
            steps.append(ws.receive_json()["step"])
    assert steps[-1] == "done" and steps.count("heard") == 3
    st = client.get("/api/name/learn").json()
    assert st["running"] is False and [h["alias"] for h in st["heard"]] == ["cute too", "q2", "cutu"]
    assert client.get("/api/settings").json()["name_aliases"] == ["cute too", "q2"]
    assert client.post("/api/name/learn/stop").json()["ok"] is True


def test_learn_start_twice_is_busy_and_takes_a_typed_name(client):
    ln = client.app_.state.name_learner
    ln.gap_s = 2.0
    r = client.post("/api/name/learn/start", json={"name": "Cutu"})
    assert r.status_code == 200 and r.json()["name"] == "Cutu"
    r2 = client.post("/api/name/learn/start")
    assert r2.status_code == 409 and r2.json()["code"] == "busy"
    assert client.post("/api/name/learn/stop").json()["running"] is False
    assert client.post("/api/name/learn/start", json={"name": "x" * 41}).status_code == 422
