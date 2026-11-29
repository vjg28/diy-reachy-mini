"""Speech-to-text quality: the transcript guard (prompt echoes, stock phrases, segment stats),
the whisper hint, and which model each job uses. Fakes only: no whisper, no audio hardware.

The measured side (word error rate, latency, real hallucinations) is tools/stt_eval.py."""

from __future__ import annotations

from types import SimpleNamespace as NS

import numpy as np
import pytest

from reachy import voice
from reachy.ai.bus import EventBus
from reachy.ai.presence import PresenceEngine, find_name, whisper_hint
from reachy.dashboard.live import SharedSTT
from reachy.settings import Settings, SettingsError

SILENCE = np.zeros(16000, np.float32)


def seg(text, nsp=0.02, lp=-0.3, cr=1.0):
    return NS(text=" " + text, no_speech_prob=nsp, avg_logprob=lp, compression_ratio=cr)


def guard(text_or_segs, prompt=None, speech_s=1.0, **kw):
    segs = [seg(text_or_segs, **kw)] if isinstance(text_or_segs, str) else text_or_segs
    return voice.guard_transcript(segs, prompt, speech_s=speech_s)[0]


# --- prompt echoes -------------------------------------------------------------------------------
OLD_PROMPT = "A chat with Cutu (also written q2, cute too), a small friendly robot. Hey Cutu!"


@pytest.mark.parametrize("text", [
    "A chat with Cutu.", "A chat with Cutu, a small friendly robot.", "a chat with Reachy",
    "Cutu, also written Q2.", "A small friendly robot.", OLD_PROMPT, OLD_PROMPT + " " + OLD_PROMPT,
])
def test_the_old_prompts_phrasing_is_always_an_echo(text):
    for prompt in (OLD_PROMPT, whisper_hint("Cutu")[0], None):
        assert voice.prompt_echo(text, prompt), (text, prompt)
        assert guard(text, prompt) == ""


def test_a_transcript_that_mostly_repeats_the_prompt_is_an_echo():
    prompt = "Hey Cutu! Hi Cutu, hello Cutu."
    assert voice.prompt_echo("Hey Cutu! Hi Cutu, hello Cutu.", prompt)  # all of it
    assert voice.prompt_echo("Hi Cutu, hello Cutu, hey Cutu.", prompt)  # 4+ words, all from it
    assert voice.prompt_echo("hey cutu hi cutu hello", prompt)


@pytest.mark.parametrize("text", [
    "Hey Cutu, what's your name?", "what are you up to", "Hello Cutu, how are you?", "Cutu", "Hey Cutu!",
    "I had a chat with my friend", "how much is this",
])
def test_real_speech_is_not_an_echo(text):
    assert not voice.prompt_echo(text, whisper_hint("Cutu", ["q2"])[0])
    assert not voice.prompt_echo(text, whisper_hint("Cutu", ["q2"], "conversation")[0])


def test_the_prompts_own_words_need_speech_under_them():
    prompt = whisper_hint("Cutu")[0]
    # the chair scrape the old prompt turned into "Hey Cutu!" (base.en: no_speech 0.82, logprob -0.85)
    assert guard("Hey Cutu!", prompt, nsp=0.82, lp=-0.85) == ""
    assert guard("Hey Cutu!", prompt, nsp=0.4, lp=-0.3, speech_s=0.1) == ""  # Silero: no speech
    assert guard("Hey Cutu!", prompt, nsp=0.03, lp=-0.3, speech_s=0.6) == "Hey Cutu!"  # someone said it
    assert guard("Cutu.", prompt, nsp=0.05, speech_s=0.3) == "Cutu."


# --- stock phrases ---------------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["Thank you.", "Thanks for watching!", "you", ".", "...", "Bye.", "Okay.",
                                  "[BLANK_AUDIO]", "(music)", "Thank you very much."])
