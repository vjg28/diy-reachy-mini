"""Speech-to-text evaluation: word error rate, name recognition, hallucinations and latency per model.

    uv run --extra voice python tools/stt_eval.py gen                 # make the audio (data/stt_eval/)
    uv run --extra voice python tools/stt_eval.py run --model base.en # one model, in its own process
    uv run --extra voice python tools/stt_eval.py run --model small.en --threads 4
    uv run --extra voice python tools/stt_eval.py prompts             # prompt variants on the wake model
    uv run --extra voice python tools/stt_eval.py report              # the tables, from data/stt_eval/*.json

The clips: ~20 short shop-style sentences said by macOS `say` in several voices (US, UK and
Indian English), made to sound like the robot's mic: a little room echo, quiet (the card's
level at 100 % and at the 33 % the owner once had), pink noise, 50 Hz mains hum with harmonics,
16-bit quantisation, at 48 kHz. Then the real conditioning path: audiohub.Downsampler 48 -> 16 kHz,
audio.Conditioner (high-pass + the card's 12x gain), and voice.EnergyVAD cuts the utterance,
exactly as AI mode hears it.

"before" = what shipped until now: the sentence prompt ("A chat with Cutu, a small friendly robot.
Hey Cutu!"), no VAD, no guard. "after" = the new hint (presence.whisper_hint), Silero VAD for
conversation, and voice.guard_transcript. Non-speech: 5 s of silence, noise and hum straight into
whisper, plus short knocks / coughs / clatter cut by the VAD: nothing may come out.

Everything generated stays in data/ (gitignored). Never touches the robot, the mic or the speaker.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reachy import audio, voice  # noqa: E402
from reachy.ai.presence import match_name, whisper_hint  # noqa: E402
from reachy.audiohub import Downsampler  # noqa: E402

OUT = ROOT / "data" / "stt_eval"
FS = 48000
NAME = "Cutu"
OLD_PROMPT = f"A chat with {NAME}, a small friendly robot. Hey {NAME}!"  # the earlier prompt

UTTERANCES = [
    "what are you up to",
    "how much is this",
    "hey Cutu what's your name",
    "do you have anything without sugar",
    "can I pay by card",
    "where is the bread",
    "Cutu",
    "hey Cutu",
    "is this fresh today",
    "what time do you close",
    "can you dance for me",
    "I would like two of these please",
    "do you have something for a birthday",
    "what do you recommend",
    "thank you very much",
    "hello Cutu how are you",
    "is there any coffee",
    "how much for the chocolate cake",
    "can you look at me",
    "good morning",
    "no thank you just looking",
    "are you a robot",
]
NAMED = {i for i, u in enumerate(UTTERANCES) if NAME.lower() in u.lower()}
VOICES = ["Samantha", "Daniel", "Rishi", "Tara (English (India))", "Aman"]
# raw card levels (before the 12x software gain): speech RMS, pink noise RMS, hum amplitude
CONDITIONS = {"robot": (0.006, 0.0005, 0.0015), "low": (0.003, 0.0004, 0.0015)}
NOISES = ["silence", "noise", "hum", "fan"]
EVENTS = ["knock", "cough", "clatter", "breath", "chair"]

_CONTRACT = {"whats": ["what", "is"], "im": ["i", "am"], "dont": ["do", "not"], "youre": ["you", "are"],
             "its": ["it", "is"], "id": ["i", "would"], "2": ["two"], "to": ["to"]}


def words(text: str) -> list[str]:
    out = []
    for w in voice.norm_words(text):
        out += _CONTRACT.get(w, [w])
    return out


def wer_counts(ref: str, hyp: str) -> tuple[int, int]:
    """(edit distance in words, reference length)."""
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
    return d[len(h)], len(r)


# --- making the audio ----------------------------------------------------------------------------
def slug(v: str) -> str:
    return v.split(" ")[0].lower()


def say_wav(text: str, voice_name: str, path: Path, score=None) -> np.ndarray:
    """`say` into a file. Some voices are not repeatable: now and then they speak seconds of
    babble (Aman, Tara) or drop the first words (Aman). So: up to five takes, each checked by
    `score(audio48k, text)` (clean-audio word errors, lower is better), the best one kept."""
    if path.exists():
        return read_wav(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    best, best_score = None, None
    for k in range(5):
        tmp = path.with_suffix(f".take{k}.wav")
        subprocess.run(["say", "-v", voice_name, "-o", str(tmp), "--data-format=LEF32@48000", text], check=True)
        x = read_wav(tmp)
        tmp.unlink()
        sc = score(x, text) if score else 0.0
        if best is None or sc < best_score:
            best, best_score = x, sc
        if sc == 0:
            break
    if best_score:
        print(f"  {path.name}: best take still has {best_score:.0%} clean word errors", flush=True)
    import wave

    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(FS)
        w.writeframes((np.clip(best, -1, 1) * 32767).astype("<i2").tobytes())
    return best


def take_checker():
    """Word errors of a clean take, by base.en with beam 5, the name left out (no model writes
    "Cutu" without a hint, that is what the eval measures)."""
    from faster_whisper import WhisperModel

    m = WhisperModel("base.en", device="cpu", compute_type="int8")

    def score(x: np.ndarray, text: str) -> float:
        segs, _ = m.transcribe(audio.resample(x, FS), language="en", beam_size=5)
        hyp = " ".join(s.text for s in segs)
        ref = " ".join(w for w in text.split() if w.lower() != NAME.lower())
        if not ref.split():
            return 0.0 if 0.3 < x.size / FS < 1.2 else 1.0
        hyp = " ".join(w for w in words(hyp) if w not in ("q2", "you", "too", "to", "two", "cutu")
                       or w in words(ref))
        e, n = wer_counts(ref, hyp)
        return e / max(n, 1)

    return score


def read_wav(path: Path) -> np.ndarray:
    import wave

    try:
        with wave.open(str(path)) as w:
            n, sw = w.getnframes(), w.getsampwidth()
            raw = w.readframes(n)
            return (np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0) if sw == 2 else \
                np.frombuffer(raw, "<f4").astype(np.float32)
    except wave.Error:  # float WAV (format 3): parse the data chunk by hand
        b = path.read_bytes()
        i = b.index(b"data")
        n = int.from_bytes(b[i + 4:i + 8], "little")
        return np.frombuffer(b[i + 8:i + 8 + n], "<f4").astype(np.float32)


def pink(n: int, rng) -> np.ndarray:
    w = rng.standard_normal(n)
    f = np.fft.rfft(w)
    k = np.arange(f.size)
    k[0] = 1
    x = np.fft.irfft(f / np.sqrt(k), n)
    return (x / (np.std(x) + 1e-12)).astype(np.float64)


def room(x: np.ndarray, rng, rt: float = 0.25, wet: float = 0.25) -> np.ndarray:
    n = int(FS * rt)
    ir = rng.standard_normal(n) * np.exp(-6.9 * np.arange(n) / n)
    ir[: int(FS * 0.003)] = 0
    ir = ir / np.sqrt(np.sum(ir ** 2))
    y = np.convolve(x, ir)[: x.size]
    return (1 - wet) * x + wet * y


def background(n: int, cond: str, rng, kind: str = "noise") -> np.ndarray:
    _, noise_rms, hum = CONDITIONS[cond]
    t = np.arange(n) / FS
    h = hum * (np.sin(2 * np.pi * 50 * t) + 0.3 * np.sin(2 * np.pi * 150 * t + 1) + 0.15 * np.sin(2 * np.pi * 250 * t))
    if kind == "silence":
        return rng.standard_normal(n) * 2e-5  # the card's own hiss, about 1 LSB
    if kind == "hum":
        return h + rng.standard_normal(n) * 2e-5
    if kind == "fan":
        b = np.cumsum(rng.standard_normal(n))
        b = b - np.convolve(b, np.ones(4801) / 4801, mode="same")
        return h + noise_rms * 2 * b / (np.std(b) + 1e-12)
    return h + noise_rms * pink(n, rng)


def quantize(x: np.ndarray) -> np.ndarray:
    return (np.round(np.clip(x, -1, 1) * 32767) / 32767).astype(np.float32)


def degrade(speech: np.ndarray, cond: str, rng) -> np.ndarray:
    level = CONDITIONS[cond][0]
    s = room(speech.astype(np.float64), rng)
    active = np.abs(s) > 0.02 * np.max(np.abs(s))
    s = s * level / (np.sqrt(np.mean(s[active] ** 2)) + 1e-12)
    pad0, pad1 = int(FS * 0.8), int(FS * 1.4)
    x = np.concatenate([np.zeros(pad0), s, np.zeros(pad1)])
    return quantize(x + background(x.size, cond, rng))


def event(kind: str, cond: str, rng) -> np.ndarray:
    """A short non-speech sound in the room, at about speech loudness."""
    level = CONDITIONS[cond][0]
    n = int(FS * 2.5)
    x = np.zeros(n)
    at = int(FS * 0.8)
    if kind == "knock":
        for k in range(3):
            m = int(FS * 0.06)
            x[at + k * int(FS * 0.18): at + k * int(FS * 0.18) + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / 300)
    elif kind == "cough":
        m = int(FS * 0.35)
        c = np.convolve(rng.standard_normal(m), np.ones(8) / 8, mode="same") * np.exp(-np.arange(m) / (FS * 0.12))
        x[at:at + m] += c
    elif kind == "clatter":
        for _ in range(25):
            p = at + rng.integers(0, int(FS * 0.6))
            m = int(FS * 0.01)
            x[p:p + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / 80) * rng.uniform(0.3, 1)
    elif kind == "breath":
        m = int(FS * 0.7)
        x[at:at + m] += pink(m, rng) * np.hanning(m)
    elif kind == "chair":
        m = int(FS * 0.5)
        t = np.arange(m) / FS
        x[at:at + m] += np.sin(2 * np.pi * (300 + 400 * t) * t) * np.hanning(m) + 0.3 * rng.standard_normal(m)
    x = room(x, rng)
    act = np.abs(x) > 0.05 * np.max(np.abs(x))
    x = x * level * 1.5 / (np.sqrt(np.mean(x[act] ** 2)) + 1e-12)
    return quantize(x + background(n, cond, rng))


def condition48(x: np.ndarray) -> np.ndarray:
    """The robot's path: 20 ms blocks -> Downsampler -> Conditioner (card gain 12x)."""
    down, cond = Downsampler(FS), audio.Conditioner(audio.STT_RATE, audio.card_gain("USB PnP"))
    blk = int(FS * 0.02)
    return np.concatenate([cond(down(x[i:i + blk])) for i in range(0, x.size, blk)])


