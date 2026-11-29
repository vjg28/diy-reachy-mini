"""AI mode's brain, expressions, providers, service and endpoints, with fakes only:
a scripted provider (no network, no key), a fake presence engine and a fake controller."""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from reachy.ai.brain import Brain, CostGuard, SentenceSplitter, build_tools, system_prompt
from reachy.ai.bus import EventBus
from reachy.ai.expression import ExpressionRules
from reachy.ai.providers import (DEFAULT_MODEL, ComingSoon, NoKey, TextDelta, ToolCall, TurnEnd, Usage,
                                 make_provider)
from reachy.ai.providers.anthropic_provider import AnthropicProvider
from reachy.settings import Settings, SettingsError


# --- fakes ------------------------------------------------------------------------------------
class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class FakeProvider:
    """Plays one scripted response (a list of events) per call; records what it was sent."""

    name, model = "fake", DEFAULT_MODEL

    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, system, messages, tools, stop=None):
        self.calls.append({"system": system, "messages": [dict(m) for m in messages], "tools": tools})
        events = self.responses.pop(0) if self.responses else [TextDelta("Okay."), end()]
        yield from events


def end(stop="end_turn", content=None, inp=1000, out=40):
    return TurnEnd(stop, Usage(input_tokens=inp, output_tokens=out), content or [{"type": "text", "text": "..."}])


def say(text, *tools):
    """A response: words, then tool calls (name, input)."""
    evs = [TextDelta(text)] if text else []
    evs += [ToolCall(f"tu_{i}", n, a) for i, (n, a) in enumerate(tools)]
    return evs + [end("tool_use" if tools else "end_turn")]


class FakePresence:
    def __init__(self):
        self.state = "engaged"
        self.people_list = []
        self.calls = []
        self.started = self.stopped = False
        self.following = None
        self.camera_on = True

    def people(self):
        return list(self.people_list)

    def __getattr__(self, name):
        if name in ("set_following", "follow", "look", "set_camera", "set_listening_pose", "set_speaking",
                    "wake", "sleep", "note_interaction", "set_conversing", "stay_awake"):
            return lambda *a, **kw: self.calls.append((name, a, kw))
        raise AttributeError(name)

    def snapshot(self):
        self.calls.append(("snapshot", (), {}))
        return b"\xff\xd8fakejpeg\xff\xd9"

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def called(self, name):
        return [c for c in self.calls if c[0] == name]


class FakeCtl:
    busy = False

    def __init__(self):
        self.ran = []

    def run(self, name):
        self.ran.append(("run", name))

    def run_fn(self, name, fn):
        self.ran.append(("run_fn", name))

    def play_move(self, name, **kw):
        self.ran.append(("move", name))

    def wait(self, timeout=None):
        return True


MOVES = [{"name": "cheerful1", "library": "emotions"}, {"name": "sad1", "library": "emotions"},
         {"name": "groovy_sway", "library": "dances"}]
CLOSE = {"id": 1, "yaw": -10.0, "pitch": 2.0, "size": 0.25, "seen_for": 3.0}
FAR = {"id": 2, "yaw": 20.0, "pitch": 0.0, "size": 0.05, "seen_for": 3.0}


def until(cond, timeout=3.0):
    end_ = time.monotonic() + timeout
    while time.monotonic() < end_:
        if cond():
            return True
        time.sleep(0.01)
    return cond()


@pytest.fixture()
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return Settings(tmp_path / "home" / "settings.json")


class Rig:
    def __init__(self, settings, tmp_path, *responses):
        self.clock = Clock()
        self.provider = FakeProvider(*responses)
        self.presence = FakePresence()
        self.ctl = FakeCtl()
        self.said = []
        self.events = []
        self.guard = CostGuard(settings, path=tmp_path / "usage.json", clock=self.clock, today=lambda: "2026-11-22")
        self.brain = Brain(settings, self.provider, self.presence, self.ctl,
                           lambda text, stop: self.said.append(text), self.events.append,
                           guard=self.guard, moves=lambda: MOVES,
                           expression=ExpressionRules(clock=self.clock), clock=self.clock)
        self.brain.start()

    def send(self, **ev):
        self.brain.handle(ev)
        assert self.brain.wait_idle(5)

    def types(self, t):
        return [e for e in self.events if e["type"] == t]


@pytest.fixture()
def rig(settings, tmp_path):
    rigs = []

    def make(*responses):
        r = Rig(settings, tmp_path, *responses)
        rigs.append(r)
        return r
    yield make
    for r in rigs:
        r.brain.stop()


