#!/usr/bin/env python3
"""Build media/gallery.json for site/story/gallery.html from media/CATALOG.md.

Standard library only. Run from anywhere:  python3 tools/build_gallery.py

Every photo and video listed in the catalog's tables becomes one item (type, src,
thumb or poster, caption, phase, and the pixel size of the thumbnail so the
page can reserve space). Hero shots, the demo GIFs and the CAD renders in
media/renders/ are added too. media/_review/ and media/film/ are never read;
the rendered films (video/film_*.mp4) are listed under "films" only, as links.
Paths in the JSON are relative to media/.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "media"
CATALOG = MEDIA / "CATALOG.md"
OUT = MEDIA / "gallery.json"

# The build told in order. Catalog folder -> (id, label, one-line story).
PHASES = [
    ("1-parts", "parts", "Parts", "What arrived: nine micro servos, a camera, a speaker, a hub and a bag of small boards."),
    ("2-printing", "printing", "Printing", "The shells and brackets come off an Ender in grey PLA+."),
    ("3-painting", "painting", "Painting", "Primer, black eye parts, and the colours tried together before assembly."),
    ("4-electronics", "electronics", "Electronics", "The header card, the RP2040 and the audio and USB wiring, soldered on the bench."),
    ("5-assembly-base", "base", "Base", "The foot: DC jack, the big bearing, and the yaw servo underneath."),
    ("6-assembly-drive", "drive", "Drive", "Six servos, six rods and the head plate: the Stewart platform, up to the first power-on."),
    ("7-assembly-head", "head", "Head", "Camera, eye servos and wiring go in, and the head closes."),
    ("8-software", "software", "Software", "The Reachy app on the laptop picks the moves."),
    ("9-finished", "finished", "Finished", "V1 with its antennas: idling, dancing and running emotions."),
    ("fixes", "fixes", "Fixes", "What went wrong and how it was checked."),
]
SECTION_RE = re.compile(r"^##\s+.*\(`([^`]+)`\)\s*$")
ROW_RE = re.compile(r"^\|\s*`([^`]+)`")


def jpeg_size(path: Path) -> tuple[int, int] | None:
    """Width and height from a JPEG's SOF marker (no imaging library needed)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        (length,) = struct.unpack(">H", data[i + 2 : i + 4])
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", data[i + 5 : i + 9])
            return w, h
        i += 2 + length
    return None


def gif_size(path: Path) -> tuple[int, int] | None:
    head = path.read_bytes()[:10]
    if head[:3] != b"GIF":
        return None
    return struct.unpack("<HH", head[6:10])


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def clean_caption(text: str) -> str:
    return text.replace("`", "").strip()


def strip_clip_notes(caption: str) -> str:
    """Drop the catalog's file notes, e.g. "(41 s, audio kept)"; the page shows the duration itself."""
    return re.sub(r"\s*\(\d+\s*s\b[^)]*\)", "", caption).strip()


def date_of(text: str) -> str:
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:\s+(\d{2}:\d{2}))?", text)
    if not m:
        return ""
    return m.group(1) + (" " + m.group(2) if m.group(2) else "")


def duration_of(caption: str) -> str:
    m = re.search(r"\((\d+)\s*s\b", caption)
    return f"{m.group(1)} s" if m else ""


def with_size(item: dict, rel: str) -> dict:
    p = MEDIA / rel
    size = gif_size(p) if p.suffix == ".gif" else jpeg_size(p)
    if size:
        item["w"], item["h"] = size
    return item


