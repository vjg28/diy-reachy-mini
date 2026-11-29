"""Write the values in project.json into every Markdown file that marks them.

Markdown can't read variables, so a value is written between two markers:

    about <!--var:cost_inr-->₹15,700<!--/var-->

Change project.json, then run `python3 tools/sync_vars.py` (no dependencies).
The website reads project.json itself (site/assets/site.js), so it needs nothing.

The cost is not typed anywhere: it is the sum of 1-parts/bom.csv (every row except the
"Optional" and "Tools (not counted)" sections). This script writes that sum into project.json
as `cost_inr`, plus one `cost_inr_<section>` per section, so the README, BOM and site all
show the same number. Change a price in bom.csv, run this script, done.
`--check` exits 1 if any file is out of date (for CI).
"""
import csv, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT = ROOT / "project.json"
BOM = ROOT / "1-parts" / "bom.csv"
NOT_COUNTED = {"Optional", "Tools (not counted)"}
VARS = json.loads(PROJECT.read_text())


def bom_costs() -> dict:
    """cost_inr and cost_inr_<section> from bom.csv, rounded to whole rupees."""
    sections: dict = {}
    with BOM.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["section"] in NOT_COUNTED:
                continue
            sections[row["section"]] = sections.get(row["section"], 0) + float(row["total_inr"] or 0)
    costs = {"cost_inr": round(sum(sections.values()))}
    for name, total in sections.items():
        costs["cost_inr_" + re.sub(r"\W+", "_", name.lower()).strip("_")] = round(total)
    return costs
MARK = re.compile(r"(<!--var:(\w+)-->)(.*?)(<!--/var-->)", re.S)
VARS.setdefault("cost_usd", None)  # derived from cost_inr and usd_inr in render()
SKIP = {".git", "node_modules", ".venv", "film", "tmp"}


def round_up(v: float, step: int) -> int:
    return int(-(-v // step) * step)


def render(key: str) -> str:
    # The robot's total is shown rounded up to the next ₹100 with a "~"; section subtotals stay exact.
    if key == "cost_inr":
        return f"~₹{round_up(VARS[key], 100):,}"
    if key == "cost_usd":
        return f"~${round_up(round_up(VARS['cost_inr'], 100) / VARS['usd_inr'], 1):,}"  # the shown ₹ total / usd_inr, whole dollars
    v = VARS[key]
    if key.startswith("cost_inr"):
        return f"₹{v:,}"
    return str(v)


def md_safe(value: str, m: re.Match) -> str:
    # GitHub turns text between two "~" into strikethrough, so escape it in Markdown text; raw HTML lines are left as is.
    line = m.string[m.string.rfind("\n", 0, m.start()) + 1:]
    return value if line.lstrip().startswith("<") else value.replace("~", "\\~")


def main() -> int:
    check, stale = "--check" in sys.argv, []
    costs = bom_costs()
    gone = [k for k in VARS if k.startswith("cost_inr_") and k not in costs]
    if gone or any(VARS.get(k) != v for k, v in costs.items()):
        for k in gone:
            del VARS[k]
        VARS.update(costs)
        stale.append(PROJECT.relative_to(ROOT))
        if not check:
            PROJECT.write_text(json.dumps(VARS, indent=2, ensure_ascii=False) + "\n")
    for md in ROOT.rglob("*.md"):
        if SKIP & set(md.relative_to(ROOT).parts):
            continue
        text = md.read_text()
        new = MARK.sub(lambda m: m[1] + md_safe(render(m[2]), m) + m[4], text)
        if new != text:
            stale.append(md.relative_to(ROOT))
            if not check:
                md.write_text(new)
    for p in stale:
        print(("stale: " if check else "updated: ") + str(p))
    return 1 if check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