# --- a turn -----------------------------------------------------------------------------------
def test_a_turn_speaks_sentence_by_sentence_and_acts(rig):
    r = rig(say("Hello there, welcome in! Fresh bread is on the left.", ("do", {"behaviour": "nod"}),
                ("play_emotion", {"name": "cheerful1"})))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="hi robot, what's fresh today")
    assert r.said == ["Hello there, welcome in!", "Fresh bread is on the left."]
    assert until(lambda: ("run", "nod") in r.ctl.ran and ("move", "cheerful1") in r.ctl.ran)
    assert [e["text"] for e in r.types("reply")] == r.said
    assert [e["name"] for e in r.types("action")] == ["do", "play_emotion"]
    sp = [c[1][0] for c in r.presence.called("set_speaking")]
    assert sp == [True, False]
    # spoke and moved in one response: no second request; the tool results ride with the next message
    assert len(r.provider.calls) == 1 and r.brain.pending[1][0]["type"] == "tool_result"
    call = r.provider.calls[0]
    assert "Heard: \"hi robot, what's fresh today\"" in call["messages"][-1]["content"][-1]["text"]
    assert "close is facing you" in call["messages"][-1]["content"][-1]["text"]
    r.send(type="heard", text="thanks")
    second = r.provider.calls[1]["messages"]
    assert second[-1]["content"][0]["type"] == "tool_result" and second[-1]["content"][-1]["type"] == "text"
    assert r.guard.turns_today == 2 and r.guard.cost_today > 0


def test_motion_without_words_asks_again_for_the_words(rig):
    r = rig(say("", ("do", {"behaviour": "dance"})), say("Ta-da, that was my dance."))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="can you dance")
    assert len(r.provider.calls) == 2
    assert r.provider.calls[1]["messages"][-1]["content"][0]["type"] == "tool_result"
    assert r.said == ["Ta-da, that was my dance."]


def test_sentence_splitter_streams_whole_sentences():
    s = SentenceSplitter()
    out = []
    for piece in ["Hi! Wel", "come to the bakery. Do you", " like rye bread? Mm"]:
        out += s.feed(piece)
    assert out == ["Hi! Welcome to the bakery.", "Do you like rye bread?"]
    assert s.flush() == ["Mm"]


# --- the local filter (reply_mode) --------------------------------------------------------------
def test_distant_speech_makes_no_call_but_a_close_facing_speaker_does(rig):
    r = rig()
    r.presence.people_list = [FAR]
    r.send(type="heard", text="so I told him the order is late")
    assert r.provider.calls == [] and r.said == []
    r.presence.people_list = [FAR, CLOSE]
    r.send(type="heard", text="excuse me, where are the cakes")
    assert len(r.provider.calls) == 1
    assert "person 1" in r.provider.calls[0]["messages"][-1]["content"][-1]["text"]


def test_presence_flags_override_the_size_rule(rig):
    r = rig()
    r.presence.people_list = [{**CLOSE, "facing": False}]
    r.send(type="heard", text="talking to my friend here")
    assert r.provider.calls == []
    r.presence.people_list = [{**FAR, "close": True, "facing": True}]
    r.send(type="heard", text="hello there")
    assert len(r.provider.calls) == 1


def test_stay_silent_makes_no_speech_and_no_second_call(rig):
    r = rig(say("", ("stay_silent", {"reaction": "glance"})))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="no I said the blue one to my wife")
    assert r.said == [] and len(r.provider.calls) == 1
    assert r.presence.called("look")[0][1] == (-10.0, 2.0)
    assert r.types("turn_end")[-1]["silent"] is True
    assert r.brain.last_reply_at < 0  # silence opens no follow-up window


def test_name_alone_acknowledges_without_a_call_and_opens_the_followup_window(rig, settings):
    r = rig(say("We open at eight in the morning."))
    r.presence.people_list = [FAR]
    r.send(type="name_called", text="hey reachy", after="")
    assert r.said == ["Yes?"] and r.provider.calls == []
    assert r.presence.called("note_interaction")
    r.clock.t += 10  # within followup_s (20): a distant speaker is still answered
    r.send(type="heard", text="when do you open")
    assert len(r.provider.calls) == 1 and r.said[-1] == "We open at eight in the morning."
    assert "right after your last reply" in r.provider.calls[0]["messages"][-1]["content"][-1]["text"]
    r.clock.t += settings.get("followup_s") + 1  # the window has expired
    r.send(type="heard", text="and on sundays")
    assert len(r.provider.calls) == 1