def test_stock_phrases_without_speech_are_dropped(text):
    assert voice.is_junk(text)
    assert guard(text, nsp=0.7, lp=-0.4) == ""  # whisper thought it was silence
    assert guard(text, nsp=0.1, speech_s=0.05) == ""  # Silero heard no speech


def test_stock_phrases_said_for_real_are_kept():
    assert guard("Thank you very much.", nsp=0.01, speech_s=0.9) == "Thank you very much."
    assert guard("Okay.", nsp=0.05, speech_s=0.4) == "Okay."


def test_ordinary_sentences_are_not_junk():
    for text in ("what are you up to", "thank you for the cake", "you are cute", "no thank you just looking"):
        assert not voice.is_junk(text)


def test_without_a_speech_measure_the_audio_is_measured(monkeypatch):
    calls = []
    monkeypatch.setattr(voice, "speech_seconds", lambda a: calls.append(a.size) or 0.0)
    assert voice.guard_transcript([seg("Thank you.")], None, SILENCE)[0] == ""
    assert calls == [16000]
    calls.clear()
    assert voice.guard_transcript([seg("how much is this")], None, SILENCE)[0] == "how much is this"
    assert calls == []  # ordinary speech: no extra work


def test_speech_seconds_finds_no_speech_in_silence_and_noise():
    rng = np.random.default_rng(1)
    assert voice.speech_seconds(SILENCE) == 0.0
    assert voice.speech_seconds(np.zeros(0, np.float32)) == 0.0
    assert voice.speech_seconds((0.01 * rng.standard_normal(16000 * 2)).astype(np.float32)) < 0.25


# --- segment statistics --------------------------------------------------------------------------
def test_segment_thresholds():
    ok = voice.segment_problem
    assert ok(seg("hi", nsp=0.05, lp=-0.3, cr=1.2)) is None
    # silence: whisper's no_speech_prob over 0.6 with unsure words, or over 0.9 alone
    assert ok(seg("hi", nsp=voice.NO_SPEECH_PROB + 0.01, lp=voice.NO_SPEECH_LOGPROB - 0.01))
    assert ok(seg("hi", nsp=voice.NO_SPEECH_PROB + 0.01, lp=voice.NO_SPEECH_LOGPROB + 0.1)) is None
    assert ok(seg("hi", nsp=voice.NO_SPEECH_ALONE, lp=-0.1))
    # guessed words, and loops
    assert ok(seg("hi", lp=voice.MIN_AVG_LOGPROB - 0.01))
    assert ok(seg("hi", lp=voice.MIN_AVG_LOGPROB + 0.01)) is None
    assert ok(seg("la la la", cr=voice.MAX_COMPRESSION + 0.1))
    assert ok(seg("la la la", cr=voice.MAX_COMPRESSION)) is None
    assert voice.NO_SPEECH_PROB == 0.6 and voice.MIN_AVG_LOGPROB == -1.0 and voice.MAX_COMPRESSION == 2.4


def test_bad_segments_go_and_good_ones_stay():
    text, why = voice.guard_transcript([seg("how much is this"), seg("Thank you.", nsp=0.95)], None,
                                       speech_s=1.2)
    assert text == "how much is this" and len(why) == 1 and "no speech" in why[0]


# --- the whisper hint --------------------------------------------------------------------------------
def test_the_hint_names_the_robot_without_a_sentence_to_parrot():
    for purpose in voice.PURPOSES:
        prompt, hot = whisper_hint("Cutu", ["q2", "cute too"], purpose)
        assert "Cutu" in prompt and "q2" in prompt and "cute too" in prompt
        low = prompt.lower()
        assert "a chat with" not in low and "robot" not in low and "also written" not in low
        assert len(voice.norm_words(prompt)) <= 12
        assert not voice.prompt_echo("Hey Cutu", prompt)
    assert whisper_hint("Cutu")[0] == whisper_hint("Cutu", (), "wake")[0]  # name learning = asleep