def parse_catalog() -> tuple[list[dict], list[dict], list[dict]]:
    folder_to_phase = {f: pid for f, pid, *_ in PHASES}
    items: list[dict] = []
    hero: list[dict] = []
    gifs: list[dict] = []
    section = None  # a phase id, "hero", "gif" or None
    for line in CATALOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            m = SECTION_RE.match(line)
            if m:
                section = folder_to_phase.get(m.group(1))
            elif line.strip() == "## Hero":
                section = "hero"
            elif line.strip().startswith("## Demo GIFs"):
                section = "gif"
            else:
                section = None
            continue
        if section is None:
            continue
        m = ROW_RE.match(line)
        if not m:
            continue
        row = cells(line)
        src = m.group(1)
        if src.startswith(("_review/", "film/")) or "/film_" in src:
            continue
        caption = clean_caption(row[3]) if len(row) > 3 else ""
        date = date_of(row[2]) if len(row) > 2 else ""
        if section == "hero":
            hero.append(with_size({"type": "photo", "src": src, "thumb": src, "caption": caption, "date": date}, src))
            continue
        if section == "gif":
            gifs.append(with_size({"type": "gif", "src": src, "thumb": src, "caption": caption, "date": date}, src))
            continue
        if src.startswith("video/"):
            poster = f"video/posters/{Path(src).stem}.jpg"
            item = {"type": "video", "src": src, "poster": poster, "thumb": poster,
                    "caption": strip_clip_notes(caption), "phase": section, "date": date, "duration": duration_of(caption),
                    "audio": "audio kept" in caption}
            items.append(with_size(item, poster))
        else:
            p = Path(src)
            thumb = str(p.parent / "thumbs" / p.name)
            item = {"type": "photo", "src": src, "thumb": thumb, "caption": caption,
                    "phase": section, "date": date}
            items.append(with_size(item, thumb))
    return items, hero, gifs


def renders() -> list[dict]:
    out = []
    for i, p in enumerate(sorted((MEDIA / "renders").glob("*.jpg")), 1):
        rel = f"renders/{p.name}"
        out.append(with_size({"type": "photo", "src": rel, "thumb": rel,
                              "caption": f"A CAD render of the robot from the design film (still {i}).",
                              "phase": "design", "date": ""}, rel))
    return out


def films() -> list[dict]:
    names = {
        "film_how_it_was_designed": "How it was designed",
        "film_designed_in_code": "Designed in code",
        "film_timeline": "The timeline",
    }
    out = []
    for p in sorted((MEDIA / "video").glob("film_*.mp4")):
        out.append({"type": "video", "src": f"video/{p.name}",
                    "poster": f"video/posters/{p.stem}.jpg",
                    "title": names.get(p.stem, p.stem.replace("film_", "").replace("_", " ").capitalize())})
    return out


def main() -> int:
    items, hero, gifs = parse_catalog()
    phase_ids = [pid for _, pid, *_ in PHASES]
    # Story order: phase, then photos before videos as the catalog lists them, then by date.
    items.sort(key=lambda it: (phase_ids.index(it["phase"]), it["date"] or "9999", it["src"]))
    items += renders()
    for it in items + hero + gifs:  # dates only set the order; they are not published
        it.pop("date", None)

    missing = []
    for it in items + hero + gifs:
        for key in ("src", "thumb", "poster"):
            if key in it and not (MEDIA / it[key]).is_file():
                missing.append(it[key])
    first_words = next((it for it in items if it["src"].endswith("just-born-first-words.mp4")), None)

    data = {
        "about": "Generated by tools/build_gallery.py from media/CATALOG.md. Paths are relative to media/.",
        "phases": [{"id": pid, "folder": f, "label": label, "story": story} for f, pid, label, story in PHASES]
                  + [{"id": "design", "folder": "renders", "label": "CAD renders",
                      "story": "Before any of it was printed: the robot as it was designed in code."}],
        "hero": {"photos": hero, "video": first_words},
        "gifs": gifs,
        "films": films(),
        "items": items,
    }
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    counts: dict[str, int] = {}
    for it in items:
        counts[it["type"]] = counts.get(it["type"], 0) + 1
    print(f"wrote {OUT.relative_to(ROOT)}: {len(items)} items {counts}, "
          f"{len(hero)} hero, {len(gifs)} gifs, {len(data['films'])} films")
    if missing:
        print("MISSING files:", *missing, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