def test_followup_window_needs_that_person_in_view(rig):
    r = rig(say("Hello, nice to see you."))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="hello")
    assert len(r.provider.calls) == 1
    r.presence.people_list = [FAR]  # person 1 walked off; someone far away talks
    r.clock.t += 5
    r.send(type="heard", text="yes the delivery is tomorrow")
    assert len(r.provider.calls) == 1


def test_name_with_words_is_one_turn_even_when_heard_arrives_too(rig):
    r = rig(say("It's three o'clock."))
    r.send(type="name_called", text="hey reachy what time is it", after="what time is it")
    r.send(type="heard", text="hey reachy what time is it")
    assert len(r.provider.calls) == 1
    assert 'Heard: "what time is it"' in r.provider.calls[0]["messages"][-1]["content"][-1]["text"]


def test_name_only_mode_ignores_close_speakers(rig, settings):
    settings.update({"reply_mode": "name_only"})
    r = rig()
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="what is this thing")
    assert r.provider.calls == []
    r.send(type="name_called", text="reachy what are you", after="what are you")
    assert len(r.provider.calls) == 1


def test_chatty_mode_answers_everything_while_awake_not_asleep(rig, settings):
    settings.update({"reply_mode": "chatty"})
    r = rig()
    r.presence.people_list = [FAR]
    r.send(type="heard", text="nice weather today")
    assert len(r.provider.calls) == 1
    r.presence.state = "asleep"
    r.send(type="heard", text="anyone here")
    assert len(r.provider.calls) == 1


# --- greetings ----------------------------------------------------------------------------------
def test_greeting_once_per_person_per_two_minutes_and_only_awake(rig):
    r = rig(say("Hi, welcome!"), say("Welcome back!"))
    r.presence.people_list = [CLOSE]
    r.send(type="person_appeared", id=1, size=0.25)
    assert r.said == ["Hi, welcome!"] and "came into view" in r.provider.calls[0]["messages"][-1]["content"][0]["text"]
    r.clock.t += 60
    r.send(type="person_appeared", id=1, size=0.25)
    assert len(r.provider.calls) == 1
    r.clock.t += 61
    r.presence.state = "asleep"
    r.send(type="person_appeared", id=1, size=0.25)
    assert len(r.provider.calls) == 1
    r.presence.state = "engaged"
    r.send(type="person_appeared", id=1, size=0.25)
    assert len(r.provider.calls) == 2


def test_memory_is_per_person_and_forgotten_when_they_leave(rig):
    r = rig(say("Hi Sam."), say("Hello you."), say("Hi again."))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="I'm Sam")
    assert 1 in r.brain.memory
    r.send(type="person_left", id=1)
    assert 1 not in r.brain.memory
    r.send(type="heard", text="hello")  # person 1 is (still) close in the fake
    msgs = r.provider.calls[1]["messages"]
    assert len(msgs) == 1 and "Sam" not in str(msgs)
    r.send(type="heard", text="me again")
    assert "hello" in str(r.provider.calls[2]["messages"])
    r.send(type="presence", state="asleep")
    assert r.brain.memory == {}


# --- cost guard ---------------------------------------------------------------------------------
def test_cost_guard_daily_budget_stops_calls(rig, settings):
    settings.update({"ai_daily_budget_usd": 0})
    r = rig()
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="hello")
    r.send(type="heard", text="hello again")
    assert r.provider.calls == []
    assert [e["code"] for e in r.types("error")] == ["budget", "budget"]
    assert len(r.said) == 1 and "rest" in r.said[0]  # said once a day


def test_cost_guard_turns_per_minute(rig, settings):
    settings.update({"ai_turns_per_min": 2, "reply_mode": "chatty"})
    r = rig()
    for i in range(3):
        r.send(type="heard", text=f"question number {i}")
    assert len(r.provider.calls) == 2 and r.types("error")[-1]["code"] == "rate"
    r.clock.t += 61
    r.send(type="heard", text="one more question")
    assert len(r.provider.calls) == 3


def test_cost_is_estimated_from_usage_and_persists(settings, tmp_path):
    g = CostGuard(settings, path=tmp_path / "u.json", today=lambda: "2026-11-22")
    g.start_turn()
    g.record(Usage(input_tokens=1_000_000, output_tokens=100_000).cost_usd("claude-haiku-5-5"))
    assert g.cost_today == pytest.approx(0.10 + 0.05)
    again = CostGuard(settings, path=tmp_path / "u.json", today=lambda: "2026-11-22")
    assert again.turns_today == 1 and again.cost_today == pytest.approx(0.15)
    tomorrow = CostGuard(settings, path=tmp_path / "u.json", today=lambda: "2026-11-23")
    assert tomorrow.cost_today == 0 and tomorrow.turns_today == 0


