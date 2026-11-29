# Contributing

Thank you for wanting to help. I built this so more people could have a Reachy Mini of their own, and every build, photo, fix and idea makes it better for the next person.

## Ways to help

- **Build one and share it.** Photos, your colours, your rod length, what you changed and what you got it to do. Open an issue or a pull request and show it off.
- **Report a problem.** Open an issue and say what you saw, which step you were on (for example "4-assembly, step 3") and add a photo if you can. A part that didn't fit, a shop link that's dead, a step that didn't make sense: all of it helps.
- **Improve the docs.** If a step confused you, it will confuse the next person too. Fix the words, add a photo, or point out what's missing.
- **Improve the build.** Better CAD, easier print plates, cleaner firmware, new moves or apps in the software.

## How the repo is laid out

| Folder | What |
| --- | --- |
| [`1-parts/`](1-parts/) | the bill of materials and screws |
| [`2-print/`](2-print/) | the print plates, single parts, settings and colour |
| [`3-electronics/`](3-electronics/) | soldering and testing the electronics |
| [`4-assembly/`](4-assembly/) | putting it together, step by step |
| [`5-software/`](5-software/) | firmware, the `reachy` package and app, set up |
| [`cad/`](cad/) | the text-to-cad source of every new part |
| [`tools/`](tools/) | scripts that build the generated files |

Some files are made by scripts, so edit the source, not the output:

- `1-parts/bom.csv` is the source of truth for parts and prices. The tables in `1-parts/BOM.md` and `1-parts/screws.md` are written from it.
- Values like the total cost come from `project.json` and are filled in wherever they appear.
- The print plates in `2-print/plates/` come from `tools/print_art/make_plates.py`.

Before you send a change, run these from the repo root. All three should pass:

```
python3 tools/bom_md.py
python3 tools/sync_vars.py
python3 tools/unwrap_md.py --check
```

## Writing style

- Plain, simple words. Write it the way you'd explain it to a friend at the desk.
- First person is fine ("I printed it at 0.2 mm").
- Keep every Markdown paragraph on one line. `tools/unwrap_md.py` fixes it for you if you forget.
- Say "affordable", not "cheap".

## How to send a change

1. Fork the repo and make a branch for your change.
2. Keep it small and focused: one fix or one idea per pull request is much easier to review.
3. If it's physical (a part, a plate, a wiring change), add a photo or a render.
4. Open a pull request and say what you changed and why.

## Licence

The project is shared under these licences. The hardware (everything in `2-print/`, `cad/` and the 3D model) is [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/), because it derives from Pollen Robotics' Reachy Mini. The software in `5-software/` is Apache-2.0, the same as Pollen's SDK. The docs, photos and videos are CC BY-NC-SA 4.0. Non-commercial means you may build, share and modify this, but not sell it or kits made from it. The details are in [LICENSE.md](LICENSE.md).
