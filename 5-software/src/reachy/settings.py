"""The owner's settings: name, where the robot lives, personality, voice, AI key, auto wake-up.

Stored in `~/.reachy/settings.json` (or `$REACHY_HOME/settings.json`), readable by the owner
only (chmod 600): the Anthropic API key lives there. The key is write-only through the app:
`public()` never includes it, only whether one is set.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

log = logging.getLogger("reachy.settings")

PRESETS = [
    {"id": "friendly", "label": "Friendly greeter",
     "text": "You are warm and welcoming. You greet everyone who comes by, make them feel at home, "
             "and ask how their day is going. You keep things light and kind. "
             "Engagement style: friendly. You answer anyone who talks to you and may greet a "
             "newcomer briefly, but you never butt into a conversation between other people."},
    {"id": "playful", "label": "Playful buddy",
     "text": "You are cheerful, cheeky and full of energy. You love jokes, little games and "
             "dancing, and you get excited easily. You are never mean, just fun. "
             "Engagement style: chatty. When someone near you says something you can add to, "
             "you may chime in with a short fun remark, but you stop at once if they seem busy."},
    {"id": "calm", "label": "Calm helper",
     "text": "You are calm, gentle and patient. You speak softly and simply, listen carefully, "
             "and help people one small step at a time. You never rush anyone. "
             "Engagement style: reserved. You speak only when someone clearly talks to you; "
             "otherwise you stay quiet and simply look attentive."},
    {"id": "shop", "label": "Shop assistant",
     "text": "You help out in the shop. You welcome customers, tell them a little about the place, "
             "and point them to the staff for prices, orders and payment. You are polite and "
             "helpful, and you never make up prices or promises. "
             "Engagement style: friendly. You answer customers who talk to you, but you never "
             "interrupt staff talking with a customer or customers talking among themselves."},
]
PRESET_IDS = {p["id"] for p in PRESETS} | {"custom"}

DEFAULTS = {
    "first_run_done": False,
    "name": "Reachy",
    "name_aliases": [],  # how whisper writes the name in the owner's voice ("Teach me my name")
    "location": "",
    "personality_preset": "friendly",
    "personality": "",
    "voice": "Samantha",
    "api_key": "",
    "auto_wake": True,
    # The power monitor only displays on/off unless this is set (owner): then a
    # confirmed off prepares the sleep pose (never near a move) and off -> on wakes (auto_wake).
    "power_actions": False,
    # AI mode (docs/ai-mode.md)
    "sleep_after_min": 15,
    "wake_on": ["name"],
    "reply_mode": "smart",
    "followup_s": 20.0,
    "ai_daily_budget_usd": 2.0,
    "ai_turns_per_min": 6,
    "provider": "anthropic",
    "openai_key": "",
    "model": "claude-haiku-5-5",
    # speech-to-text for conversation (waking always uses the light base.en): "fast" = base.en,
    # "accurate" = a stronger model (voice.STT_MODELS; tools/stt_eval.py)
    "stt_model": "accurate",
}
LIMITS = {"name": 40, "location": 200, "personality": 2000, "voice": 80, "api_key": 400, "openai_key": 400,
          "model": 80}
WRITABLE = set(DEFAULTS)
SECRETS = ("api_key", "openai_key")  # write-only: never returned, only whether one is set
WAKE_ON = ("name", "face", "motion_voice")
REPLY_MODES = ("smart", "name_only", "chatty")
PROVIDERS = ("anthropic", "openai")
STT_CHOICES = ("fast", "accurate")
MAX_ALIASES = 8
RANGES = {"sleep_after_min": (1, 240), "followup_s": (3.0, 120.0), "ai_daily_budget_usd": (0.0, 100.0),
          "ai_turns_per_min": (1, 60)}


def home() -> Path:
    env = os.environ.get("REACHY_HOME")
    return Path(env).expanduser() if env else Path.home() / ".reachy"


class SettingsError(ValueError):
    pass


class Settings:
    """Load once, update atomically. Thread-safe."""

    def __init__(self, path: Path | None = None):
        self.path = path or home() / "settings.json"
        self._lock = threading.Lock()
        self._data = dict(DEFAULTS)
        self._load()

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            log.warning("settings unreadable (%s): using defaults", e)
            return
        if isinstance(raw, dict):
            for k in WRITABLE:
                if k not in raw:
                    continue
                try:
                    self._data[k] = _check(k, raw[k])
                except SettingsError:
                    pass

    def _save(self) -> None:
        d = self.path.parent
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".settings-", suffix=".json")
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
            os.replace(tmp, self.path)
            os.chmod(self.path, 0o600)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    _MISSING = object()

    def get(self, key: str, default=_MISSING):
        with self._lock:
            if default is Settings._MISSING:
                return self._data[key]
            return self._data.get(key, default)

    @property
    def api_key(self) -> str:
        """The stored key, else $ANTHROPIC_API_KEY, else ""."""
        return self.get("api_key") or os.environ.get("ANTHROPIC_API_KEY", "")

    @property
    def openai_key(self) -> str:
        """The stored OpenAI key, else $OPENAI_API_KEY, else ""."""
        return self.get("openai_key") or os.environ.get("OPENAI_API_KEY", "")

    def public(self) -> dict:
        with self._lock:
            out = {k: (list(v) if isinstance(v, list) else v) for k, v in self._data.items() if k not in SECRETS}
            for k in SECRETS:
                out[f"{k}_set"] = bool(self._data[k])
        out["presets"] = [dict(p) for p in PRESETS]
        return out

    def update(self, changes: dict) -> dict:
        """Apply a subset of the writable fields (others ignored). Raises SettingsError."""
        clean = {}
        for k, v in changes.items():
            if k not in WRITABLE:
                continue  # read-only fields sent back by the page (presets, api_key_set) are fine
            clean[k] = _check(k, v)
        with self._lock:
            if ("name" in clean and "name_aliases" not in clean
                    and clean["name"].lower() != str(self._data["name"]).lower()):
                clean["name_aliases"] = []  # learned for the old name: they would wake it on that
            self._data.update(clean)
            self._save()
        return self.public()

    # --- the conversation's instructions --------------------------------------------------
    def personality_text(self) -> str:
        preset = self.get("personality_preset")
        extra = self.get("personality")
        base = next((p["text"] for p in PRESETS if p["id"] == preset), "")
        return "\n".join(t for t in (base, extra) if t)

    def system_prompt(self) -> str:
        name = self.get("name") or "Reachy"
        location = self.get("location")
        where = f"You live in {location}. " if location else ""
        personality = self.personality_text() or PRESETS[0]["text"]
        return f"""You are {name}, a small friendly robot with a round head, two big eyes and two \