# --- keys and providers -------------------------------------------------------------------------
def test_no_key_and_openai_coming_soon(settings):
    with pytest.raises(NoKey) as e:
        make_provider(settings)
    assert e.value.code == "no_key"
    settings.update({"provider": "openai", "openai_key": "sk-test"})
    with pytest.raises(ComingSoon):
        make_provider(settings)
    assert "openai_key" not in settings.public() and settings.public()["openai_key_set"] is True


class FakeStream:
    def __init__(self, events, final):
        self.events, self.final = events, final

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        return iter(self.events)

    def get_final_message(self):
        return self.final


def test_anthropic_provider_streams_text_and_tool_calls():
    tool_block = SimpleNamespace(type="tool_use", id="tu_9", name="do", input={"behaviour": "nod"})
    final = SimpleNamespace(stop_reason="tool_use", content=["<blocks>"],
                            usage=SimpleNamespace(input_tokens=50, output_tokens=20, cache_read_input_tokens=2000,
                                                  cache_creation_input_tokens=0))
    events = [SimpleNamespace(type="message_start"), SimpleNamespace(type="text", text="Hi "),
              SimpleNamespace(type="text", text="there."),
              SimpleNamespace(type="content_block_stop", content_block=SimpleNamespace(type="text")),
              SimpleNamespace(type="content_block_stop", content_block=tool_block)]
    sent = {}

    def stream(**kw):
        sent.update(kw)
        return FakeStream(events, final)

    client = SimpleNamespace(messages=SimpleNamespace(stream=stream))
    p = AnthropicProvider(client=client)
    out = list(p.chat("SYSTEM", [{"role": "user", "content": "hi"}], [{"name": "do"}]))
    assert [type(e).__name__ for e in out] == ["TextDelta", "TextDelta", "ToolCall", "TurnEnd"]
    assert out[2] == ToolCall("tu_9", "do", {"behaviour": "nod"})
    assert out[3].stop_reason == "tool_use" and out[3].usage.cache_read_tokens == 2000 and out[3].content == ["<blocks>"]
    assert sent["model"] == "claude-haiku-5-5" and sent["output_config"] == {"effort": "low"}
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"} and "thinking" not in sent
    stop = threading.Event()
    stop.set()
    assert [e.stop_reason for e in p.chat("S", [], [], stop=stop)] == ["stopped"]


def test_anthropic_provider_maps_errors():
    anthropic = pytest.importorskip("anthropic")
    import httpx

    def stream(**kw):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://example.invalid"))

    p = AnthropicProvider(client=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    with pytest.raises(Exception) as e:
        list(p.chat("S", [], []))
    assert getattr(e.value, "code", None) == "network"


def test_provider_error_speaks_an_apology_and_keeps_memory_clean(rig):
    from reachy.ai.providers import ProviderError

    class Failing(FakeProvider):
        def chat(self, *a, **kw):
            self.calls.append(a)
            raise ProviderError("network", "offline")
            yield  # pragma: no cover

    r = rig()
    r.brain.provider = Failing()
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="hello")
    assert r.types("error")[-1]["code"] == "network" and "Sorry" in r.said[0]
    assert 1 not in r.brain.memory


# --- tools --------------------------------------------------------------------------------------
def test_tools_reach_the_right_controls(rig):
    tools = [("do", {"behaviour": "tilt_left"}), ("play_dance", {"name": "groovy_sway"}),
             ("look", {"yaw_deg": 90, "pitch_deg": 5}), ("follow", {"target": "3"}),
             ("set_following", {"on": False}), ("set_camera", {"on": False}), ("listen", {"on": True}),
             ("stay_awake", {"minutes": 30}), ("go_to_sleep", {}), ("play_emotion", {"name": "nope"})]
    r = rig(say("Okay, here we go.", *tools))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="do all the things")
    assert until(lambda: ("run_fn", "tilt") in r.ctl.ran and ("move", "groovy_sway") in r.ctl.ran)
    p = r.presence
    assert p.called("look")[0][1] == (60.0, 5.0)  # clamped
    assert p.called("follow")[0][1] == (3,)
    assert p.called("set_following")[0][1] == (False,)
    assert p.called("set_camera")[0][1] == (False,)
    assert p.called("set_listening_pose")[0][1] == (True,)
    assert p.called("sleep") and p.called("stay_awake")[0][1] == (30.0,)
    assert p.called("set_conversing")[0][1] == (True,)
    results = r.brain.pending[1]
    assert results[-1]["is_error"] is True and "nope" in results[-1]["content"]