@pytest.mark.parametrize("heard", ["Hey Cutu!", "Hey, Cutu.", "Cutu.", "Hey Q2.", "Hello Cutu, how are you?"])
def test_a_real_hey_cutu_survives_the_guard_and_wakes(heard):
    prompt = whisper_hint("Cutu", ["q2"])[0]
    text = guard(heard, prompt, nsp=0.03, lp=-0.35, speech_s=0.7)
    assert text == heard and find_name(text, "Cutu") is not None


# --- which model for which job -------------------------------------------------------------------
def test_waking_always_uses_the_light_model():
    for setting in (None, "fast", "accurate", "distil-small.en"):
        assert voice.stt_model_for("wake", setting) == voice.WAKE_STT_MODEL == "base.en"


def test_conversation_follows_the_setting():
    assert voice.stt_model_for("conversation", "fast") == "base.en"
    assert voice.stt_model_for("conversation", "accurate") == voice.STT_MODELS["accurate"] != "base.en"
    assert voice.stt_model_for("conversation", None) == voice.STT_MODELS[voice.DEFAULT_STT_MODEL]
    assert voice.stt_model_for("conversation", "distil-small.en") == "distil-small.en"


class Model:
    def __init__(self, name):
        self.name = name
        self.calls = []

    def __call__(self, audio, prompt=None, hotwords=None):
        self.calls.append(prompt)
        return f"{self.name}: {prompt}"


def test_the_pool_loads_lazily_shares_and_picks_per_job():
    made = []
    setting = {"stt_model": "accurate"}

    def factory(name):
        made.append(name)
        return Model(name)

    pool = SharedSTT(factory, settings=setting)
    assert made == [] and pool.loaded == []  # nothing until first use
    assert pool(SILENCE, purpose="wake", prompt="Cutu.") == "base.en: Cutu."
    assert pool(SILENCE) == f"{voice.STT_MODELS['accurate']}: None"  # plain call: conversation
    assert pool(SILENCE, purpose="conversation", prompt="x") == f"{voice.STT_MODELS['accurate']}: x"
    pool(SILENCE, purpose="wake")
    assert made == ["base.en", voice.STT_MODELS["accurate"]]  # each loaded once, then shared
    setting["stt_model"] = "fast"
    assert pool(SILENCE, purpose="conversation") == "base.en: None"
    assert made == ["base.en", voice.STT_MODELS["accurate"]]  # fast = the wake model, already loaded


def test_a_factory_without_a_name_makes_one_model_for_everything():
    made = []

    def factory():
        made.append(1)
        return Model("one")

    pool = SharedSTT(factory)
    pool(SILENCE, purpose="wake")
    pool(SILENCE, purpose="conversation")
    assert made == [1]


def test_the_default_pool_turns_silero_on_for_conversation_only(monkeypatch):
    built = []

    class FakeWhisper:
        def __init__(self, name, beam_size=1, vad=False, **kw):
            built.append((name, vad))

        def __call__(self, audio, prompt=None, hotwords=None):
            return ""

    monkeypatch.setattr(voice, "WhisperSTT", FakeWhisper)
    pool = voice.STTPool(setting="accurate")
    pool(SILENCE, purpose="wake")
    pool(SILENCE, purpose="conversation")
    assert built == [("base.en", False), (voice.STT_MODELS["accurate"], True)]


def engine(settings, state):
    eng = PresenceEngine(NS(asleep=state == "asleep", busy=False, calls=[], wake=lambda: None), EventBus(),
                         None, None, settings, clock=lambda: 1000.0)
    eng._state = state
    return eng


@pytest.mark.parametrize("state,purpose", [("asleep", "wake"), ("idle", "conversation"),
                                           ("conversing", "conversation")])
def test_presence_asks_for_the_model_of_its_state(state, purpose):
    got = []

    class Pool:
        def __call__(self, audio, purpose="conversation", **hints):
            got.append((purpose, hints["prompt"]))
            return "hello"

    eng = engine({"name": "Cutu"}, state)
    eng._stt = Pool()
    eng.transcribe(SILENCE)
    assert got == [(purpose, whisper_hint("Cutu", (), purpose)[0])]


