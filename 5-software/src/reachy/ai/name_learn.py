"""Teach me my name: record the owner saying the robot's name, learn how whisper writes it.

    learner = NameLearner(settings, hub_get, stt)
    unsubscribe = learner.subscribe(print)   # {"type": "name_learn", "step": ...} events
    learner.start("Cutu")                    # 3 tries: "Hey Cutu", "Cutu", "Hey Cutu"
    learner.state(); learner.stop()

Each try: the light turns green (`step: "listen"`), the owner speaks, the utterance is cut by
the same EnergyVAD and transcribed by the same (wake) whisper model with the same hint
(voice.transcribe + presence.whisper_hint) that AI mode uses while asleep. Every distinct transcription that is not
the name itself, not just everyday words and still sounds a bit like the name is saved to the
settings' `name_aliases` (newest first, at most 8), which presence then matches like the name.

Events (`type: "name_learn"`), by `step`:
    start         {name, total}
    wait          getting ready (the mic settles, the room's noise is measured)
    listen        {attempt, total, say}            the light is green: say it now
    speech        {attempt}                        voice heard
    transcribing  {attempt}
    heard         {attempt, text, alias, score, matched, kept, note}
    missed        {attempt, note}                  nothing heard within the time
    done          {aliases, added, saved}          aliases: everything now stored
    stopped       {}                               cancelled: nothing saved
    error         {code, message}                  no_mic / no_stt / save_failed
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

import numpy as np

from .presence import (ASLEEP_MAX_UTTERANCE_S, match_name, normalize_alias, sound_score, whisper_hint)

log = logging.getLogger("reachy.ai.name_learn")

PHRASES = ("Hey {name}", "{name}", "Hey {name}")
LISTEN_S = 8.0  # each try: wait this long for the owner to start
WARMUP_S = 0.6  # the VAD measures the room first
GAP_S = 0.8  # between tries (the light goes off)
MAX_ALIASES = 8
MIN_ALIAS_SCORE = 0.45  # a transcription must sound at least this much like the name
# everyday words: an alias made only of these would wake the robot in normal talk ("you too")
COMMON = {"a", "an", "and", "are", "at", "be", "bye", "do", "for", "go", "good", "hello", "hey", "hi", "how",
          "i", "in", "is", "it", "me", "my", "no", "of", "oh", "ok", "okay", "on", "please", "so", "thank",
          "thanks", "that", "the", "this", "to", "too", "two", "uh", "we", "what", "yeah", "yes", "you",
          "your", "watching"}


class LearnBusy(RuntimeError):
    """A learning session is already running."""


class NameLearner:
    def __init__(self, settings, hub_get: Callable[[], object], stt: Callable[..., str], *,
                 mic_factory: Callable[[], object] | None = None, vad_factory: Callable[[], object] | None = None,
                 deafen: Callable[[bool], None] | None = None, attempts: int = 3, listen_s: float = LISTEN_S,
                 warmup_s: float = WARMUP_S, gap_s: float = GAP_S, clock: Callable[[], float] = time.monotonic):
        self.settings = settings
        self._hub_get = hub_get
        self.stt = stt
        self._mic_factory = mic_factory or self._default_mic
        self._vad_factory = vad_factory or self._default_vad
        self._deafen = deafen
        self.attempts = attempts
        self.listen_s = listen_s
        self.warmup_s = warmup_s
        self.gap_s = gap_s
        self._clock = clock
        self._lock = threading.Lock()
        self._subs: list[Callable[[dict], None]] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._state = {"running": False, "step": "idle", "attempt": 0, "total": attempts, "say": "",
                       "name": "", "heard": []}

    def _default_mic(self):
        from ..audiohub import MicStream

        return MicStream(self._hub_get())

    @staticmethod
    def _default_vad():
        from ..voice import EnergyVAD

        return EnergyVAD()

    # --- events and state --------------------------------------------------------------------
    def subscribe(self, emit: Callable[[dict], None]) -> Callable[[], None]:
        with self._lock:
            self._subs.append(emit)

        def unsubscribe():
            with self._lock:
                if emit in self._subs:
                    self._subs.remove(emit)
        return unsubscribe

    def _emit(self, step: str, **fields) -> None:
        ev = {"type": "name_learn", "step": step, **fields, "t": time.time()}
        with self._lock:
            self._state["step"] = step
            for k in ("attempt", "say"):
                if k in fields:
                    self._state[k] = fields[k]
            subs = list(self._subs)
        for s in subs:
            try:
                s(ev)
            except Exception:
                log.exception("name_learn subscriber failed")

    def _aliases(self) -> list[str]:
        try:
            v = self.settings.get("name_aliases")
        except (KeyError, AttributeError):
            return []
        return list(v) if isinstance(v, list) else []

    def state(self) -> dict:
        with self._lock:
            st = dict(self._state, heard=list(self._state["heard"]))
        st["aliases"] = self._aliases()
        return st

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # --- start / stop -------------------------------------------------------------------------
    def start(self, name: str | None = None) -> dict:
        """Start a session for `name` (default: the settings' name). Raises LearnBusy."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                raise LearnBusy("already learning")
            name = (name or "").strip() or str(self.settings.get("name") or "Reachy")
            self._stop.clear()
            self._state = {"running": True, "step": "start", "attempt": 0, "total": self.attempts, "say": "",
                           "name": name, "heard": []}
            self._thread = threading.Thread(target=self._run, args=(name,), name="name-learn", daemon=True)
        self._emit("start", name=name, total=self.attempts)
        self._thread.start()
        return self.state()

    def stop(self) -> dict:
        self._stop.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=3)
        return self.state()

    def wait(self, timeout: float | None = None) -> bool:
        t = self._thread
        if t is not None:
            t.join(timeout)
        return not self.running

    # --- the session ----------------------------------------------------------------------------
    def judge(self, text: str, name: str) -> dict:
        """What one transcription teaches: the alias it gives and whether it is kept."""
        alias = normalize_alias(text)
        named = match_name(text, name)  # would the name alone have woken it?
        res = {"text": text, "alias": alias, "score": round(named.score, 2), "matched": named.matched,
               "kept": False, "note": ""}
        words = alias.split()
        if not alias:
            res["note"] = "I didn't catch a name."
        elif alias == normalize_alias(name):
            res["note"] = "Heard my name exactly."
        elif len(words) > 4:
            res["note"] = "That was more than a name."
        elif all(w in COMMON for w in words):
            res["note"] = "Too much like everyday words, so I won't use it."
        elif sound_score(alias, name) < MIN_ALIAS_SCORE:
            res["note"] = "That doesn't sound like my name, so I won't use it."
        else:
            res["kept"] = True
            res["note"] = "I already understand that." if named.matched else "Learned."
        return res

    def _run(self, name: str) -> None:
        if self._deafen:
            try:
                self._deafen(True)
            except Exception:
                log.exception("could not pause AI mode's hearing")
        mic = None
        try:
            try:
                mic = self._mic_factory()
            except Exception as e:
                log.warning("name learning: no mic (%s)", e)
                self._emit("error", code="no_mic", message=f"The microphone isn't available: {e}")
                return
            self._session(mic, name)
        except Exception as e:
            log.exception("name learning failed")
            self._emit("error", code="failed", message=str(e))
        finally:
            if mic is not None:
                try:
                    mic.close()
                except Exception:
                    pass
            if self._deafen:
                try:
                    self._deafen(False)
                except Exception:
                    log.exception("could not resume AI mode's hearing")
            with self._lock:
                self._state["running"] = False

    def _read(self, mic) -> np.ndarray:
        blk = mic.read(0.2)
        return np.zeros(0, np.float32) if blk is None else np.asarray(blk, np.float32).ravel()

    def _session(self, mic, name: str) -> None:
        from ..voice import transcribe

        same_name = name.lower() == str(self.settings.get("name") or "").lower()
        old = self._aliases() if same_name else []
        prompt, hotwords = whisper_hint(name, old, "wake")  # exactly what presence uses while asleep
        vad = self._vad_factory()
        self._emit("wait")
        end = self._clock() + self.warmup_s
        while not self._stop.is_set() and self._clock() < end:
            blk = self._read(mic)
            if blk.size:
                vad.feed(blk)
        heard: list[dict] = []
        for i in range(self.attempts):
            if self._stop.is_set():
                break
            say = PHRASES[i % len(PHRASES)].format(name=name)
            if hasattr(mic, "flush"):
                mic.flush()
            vad.reset()
            self._emit("listen", attempt=i + 1, total=self.attempts, say=say)
            utt, spoke = None, False
            deadline = self._clock() + self.listen_s
            while not self._stop.is_set() and self._clock() < deadline:
                blk = self._read(mic)
                if not blk.size:
                    continue
                u = vad.feed(blk)
                if getattr(vad, "active", False) and not spoke:
                    spoke = True
                    self._emit("speech", attempt=i + 1)
                    deadline = max(deadline, self._clock() + ASLEEP_MAX_UTTERANCE_S + 1.0)  # let them finish
                if u is not None:
                    utt = u
                    break
            if self._stop.is_set():
                break
            if utt is None:
                res = {"attempt": i + 1, "text": "", "alias": "", "kept": False, "note": "I didn't hear anything."}
                self._record(res)
                self._emit("missed", attempt=i + 1, note=res["note"])
                continue
            self._emit("transcribing", attempt=i + 1)
            try:
                text = (transcribe(self.stt, utt[: int(16000 * ASLEEP_MAX_UTTERANCE_S)], prompt=prompt,
                                   hotwords=hotwords, purpose="wake") or "").strip()
            except Exception as e:
                log.warning("name learning: speech-to-text failed: %s", e)
                self._emit("error", code="no_stt", message=f"Speech-to-text isn't available: {e}")
                return
            res = {"attempt": i + 1, **self.judge(text, name)}
            log.info("name learning: heard %r -> alias %r score %.2f (%s)", text, res["alias"], res["score"],
                     res["note"])
            heard.append(res)
            self._record(res)
            self._emit("heard", **res)
            if i + 1 < self.attempts:
                self._stop.wait(self.gap_s)
        if self._stop.is_set():
            self._emit("stopped")
            return
        added = []
        for r in heard:
            if r["kept"] and r["alias"] not in added:
                added.append(r["alias"])
        merged = list(dict.fromkeys(added + old))[:MAX_ALIASES]
        saved = False
        if added:
            changes = {"name_aliases": merged}
            if not same_name:
                changes["name"] = name  # first-run: the name being typed is the one learned
            try:
                self.settings.update(changes)
                saved = True
            except Exception as e:
                log.warning("name learning: could not save: %s", e)
                self._emit("error", code="save_failed", message=str(e))
                return
        self._emit("done", aliases=self._aliases(), added=added, saved=saved)

    def _record(self, res: dict) -> None:
        with self._lock:
            self._state["heard"].append(res)


__all__ = ["COMMON", "LearnBusy", "NameLearner", "PHRASES"]