def test_look_at_scene_sends_the_picture_back_before_answering(rig):
    r = rig(say("", ("look_at_scene", {})), say("I see a counter full of bread."))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="what do you see")
    assert len(r.provider.calls) == 2
    result = r.provider.calls[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and result["content"][0]["type"] == "image"
    assert result["content"][0]["source"]["media_type"] == "image/jpeg"
    assert r.said == ["I see a counter full of bread."]


def test_tool_list_and_system_prompt(settings):
    settings.update({"name": "Pip", "location": "a bakery in Bangalore", "personality_preset": "calm"})
    names = [t["name"] for t in build_tools(MOVES)]
    assert {"stay_silent", "play_emotion", "play_dance", "do", "look", "follow", "set_following", "look_at_scene",
            "set_camera", "listen", "go_to_sleep", "stay_awake"} == set(names)
    emo = next(t for t in build_tools(MOVES) if t["name"] == "play_emotion")
    assert emo["input_schema"]["properties"]["name"]["enum"] == ["cheerful1", "sad1"] and emo["strict"]
    assert "play_dance" not in [t["name"] for t in build_tools([])]
    prompt = system_prompt(settings)
    for bit in ("You are Pip", "bakery in Bangalore", "Engagement style: reserved", "stay_silent",
                "You are a robot", "No markdown", "one or two short sentences", "keep no personal data"):
        assert bit in prompt, bit


# --- expression rules ---------------------------------------------------------------------------
def test_expression_rules():
    c = Clock()
    x = ExpressionRules(min_gap_s=4, clock=c)
    tilt = x.on_sentence("Would you like a coffee?", model_moved=False)
    assert tilt[0] == "tilt" and tilt[1]["amp_deg"] < 12
    c.t += 1
    assert x.on_sentence("Wow, amazing!", model_moved=False) is None  # rate limited
    c.t += 4
    assert x.on_sentence("That is wonderful news.", model_moved=False)[0] == "antennas_happy"
    c.t += 4
    assert x.on_sentence("Have a nice day!", model_moved=True) is None  # the model moved itself
    assert x.on_sentence("It is on the left.", model_moved=False) is None
    assert x.on_reply_end(model_moved=False)[0] == "nod"
    c.t += 4
    assert x.on_sentence("Really?", False)[1]["side"] == -tilt[1]["side"]  # alternates


def test_expressions_fire_when_the_model_chose_no_motion(rig):
    r = rig(say("Would you like to try a sample?"))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="what's this")
    assert ("run_fn", "expr:tilt") in r.ctl.ran
    r2 = rig(say("Would you like to try a sample?", ("do", {"behaviour": "nod"})))
    r2.presence.people_list = [CLOSE]
    r2.send(type="heard", text="what's this")
    assert not [x for x in r2.ctl.ran if x[1].startswith("expr:")]


def test_listening_pose_follows_speech(rig):
    r = rig()
    r.send(type="speech_start")
    r.send(type="speech_end")
    assert [c[1][0] for c in r.presence.called("set_listening_pose")] == [True, False]


# --- settings -----------------------------------------------------------------------------------
def test_ai_settings_defaults_and_validation(settings):
    s = settings.public()
    assert s["sleep_after_min"] == 15 and s["wake_on"] == ["name"] and s["reply_mode"] == "smart"
    assert s["followup_s"] == 20 and s["ai_daily_budget_usd"] == 2.0 and s["provider"] == "anthropic"
    assert s["model"] == "claude-haiku-5-5" and s["openai_key_set"] is False
    out = settings.update({"ai_daily_budget_usd": 5, "wake_on": ["name", "face", "name"], "model": " "})
    assert out["ai_daily_budget_usd"] == 5.0 and out["wake_on"] == ["name", "face"] and out["model"] == DEFAULT_MODEL
    for bad in ({"reply_mode": "loud"}, {"wake_on": ["smell"]}, {"provider": "x"}, {"followup_s": 0},
                {"ai_daily_budget_usd": True}, {"sleep_after_min": 0}):
        with pytest.raises(SettingsError):
            settings.update(bad)
    assert "Engagement style" in settings.personality_text()