def cut(x16: np.ndarray) -> np.ndarray | None:
    """EnergyVAD as presence uses it: the first utterance, or None."""
    vad = voice.EnergyVAD()
    for i in range(0, x16.size, 320):
        u = vad.feed(x16[i:i + 320])
        if u is not None:
            return u
    return None


def gen(args) -> None:
    rng = np.random.default_rng(7)
    check = take_checker()
    meta = []
    for v in VOICES:
        for i, text in enumerate(UTTERANCES):
            clean = say_wav(text, v, OUT / "say" / f"{slug(v)}_{i:02d}.wav", check)
            for cond in CONDITIONS:
                x16 = condition48(degrade(clean, cond, rng))
                utt = cut(x16)
                name = f"{slug(v)}_{i:02d}_{cond}"
                # not cut by EnergyVAD (too quiet / too short): whisper gets the whole clip anyway
                np.save(_mk(OUT / "clips") / f"{name}.npy", utt if utt is not None else x16[8000:])
                meta.append({"id": name, "voice": v, "i": i, "ref": text, "cond": cond, "kind": "speech",
                             "cut": utt is not None, "dur": round((utt if utt is not None else x16[8000:]).size / 16000, 2)})
    for cond in CONDITIONS:
        for k in NOISES:  # 5 s straight to whisper, no VAD
            x16 = condition48(quantize(background(FS * 5, cond, rng, k)))[8000:]  # skip the filter settling
            name = f"noise_{k}_{cond}"
            np.save(_mk(OUT / "clips") / f"{name}.npy", x16[: 16000 * 5])
            meta.append({"id": name, "ref": "", "cond": cond, "kind": "noise", "cut": True, "dur": 5.0})
        for k in EVENTS:
            for r in range(3):
                x16 = condition48(event(k, cond, rng))
                utt = cut(x16)
                name = f"event_{k}{r}_{cond}"
                np.save(_mk(OUT / "clips") / f"{name}.npy", utt if utt is not None else x16[8000:])
                meta.append({"id": name, "ref": "", "cond": cond, "kind": "event", "cut": utt is not None,
                             "dur": round((utt if utt is not None else x16[8000:]).size / 16000, 2)})
    (OUT / "clips.json").write_text(json.dumps(meta, indent=1))
    sp = [m for m in meta if m["kind"] == "speech"]
    print(f"{len(sp)} speech clips ({sum(not m['cut'] for m in sp)} not cut by the VAD), "
          f"{sum(m['kind'] == 'noise' for m in meta)} noise, "
          f"{sum(m['kind'] == 'event' for m in meta)} events ({sum(m['cut'] for m in meta if m['kind'] == 'event')} cut)")


