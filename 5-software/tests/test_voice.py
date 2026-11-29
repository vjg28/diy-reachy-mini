"""Voice layer tests: no audio hardware, no network, no robot (sim only)."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

from reachy import audio, voice


# --- fakes --------------------------------------------------------------------------------
class FakeMini:
    def __init__(self):
        self.calls = []
        self.lock = threading.Lock()

    def goto_target(self, **kw):
        with self.lock:
            self.calls.append(("goto", kw))

    def set_target(self, **kw):
        with self.lock:
            self.calls.append(("set", kw))

    def get_current_head_pose(self):
        return np.eye(4)


class FakeProc:
    def __init__(self, code=0, polls_before_done=0):
        self.code, self.left = code, polls_before_done
        self.terminated = False

    def poll(self):
        if self.left > 0:
            self.left -= 1
            return None
        return self.code

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        return self.code


class FakePopen:
    """Records `say` commands; the processes it returns exit with the codes given in order."""

    def __init__(self, codes):
        self.codes = list(codes)
        self.cmds = []

    def __call__(self, cmd, **kw):
        self.cmds.append(cmd)
        return FakeProc(self.codes.pop(0) if self.codes else 0)


def recording_body():
    """A Body whose behaviours only record what they were asked."""
    seen = []
    names = ["nod", "shake", "tilt", "look_around", "antennas_happy", "antennas_sad", "dance", "look"]
    behaviors = {n: (lambda n: lambda mini, **kw: seen.append((n, kw)))(n) for n in names}
    body = voice.Body(FakeMini(), behaviors)
    return body, seen


# --- speaker and device fallback ----------------------------------------------------------
SAY_LIST = "   73 MacBook Pro Speakers\n  101 USB PnP Sound Device\n"


def test_list_say_devices_parses_say_output():
    run = lambda *a, **k: NS(stdout=SAY_LIST, returncode=0)
    assert audio.list_say_devices(run=run) == ["MacBook Pro Speakers", "USB PnP Sound Device"]


def test_pick_say_device_prefers_robot_card_else_default():
    assert audio.pick_say_device(["MacBook Pro Speakers", "USB PnP Sound Device"]) == "USB PnP Sound Device"
    assert audio.pick_say_device(["MacBook Pro Speakers"]) is None


def test_say_command():
    assert audio.say_command("hi", "USB PnP Sound Device", 170) == [
        "say", "-a", "USB PnP Sound Device", "-r", "170", "--", "hi"]
    assert audio.say_command("hi", None) == ["say", "-r", "170", "--", "hi"]


def test_speaker_uses_robot_card_and_is_non_blocking():
    popen = FakePopen([0])
    sp = audio.Speaker(popen=popen, list_devices=lambda: ["MacBook Pro Speakers", "USB PnP Sound Device"])
    sp.speak("hello")
    assert popen.cmds[0][:3] == ["say", "-a", "USB PnP Sound Device"]
    assert sp.last_device == "USB PnP Sound Device"
    assert sp.is_speaking() is False  # the fake process has already exited


def test_speaker_falls_back_when_card_is_missing(caplog):
    popen = FakePopen([0])
    sp = audio.Speaker(popen=popen, list_devices=lambda: ["MacBook Pro Speakers"])
    with caplog.at_level("WARNING"):
        sp.speak("hello")
    assert "-a" not in popen.cmds[0]
    assert sp.last_device is None
    assert "default output" in caplog.text


def test_speaker_retries_on_default_when_card_drops_mid_way(caplog):
    popen = FakePopen([1, 0])  # `say -a <card>` fails (card fell off USB), the retry works
    sp = audio.Speaker(popen=popen, list_devices=lambda: ["USB PnP Sound Device"])
    sp.speak("hello")
    with caplog.at_level("WARNING"):
        sp.wait(poll=0)
    assert len(popen.cmds) == 2
    assert "-a" in popen.cmds[0] and "-a" not in popen.cmds[1]
    assert popen.cmds[1][-1] == "hello"
    assert "falling back" in caplog.text


def test_speaker_is_speaking_until_process_ends():
    procs = [FakeProc(0, polls_before_done=2)]
    sp = audio.Speaker(popen=lambda cmd, **k: procs[0], list_devices=lambda: [])
    sp.speak("hi")
    assert sp.is_speaking() and sp.is_speaking() and not sp.is_speaking()


SD_DEVICES = [
    {"name": "MacBook Pro Microphone", "max_input_channels": 1, "max_output_channels": 0},
    {"name": "MacBook Pro Speakers", "max_input_channels": 0, "max_output_channels": 2},
    {"name": "USB PnP Sound Device", "max_input_channels": 1, "max_output_channels": 2},
]


def test_pick_device_robot_card_or_default():
    assert audio.pick_device(SD_DEVICES, "input") == 2
    assert audio.pick_device(SD_DEVICES, "output") == 2
    assert audio.pick_device(SD_DEVICES[:2], "input") is None
    out_only = [{"name": "USB PnP Sound Device", "max_input_channels": 0, "max_output_channels": 2}]
    assert audio.pick_device(out_only, "input") is None
    assert audio.describe_device(SD_DEVICES, None, "input") == "the laptop's default input"


def test_ensure_mic_volume_runs_helper(monkeypatch):
    monkeypatch.setattr(audio, "_micvol_binary", lambda: ["micvol"])
    seen = []

    def run(cmd, **kw):
        seen.append(cmd)
        return NS(returncode=0, stdout="USB PnP Sound Device input element 0: volume 1.0")

    assert audio.ensure_mic_volume(1.0, run=run) is True
    assert seen == [["micvol", "1.000", "USB PnP"]]
    assert audio.ensure_mic_volume(1.0, run=lambda c, **k: NS(returncode=3, stdout="")) is False


# --- signal ---------------------------------------------------------------------------------
def test_condition_removes_hum_and_dc_and_applies_gain():
    fs = 16000
    t = np.arange(fs) / fs
    hum = 0.06 * np.sin(2 * np.pi * 60 * t) + 0.05  # the quiet card's hum floor + DC
    voice_band = 0.02 * np.sin(2 * np.pi * 1000 * t)
    out_hum = audio.condition(hum, fs)
    out_voice = audio.condition(voice_band, fs)
    tail = slice(fs // 4, None)  # past the filter's settling
    assert np.abs(out_hum[tail]).max() < 0.06 * 12 * 0.25  # hum cut by more than 4x
    assert abs(float(out_hum[tail].mean())) < 0.01  # DC gone
    gain = np.abs(out_voice[tail]).max() / 0.02
    assert 10 < gain <= 12.01  # ~12x for speech frequencies


def test_resample():
    assert audio.resample(np.ones(48000), 48000, 16000).size == 16000


def test_energy_vad_finds_end_of_utterance():
    fs = 16000
    rng = np.random.default_rng(0)
    quiet = lambda s: 0.005 * rng.standard_normal(int(fs * s))
    speech = 0.3 * np.sin(2 * np.pi * 300 * np.arange(int(fs * 1.0)) / fs)
    vad = voice.EnergyVAD(fs)
    stream = np.concatenate([quiet(1.0), speech, quiet(1.2)]).astype(np.float32)
    got = None
    for i in range(0, stream.size, 480):
        got = vad.feed(stream[i:i + 480])
        if got is not None:
            break
    assert got is not None
    assert 1.0 <= got.size / fs <= 2.3  # the speech + pre-roll + the closing silence


def test_energy_vad_ignores_clicks_and_silence():
    fs = 16000
    vad = voice.EnergyVAD(fs)
    sig = np.zeros(fs * 2, np.float32)
    sig[8000:8100] = 0.8  # a click, shorter than min_speech
    assert all(vad.feed(sig[i:i + 480]) is None for i in range(0, sig.size, 480))


# --- tool calls -> behaviours ---------------------------------------------------------------
def test_tools_cover_behaviors_and_look():
    names = {t["name"] for t in voice.TOOLS}
    assert names == {"nod", "shake", "tilt", "look_around", "antennas_happy", "antennas_sad", "dance", "look"}
    for t in voice.TOOLS:
        assert t["input_schema"]["additionalProperties"] is False
        assert t["name"] == "look" or t["name"] in voice.BEHAVIORS


@pytest.mark.parametrize("name,args,expect", [
    ("nod", {}, ("nod", {})),
    ("dance", {}, ("dance", {})),
    ("antennas_sad", {}, ("antennas_sad", {})),
    ("tilt", {"side": "left"}, ("tilt", {"side": -1})),
    ("tilt", {"side": "right"}, ("tilt", {"side": 1})),
    ("look", {"yaw_deg": 30, "pitch_deg": -10}, ("look", {"yaw_deg": 30.0, "pitch_deg": -10.0})),
])
def test_dispatch_tool_runs_behavior(name, args, expect):
    body, seen = recording_body()
    out, err = voice.dispatch_tool(body, name, args)
    assert not err and out == f"{name} started"
    assert body.wait_idle(timeout=2)
    assert seen == [expect]
    body.close()


def test_dispatch_tool_rejects_unknown():
    body, seen = recording_body()
    assert voice.dispatch_tool(body, "self_destruct", {})[1] is True
    assert voice.dispatch_tool(body, "tilt", {"side": "up"})[1] is True
    body.wait_idle(timeout=1)
    assert seen == []
    body.close()


def test_motion_runs_in_background():
    started, release = threading.Event(), threading.Event()

    def slow(mini, **kw):
        started.set()
        release.wait(2)

    body = voice.Body(FakeMini(), {"nod": slow})
    t0 = time.monotonic()
    body.do("nod")
    assert time.monotonic() - t0 < 0.1 and started.wait(1) and body.busy
    release.set()
    assert body.wait_idle(2) and not body.busy
    body.close()


def test_look_clamps_and_uses_body():
    mini = FakeMini()
    voice.look(mini, yaw_deg=200, pitch_deg=10)
    (_, kw), = mini.calls
    assert kw["body_yaw"] == pytest.approx(np.radians(60))  # the body turns; the head follows it


def test_talking_wobbles_then_returns_to_neutral():
    mini = FakeMini()
    body = voice.Body(mini, {})
    with body.talking():
        time.sleep(0.15)
    sets = [c for c in mini.calls if c[0] == "set"]
    assert sets, "no wobble"
    for _, kw in sets:  # a few degrees only
        assert np.degrees(np.arccos(np.clip((np.trace(kw["head"][:3, :3]) - 1) / 2, -1, 1))) < 6
    kind, kw = mini.calls[-1]
    from reachy.behaviors import P
    assert kind == "goto" and np.allclose(kw["head"], P())  # back to the awake pose
    body.close()


# --- brains ---------------------------------------------------------------------------------
def text(t):
    return NS(type="text", text=t)


def tool_use(name, inp, id_="tu_1"):
    return NS(type="tool_use", name=name, input=inp, id=id_)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.requests.append({**kw, "messages": [dict(m) for m in kw["messages"]]})
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def run_brain(brain, said_text):
    said, acts = [], []

    def act(name, args):
        acts.append((name, args))
        return f"{name} started", False

    brain.respond(said_text, said.append, act)
    return said, acts


def test_claude_tool_call_dispatches_and_speaks():
    client = FakeClient([
        NS(stop_reason="tool_use", content=[text("Yes, I love dancing!"), tool_use("dance", {})]),
        NS(stop_reason="end_turn", content=[text("Sure.")]),
    ])
    brain = voice.ClaudeBrain(client=client)
    said, acts = run_brain(brain, "can you dance?")
    assert acts == [("dance", {})]
    assert said == ["Yes, I love dancing!"]
    assert len(client.requests) == 1  # spoke already: no second round trip
    req = client.requests[0]
    assert req["model"] == voice.DEFAULT_MODEL and req["tools"] == voice.TOOLS
    assert "thinking" not in req  # always-on on this model; effort is the control
    # the tool result rides along with the next user message
    run_brain(brain, "nice")
    nxt = client.requests[1]["messages"][-1]["content"]
    assert nxt[0] == {"type": "tool_result", "tool_use_id": "tu_1", "content": "dance started"}
    assert nxt[1] == {"type": "text", "text": "nice"}


def test_claude_motion_without_words_asks_again():
    client = FakeClient([
        NS(stop_reason="tool_use", content=[tool_use("nod", {}, "a"), tool_use("look", {"yaw_deg": 10, "pitch_deg": 0}, "b")]),
        NS(stop_reason="end_turn", content=[text("Hello!")]),
    ])
    said, acts = run_brain(voice.ClaudeBrain(client=client), "hi")
    assert acts == [("nod", {}), ("look", {"yaw_deg": 10, "pitch_deg": 0})]
    assert said == ["Hello!"]
    results = client.requests[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]


def test_claude_error_is_spoken_and_history_rolled_back():
    client = FakeClient([RuntimeError("offline")])
    brain = voice.ClaudeBrain(client=client)
    said, _ = run_brain(brain, "hi")
    assert "can't reach" in said[0]
    assert brain.messages == []


def test_claude_refusal_is_rolled_back():
    client = FakeClient([NS(stop_reason="refusal", content=[])])
    brain = voice.ClaudeBrain(client=client)
    said, _ = run_brain(brain, "?")
    assert said and brain.messages == []


def test_make_brain_without_key_is_offline(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert isinstance(voice.make_brain(), voice.EchoBrain)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert isinstance(voice.make_brain(client=FakeClient([])), voice.ClaudeBrain)
    assert isinstance(voice.make_brain(offline=True), voice.EchoBrain)


def test_echo_brain_moves_and_speaks():
    said, acts = run_brain(voice.EchoBrain(), "Please dance for me")
    assert acts == [("dance", {})] and said
    said, acts = run_brain(voice.EchoBrain(), "the weather is odd")
    assert "the weather is odd" in said[0]


def test_conversation_turn_end_to_end_offline():
    body, seen = recording_body()
    popen = FakePopen([0, 0])
    speaker = audio.Speaker(popen=popen, list_devices=lambda: [])
    conv = voice.Conversation(body, voice.EchoBrain(), speaker, listener=None)
    conv.turn("hello robot")
    assert ("antennas_happy", {}) in seen
    assert popen.cmds and "Hi there" in popen.cmds[-1][-1]
    body.close()


def test_clean_for_speech():
    assert voice.clean_for_speech("**Hi** *waves* there `x`") == "Hi there x"


# --- packaging and CLI ----------------------------------------------------------------------
def test_core_imports_without_voice_extra():
    code = ("import sys; import reachy, reachy.cli, reachy.voice, reachy.audio; "
            "bad = {'anthropic', 'faster_whisper', 'sounddevice'} & set(sys.modules); "
            "assert not bad, bad")
    subprocess.run([sys.executable, "-c", code], check=True)


def test_cli_say_sim(monkeypatch, capsys):
    from reachy import cli

    popen = FakePopen([0])
    real = audio.Speaker.__init__

    class Quiet(audio.Speaker):
        def __init__(self):
            real(self, popen=popen, list_devices=lambda: [])

    monkeypatch.setattr(audio, "Speaker", Quiet)
    assert cli.main(["say", "--sim", "hello", "there"]) == 0
    assert popen.cmds[0][-1] == "hello there"
    assert "robot: hello there" in capsys.readouterr().out