# --- the service and the endpoints ----------------------------------------------------------------
fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from reachy import ReachyMini  # noqa: E402
from reachy.ai.service import AIService  # noqa: E402
from reachy.dashboard import create_app  # noqa: E402
from reachy.dashboard.app import Devices  # noqa: E402


class SayHub:
    def __init__(self):
        self.said = []

    def say(self, text, voice=None, stop=None, **kw):
        self.said.append((text, voice))


@pytest.fixture()
def app_client(settings, tmp_path):
    mini = ReachyMini(sim=True)
    hub = SayHub()
    made = {}

    def presence_factory(ctl, bus, camera_factory, hub_, settings_, **kw):
        p = FakePresence()
        p.bus = bus
        made["presence"] = p
        return p

    def provider_factory(s):
        if not s.api_key:
            raise NoKey()
        made["provider"] = FakeProvider(say("Hello! Welcome to the shop.", ("do", {"behaviour": "nod"})))
        return made["provider"]

    def ai_factory(ctl, settings_, get_hub, camera):
        return AIService(ctl, settings_, get_hub, camera, bus_factory=EventBus, presence_factory=presence_factory,
                         provider_factory=provider_factory, moves=lambda: MOVES,
                         guard=CostGuard(settings_, path=tmp_path / "usage.json"))

    app = create_app(mini, hub=hub, settings=settings, power_monitor=False, stt=lambda a: "",
                     devices=Devices(sound_card=lambda: True, camera=lambda: True, interval=60),
                     static_dir=tmp_path / "static", ai_factory=ai_factory)
    with TestClient(app) as c:
        c.made, c.hub, c.ai = made, hub, app.state.ai
        yield c
    mini.close()


def test_ai_endpoints_no_key_reflexes_only_and_state(app_client):
    c = app_client
    r = c.post("/api/ai/start")
    assert r.status_code == 409 and r.json()["code"] == "no_key"
    assert c.get("/api/ai/state").json()["running"] is False
    r = c.post("/api/ai/start?brain=false")
    assert r.status_code == 200 and r.json()["running"] is True and r.json()["brain"] is False
    s = c.get("/api/ai/state").json()
    for k in ("running", "brain", "presence", "people", "following", "camera", "listening", "speaking",
              "turns_today", "cost_today"):
        assert k in s
    assert s["presence"] == "engaged" and c.made["presence"].started
    assert c.get("/api/status").json()["ai"] is True
    assert c.post("/api/talk/start").json()["code"] == "ai_running"
    r = c.post("/api/ai/stop")
    assert r.json()["running"] is False and c.made["presence"].stopped


def test_ai_events_websocket_carries_bus_and_brain_events(app_client):
    c = app_client
    c.put("/api/settings", json={"api_key": "sk-ant-test-not-real"})
    assert c.post("/api/ai/start").json()["brain"] is True
    with c.websocket_connect("/api/ai/events") as ws:
        first = ws.receive_json()
        assert first["type"] == "state" and first["state"]["brain"] is True
        p = c.made["presence"]
        p.people_list = [CLOSE]
        p.bus.publish({"type": "heard", "text": "hello robot"})
        seen = []
        while not any(m["type"] == "turn_end" for m in seen):
            seen.append(ws.receive_json())
        types = [m["type"] for m in seen]
        assert types[0] == "heard" and "thinking" in types and "action" in types and "reply" in types
        assert [m["text"] for m in seen if m["type"] == "reply"] == ["Hello! Welcome to the shop."]
    assert [t for t, _ in c.hub.said] == ["Hello! Welcome to the shop."]
    assert c.hub.said[0][1] == "Samantha"  # the settings' voice
    s = c.get("/api/ai/state").json()
    assert s["turns_today"] == 1 and s["cost_today"] > 0
    c.post("/api/ai/stop")
    assert c.ai.brain is None


def test_conversing_while_the_followup_window_is_open(rig):
    r = rig(say("Hello, how can I help?"))
    r.presence.people_list = [CLOSE]
    r.send(type="heard", text="hello")
    assert [c[1][0] for c in r.presence.called("set_conversing")] == [True]
    r.clock.t += 25  # past followup_s
    assert until(lambda: [c[1][0] for c in r.presence.called("set_conversing")] == [True, False])


def test_a_greeting_with_the_name_gets_a_real_answer_not_yes():
    from reachy.ai.brain import _social
    assert _social("Hello Jainam.") and _social("Good morning, Cutu") and _social("Bye Cutu!")
    assert not _social("Hey Jainam") and not _social("Jainam?")