def _mk(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


# --- running a model ----------------------------------------------------------------------------
def rss_mb() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / (1024 * 1024) if sys.platform == "darwin" else r / 1024


def seg_dict(s) -> dict:
    return {"text": s.text, "nsp": round(s.no_speech_prob, 3), "lp": round(s.avg_logprob, 3),
            "cr": round(s.compression_ratio, 2)}


def run(args) -> None:
    meta = json.loads((OUT / "clips.json").read_text())
    base = rss_mb()
    t0 = time.perf_counter()
    stt = voice.WhisperSTT(args.model, beam_size=args.beam, cpu_threads=args.threads)
    load_s = time.perf_counter() - t0
    loaded = rss_mb()
    configs = {
        "before": dict(prompt=OLD_PROMPT, vad=False, guard=False),
        "after": dict(prompt=whisper_hint(NAME, (), args.purpose)[0], vad=args.purpose == "conversation", guard=True),
    }
    if args.only:
        configs = {k: v for k, v in configs.items() if k in args.only.split(",")}
    clips = list(meta)
    if args.limit_voices:
        keep = set(VOICES[: args.limit_voices])
        clips = [m for m in clips if m["kind"] != "speech" or m["voice"] in keep]
    stt(np.zeros(16000, np.float32))  # warm up
    rows = []
    for cfg, c in configs.items():
        for m in clips:
            x = np.load(OUT / "clips" / f"{m['id']}.npy")
            t = time.perf_counter()
            segs, info = stt.segments(x, c["prompt"], vad=c["vad"])
            raw = " ".join(s.text.strip() for s in segs).strip()
            if c["guard"]:
                sp = float(info.duration_after_vad) if c["vad"] else None
                text, why = voice.guard_transcript(segs, c["prompt"], x, speech_s=sp)
            else:
                text, why = raw, []
            dt = time.perf_counter() - t
            rows.append({"cfg": cfg, "id": m["id"], "kind": m["kind"], "cond": m["cond"], "ref": m["ref"],
                         "i": m.get("i"), "voice": m.get("voice"), "dur": m["dur"], "raw": raw, "text": text,
                         "why": why, "segs": [seg_dict(s) for s in segs], "s": round(dt, 3)})
            if args.verbose:
                print(f"{cfg:6} {m['id']:28} {dt:5.2f}s  {raw!r} -> {text!r}", flush=True)
    res = {"model": args.model, "threads": args.threads, "beam": args.beam, "purpose": args.purpose,
           "load_s": round(load_s, 2), "rss_base_mb": round(base), "rss_loaded_mb": round(loaded),
           "rss_peak_mb": round(rss_mb()), "rows": rows}
    tag = args.tag or f"{args.model}_t{args.threads}_b{args.beam}_{args.purpose}"
    (OUT / f"result_{tag}.json").write_text(json.dumps(res, indent=1))
    summary(res)


def summary(res: dict, voices: int = 0) -> dict:
    """Per config: WER, name recall, false wakes, non-speech output, latency. `voices`: only the
    first N voices' speech (to compare a big model run with --limit-voices on the same clips)."""
    out = {}
    keep = set(VOICES[:voices]) if voices else set(VOICES)
    for cfg in sorted({r["cfg"] for r in res["rows"]}):
        rows = [r for r in res["rows"] if r["cfg"] == cfg and (r["kind"] != "speech" or r["voice"] in keep)]
        line = {}
        for cond in CONDITIONS:
            sp = [r for r in rows if r["kind"] == "speech" and r["cond"] == cond]
            e = n = 0
            for r in sp:
                a, b = wer_counts(r["ref"], r["text"])
                e, n = e + a, n + b
            line[f"wer_{cond}"] = e / max(n, 1)
        sp = [r for r in rows if r["kind"] == "speech"]
        named = [r for r in sp if r["i"] in NAMED]
        line["name_recall"] = sum(match_name(r["text"], NAME).matched for r in named) / max(len(named), 1)
        line["false_wake"] = sum(match_name(r["text"], NAME).matched for r in sp if r["i"] not in NAMED)
        line["dropped_speech"] = sum(bool(r["raw"]) and not r["text"] for r in sp)
        nz = [r for r in rows if r["kind"] in ("noise", "event")]
        line["nonspeech_out"] = sum(bool(r["text"]) for r in nz)
        line["nonspeech_n"] = len(nz)
        line["echo_out"] = sum(voice.prompt_echo(r["text"], OLD_PROMPT) for r in rows)
        lat = np.array([r["s"] for r in sp])
        line["lat_med"] = float(np.median(lat))
        line["lat_p90"] = float(np.percentile(lat, 90))
        line["rtf"] = float(np.sum(lat) / max(sum(r["dur"] for r in sp), 1e-9))
        out[cfg] = line
        print(f"{res['model']:16} t{res['threads']} {res['purpose'][:4]} {cfg:6} WER robot {line['wer_robot']:.1%} low {line['wer_low']:.1%} "
              f"| name {line['name_recall']:.0%} false-wake {line['false_wake']} | non-speech out "
              f"{line['nonspeech_out']}/{line['nonspeech_n']} echo {line['echo_out']} | dropped speech "
              f"{line['dropped_speech']} | latency med {line['lat_med']:.2f}s p90 {line['lat_p90']:.2f}s "
              f"RTF {line['rtf']:.2f} | RSS +{res['rss_loaded_mb'] - res['rss_base_mb']} MB "
              f"(peak {res['rss_peak_mb']} MB) load {res['load_s']}s")
    return out


def report(args) -> None:
    for p in sorted(OUT.glob("result_*.json")):
        summary(json.loads(p.read_text()), args.voices)


def prompts(args) -> None:
    """Prompt variants on one model: name recall, false wakes, echoes, WER (no guard, then guard)."""
    meta = json.loads((OUT / "clips.json").read_text())
    stt = voice.WhisperSTT(args.model, cpu_threads=args.threads)
    variants = {
        "old sentence": (OLD_PROMPT, None),
        "name only": (f"{NAME}.", None),
        "hey name": (f"Hey {NAME}!", None),
        "greetings": (f"Hey {NAME}! Hi {NAME}.", None),
        "new hint": (whisper_hint(NAME, (), args.purpose)[0], None),
        "hotwords": (" ", NAME),
        "hey+hotwords": (f"Hey {NAME}!", NAME),
        "none": (" ", None),
    }
    if args.only:
        variants = {k: v for k, v in variants.items() if k in args.only.split(",")}
    vad = args.purpose == "conversation"
    for label, (prompt, hot) in variants.items():
        for guard in (False, True):
            hits = fw = echo = out = e = n = 0
            named = 0
            for m in meta:
                x = np.load(OUT / "clips" / f"{m['id']}.npy")
                segs, info = stt.segments(x, prompt, hotwords=hot, vad=vad)
                text = " ".join(s.text.strip() for s in segs).strip()
                if guard:
                    text, _ = voice.guard_transcript(segs, prompt, x,
                                                     speech_s=float(info.duration_after_vad) if vad else None)
                if m["kind"] == "speech":
                    a, b = wer_counts(m["ref"], text)
                    e, n = e + a, n + b
                    if m["i"] in NAMED:
                        named += 1
                        hits += match_name(text, NAME).matched
                    else:
                        fw += match_name(text, NAME).matched
                else:
                    out += bool(text)
                    fw += match_name(text, NAME).matched
                if args.verbose and guard and text and (m["kind"] != "speech" or (m["i"] not in NAMED) ==
                                                        match_name(text, NAME).matched):
                    print(f"    {m['id']:24} {text!r}", flush=True)
                echo += voice.prompt_echo(text, OLD_PROMPT) or (bool(text) and voice.prompt_echo(text, prompt)
                                                                 and m["kind"] != "speech")
            print(f"{label:13} guard={'on ' if guard else 'off'} name {hits}/{named}  false-wake {fw}  "
                  f"non-speech out {out}  echoes {echo}  WER {e / max(n, 1):.1%}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("gen")
    for name in ("run", "prompts"):
        p = sub.add_parser(name)
        p.add_argument("--model", default="base.en")
        p.add_argument("--threads", type=int, default=4)
        p.add_argument("--beam", type=int, default=1)
        p.add_argument("--purpose", default="conversation", choices=voice.PURPOSES)
        p.add_argument("--only", default="")
        p.add_argument("--limit-voices", type=int, default=0)
        p.add_argument("--tag", default="")
        p.add_argument("-v", "--verbose", action="store_true")
    sub.add_parser("report").add_argument("--voices", type=int, default=0, help="only the first N voices")
    a = ap.parse_args()
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    {"gen": gen, "run": run, "prompts": prompts, "report": report}[a.cmd](a)


if __name__ == "__main__":
    main()