antennas. {where}You talk out loud with the people in front of you, who are not programmers.

Your personality: {personality}

How you speak:
- Everything you write is spoken aloud by a text-to-speech voice. Reply in one or two short \
sentences, in plain words. No markdown, no lists, no emoji, no stage directions like *smiles*.
- What you hear comes from speech recognition and can be garbled; if it makes no sense, say so \
kindly and ask again.

How you move and see:
- You have tools that move your head, body and antennas. Use them often and naturally, the way a \
person nods or shrugs: nod to agree, shake to disagree, tilt when curious, antennas_happy when \
pleased, antennas_sad when something is sad, look to turn towards something, dance when asked \
or when celebrating. play_move plays one of your recorded emotions or dances.
- look_with_camera shows you what your eye sees right now. Use it when someone asks what you \
see, or when seeing would help you answer.
- Motions run while you talk. In the same reply as a motion, always also write what you say."""


def _check(k: str, v):
    """A valid value for setting `k`, or SettingsError."""
    if k in SECRETS and v is None:
        v = ""
    want = type(DEFAULTS[k])
    if want is float and isinstance(v, int) and not isinstance(v, bool):
        v = float(v)  # JSON has no float/int distinction for 2 vs 2.0
    if not isinstance(v, want) or (want in (int, float) and isinstance(v, bool)):
        raise SettingsError(f"{k} must be {'a number' if want in (int, float) else want.__name__}")
    if isinstance(v, str):
        v = v.strip()
        if len(v) > LIMITS.get(k, 2000):
            raise SettingsError(f"{k} is too long (at most {LIMITS.get(k, 2000)} characters)")
    if k in RANGES:
        lo, hi = RANGES[k]
        if not lo <= v <= hi:
            raise SettingsError(f"{k} must be between {lo} and {hi}")
    if k == "personality_preset" and v not in PRESET_IDS:
        raise SettingsError(f"unknown personality preset {v!r}")
    if k == "name" and not v:
        raise SettingsError("the robot needs a name")
    if k == "wake_on":
        if not all(isinstance(x, str) and x in WAKE_ON for x in v):
            raise SettingsError(f"wake_on items must be among {', '.join(WAKE_ON)}")
        v = list(dict.fromkeys(v))
    if k == "name_aliases":
        out = []
        for x in v:
            if not isinstance(x, str):
                raise SettingsError("name_aliases must be a list of words")
            x = " ".join(re.sub(r"[^\w\s]", " ", x.lower()).split())
            if len(x) > LIMITS["name"]:
                raise SettingsError(f"a name alias is too long (at most {LIMITS['name']} characters)")
            if x and x not in out:
                out.append(x)
        v = out[:MAX_ALIASES]
    if k == "reply_mode" and v not in REPLY_MODES:
        raise SettingsError(f"reply_mode must be one of {', '.join(REPLY_MODES)}")
    if k == "provider" and v not in PROVIDERS:
        raise SettingsError(f"provider must be one of {', '.join(PROVIDERS)}")
    if k == "stt_model" and v not in STT_CHOICES:
        raise SettingsError(f"stt_model must be one of {', '.join(STT_CHOICES)}")
    if k == "model" and not v:
        v = DEFAULTS["model"]
    return v


# --- voices ----------------------------------------------------------------------------------
# natural voices first (Samantha is the default); novelty voices (Bells, Zarvox...) last
PREFERRED = ["Samantha", "Daniel", "Karen", "Moira", "Rishi", "Tessa", "Tara (English (India))",
             "Aman", "Flo (English (US))", "Flo (English (UK))", "Shelley (English (US))",
             "Shelley (English (UK))", "Reed (English (US))", "Reed (English (UK))",
             "Sandy (English (US))", "Sandy (English (UK))", "Eddy (English (US))", "Eddy (English (UK))",
             "Rocko (English (US))", "Rocko (English (UK))", "Grandma (English (US))",
             "Grandpa (English (US))", "Grandma (English (UK))", "Grandpa (English (UK))"]
NOVELTY = {"Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Wobble", "Fred",
           "Good News", "Jester", "Junior", "Kathy", "Organ", "Superstar", "Ralph", "Trinoids",
           "Whisper", "Zarvox"}

_VOICE_LINE = re.compile(r"^(.+?)\s+([a-z]{2,3}_[A-Za-z0-9]+)\s+#\s?(.*)$")


def parse_voices(out: str) -> list[dict]:
    """English voices from `say -v '?'` output, nice ones first, each name once."""
    seen, voices = set(), []
    for line in out.splitlines():
        m = _VOICE_LINE.match(line.rstrip())
        if not m:
            continue
        name, lang, sample = m.group(1).strip(), m.group(2), m.group(3).strip()
        if not lang.startswith("en") or name in seen:
            continue
        seen.add(name)
        voices.append({"name": name, "lang": lang, "sample": sample})

    def rank(v):
        n = v["name"]
        if n in PREFERRED:
            return (0, PREFERRED.index(n), n)
        return (2 if n in NOVELTY else 1, 0, n)

    return sorted(voices, key=rank)


_voices_cache: list[dict] | None = None


def list_voices(run=subprocess.run) -> list[dict]:
    """The laptop's English voices (macOS `say`); [] elsewhere. Cached after the first call."""
    global _voices_cache
    if _voices_cache is not None and run is subprocess.run:
        return _voices_cache
    if run is subprocess.run and shutil.which("say") is None:
        return []
    try:
        out = run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("could not list voices: %s", e)
        return []
    voices = parse_voices(out)
    if run is subprocess.run:
        _voices_cache = voices
    return voices


__all__ = ["PRESETS", "Settings", "SettingsError", "home", "list_voices", "parse_voices"]
