"""Put every Markdown paragraph, list item and quote line on one line.

Hard-wrapped Markdown renders fine on GitHub, but some viewers show the wraps as line breaks,
and a wrapped line that starts with `<!--var:...-->` (tools/sync_vars.py) or another HTML tag
ends the paragraph there. One line per paragraph avoids both.

    python3 tools/unwrap_md.py            # rewrite every tracked .md file
    python3 tools/unwrap_md.py --check    # exit 1 if any file still has wrapped lines

Code blocks, tables, HTML blocks, headings and front matter are left alone.
"""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FENCE = re.compile(r"^\s*(```|~~~)")
LIST = re.compile(r"^\s*([-*+]|\d+[.)])\s+")
BLOCK_START = re.compile(
    r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||(```|~~~)|(-{3,}|\*{3,}|_{3,})\s*$|\[[^\]]+\]:\s|\[!)"
)


def is_html(line: str) -> bool:
    s = line.lstrip()
    return s.startswith("<") and not s.startswith("<!--var:")


def unwrap(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    in_fence = in_html = False
    i = 0
    if lines and lines[0].strip() == "---":  # front matter
        j = next((k for k in range(1, len(lines)) if lines[k].strip() == "---"), None)
        if j:
            out, i = lines[: j + 1], j + 1
    prev_joinable = False  # previous output line is paragraph / list-item / quote text
    for line in lines[i:]:
        if FENCE.match(line):
            in_fence = not in_fence
            out.append(line); prev_joinable = False; continue
        if in_fence:
            out.append(line); continue
        if not line.strip():
            in_html = False
            out.append(line); prev_joinable = False; continue
        if in_html:
            out.append(line); continue
        if is_html(line) and not prev_joinable:
            in_html = True
            out.append(line); continue
        prev = out[-1] if out else ""
        hard_break = prev.endswith("  ") or prev.endswith("\\")
        quote = line.lstrip().startswith(">")
        if prev_joinable and not hard_break:
            if quote and prev.lstrip().startswith(">"):
                body = line.lstrip()[1:].strip()
                if body and not BLOCK_START.match(body) and not is_html(body):
                    out[-1] = prev.rstrip() + " " + body
                    continue
            elif not quote and not prev.lstrip().startswith(">") and not BLOCK_START.match(line):
                # an indented line under a list item, or a plain wrapped paragraph line
                if not (line.startswith("    ") and not LIST.match(prev) and not prev.startswith(" ")
                        and not _in_list(out)):
                    out[-1] = prev.rstrip() + " " + line.strip()
                    continue
        out.append(line)
        s = line.lstrip()
        body = s[1:].strip() if quote else s
        prev_joinable = bool(body) and not re.match(r"^(#{1,6}\s|\||(-{3,}|\*{3,}|_{3,})\s*$|\[!\w+\]\s*$|\[[^\]]+\]:\s)", body) \
            and not (is_html(body) and not quote)
    return "\n".join(out)


def _in_list(out: list[str]) -> bool:
    for l in reversed(out):
        if not l.strip():
            return False
        if LIST.match(l):
            return True
    return False


def main() -> int:
    check = "--check" in sys.argv
    files = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    changed = []
    for f in files:
        p = ROOT / f
        text = p.read_text()
        new = unwrap(text)
        if new != text:
            changed.append(f)
            if not check:
                p.write_text(new)
    for f in changed:
        print(("wrapped: " if check else "unwrapped: ") + f)
    return 1 if check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