def test_presence_builds_a_pool_from_the_setting():
    eng = engine({"name": "Cutu", "stt_model": "fast"}, "idle")
    pool = eng._stt_obj()
    assert isinstance(pool, voice.STTPool) and pool.model_name("conversation") == "base.en"
    assert pool.model_name("wake") == "base.en" and pool.loaded == []


# --- WhisperSTT applies the guard ----------------------------------------------------------------
def whisper_with(segments, duration_after_vad=1.0, vad=False):
    stt = object.__new__(voice.WhisperSTT)
    stt.name, stt.beam_size, stt.vad, stt.hotwords_ok, stt.last = "fake", 1, vad, True, {}
    seen = {}

    def transcribe(audio, **kw):
        seen.update(kw)
        return iter(segments), NS(duration_after_vad=duration_after_vad)

    stt.model = NS(transcribe=transcribe)
    return stt, seen


def test_whisper_drops_its_prompt_and_passes_vad_for_conversation():
    stt, seen = whisper_with([seg("A chat with Cutu.")], vad=True)
    assert stt(SILENCE, prompt=whisper_hint("Cutu")[0]) == ""
    assert seen["vad_filter"] is True and seen["initial_prompt"] == whisper_hint("Cutu")[0]
    assert stt.last["raw"] == "A chat with Cutu." and "repeats the prompt" in stt.last["dropped"][0]
    stt, seen = whisper_with([seg("what are you up to")])
    assert stt(SILENCE) == "what are you up to" and "vad_filter" not in seen
    assert seen["initial_prompt"] == voice.WhisperSTT.PROMPT


def test_whisper_uses_silero_duration_as_the_speech_measure():
    stt, _ = whisper_with([seg("Thank you.", nsp=0.05)], duration_after_vad=0.0, vad=True)
    assert stt(SILENCE) == ""  # Silero found nothing: the stock phrase goes
    stt, _ = whisper_with([seg("Thank you.", nsp=0.05)], duration_after_vad=0.8, vad=True)
    assert stt(SILENCE) == "Thank you."


# --- the setting ---------------------------------------------------------------------------------
def test_the_stt_model_setting(tmp_path):
    s = Settings(tmp_path / "settings.json")
    assert s.get("stt_model") == voice.DEFAULT_STT_MODEL
    assert s.update({"stt_model": "fast"})["stt_model"] == "fast"
    with pytest.raises(SettingsError):
        s.update({"stt_model": "huge"})
    assert Settings(tmp_path / "settings.json").get("stt_model") == "fast"


# --- real drops seen at the robot (live log) -------------------------------------------------
@pytest.mark.parametrize("text,lp", [
    ("I have a question for you.", -1.01), ("The transcription is not very good.", -1.01),
    ("I'm going to go for the other side.", -1.07), ("Jainam is very beautiful.", -1.14),
])
def test_real_speech_a_metre_away_is_kept(text, lp):
    out, why = voice.guard_transcript([seg(text, nsp=0.1, lp=lp)], "Hey Jainam! Hi Jainam.", speech_s=1.8)
    assert out == text, why


def test_low_confidence_without_speech_is_still_dropped():
    out, _ = voice.guard_transcript([seg("I have a question for you.", nsp=0.1, lp=-1.05)], None, speech_s=0.2)
    assert out == ""


def test_a_looping_sentence_is_dropped():
    loop = "I'm a beginner. I'm a professional. I'm a professional. I'm a professional."
    out, why = voice.guard_transcript([seg(loop, lp=-0.9)], None, speech_s=3.0)
    assert out == "" and "over and over" in why[-1]


def test_the_name_over_seconds_of_speech_is_kept():
    out, why = voice.guard_transcript([seg("Hi Jainam.", nsp=0.53, lp=-0.5)], "Hey Jainam! Hi Jainam.", speech_s=3.75)
    assert out == "Hi Jainam.", why
