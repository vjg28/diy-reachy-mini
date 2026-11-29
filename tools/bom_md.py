"""Write the tables in 1-parts/BOM.md from 1-parts/bom.csv (the CSV is the source of truth).

BOM.md and screws.md mark where each section's table goes:

    <!--bom:Electronics-->
    ...table written here...
    <!--/bom-->

`<!--bom:Hardware|OnlyScrews-->` keeps only that section's rows from that store.

Change bom.csv, then run `python3 tools/bom_md.py` and `python3 tools/sync_vars.py` (totals).
`--check` exits 1 if either file is out of date.
"""
import csv, html, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CSV = ROOT / "1-parts" / "bom.csv"
MDS = [ROOT / "1-parts" / "BOM.md", ROOT / "1-parts" / "screws.md"]
MARK = re.compile(r"(<!--bom:([^>]+)-->\n).*?(<!--/bom-->)", re.S)
MEDIA = "../media"


def money(v: str) -> str:
    n = float(v or 0)
    return f"{n:,.2f}" if n % 1 else f"{n:,.0f}"


def where(r: dict) -> str:
    out = []
    for store, link in ((r["store"], r["link"]), (r.get("store2", ""), r.get("link2", ""))):
        if store:
            out.append(f"[{store}]({link})" if link else store)
    return ", ".join(out)


def photo(r: dict) -> str:
    """The product photo (media/<photo>, taken from the shop page), linking to that page."""
    p = r.get("photo", "")
    if not p:
        return ""
    img = f'<img src="{MEDIA}/{p}" alt="{html.escape(r["item"])}" width="80">'
    return f'<a href="{r["link"]}">{img}</a>' if r["link"] else img


def table(rows: list) -> str:
    lines = ["| | Item | Qty | ₹ | Where | Notes |", "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        text = lambda s: s.replace("~", "\\~")  # GitHub reads text between two "~" as strikethrough
        cells = [photo(r), text(r["item"]), r["qty"], money(r["total_inr"]) + r.get("mark", ""), where(r), text(r["notes"])]
        lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    with CSV.open(newline="") as f:
        rows = list(csv.DictReader(f))

    def fill(m):
        section, _, store = m[2].partition("|")
        sec = [r for r in rows if r["section"] == section and (not store or r["store"] == store)]
        if not sec:
            raise SystemExit(f"bom.csv has no rows for {m[2]!r}")
        return m[1] + table(sec) + m[3]

    stale = 0
    for md in MDS:
        text = md.read_text()
        new = MARK.sub(fill, text)
        if new == text:
            continue
        name = md.relative_to(ROOT)
        if "--check" in sys.argv:
            print(f"stale: {name} (run python3 tools/bom_md.py)")
            stale = 1
        else:
            md.write_text(new)
            print(f"updated: {name}")
    return stale


if __name__ == "__main__":
    sys.exit(main())
