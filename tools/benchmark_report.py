"""Turns the raw timings from tools/benchmark.sh into a readable page."""
import datetime
import json
import pathlib
import platform
import subprocess
import sys

BUDGET = {"Bending shapes": 0.5, "Sun shadows": 0.8, "Depth and normals": 0.5, "Ambient occlusion": 0.5, "Main pass": 2.9,
          "Sunlit air": 0.4, "Bloom": 0.3, "Tone mapping": 0.4}
NAMES = {"greybox": "Greybox plaza", "budget": "As dense as final art"}

folder = pathlib.Path(sys.argv[1])
runs = [(json.loads((folder / f"{n}.json").read_text()), int((folder / f"{n}.busy").read_text())) for n in NAMES]
first = runs[0][0]
commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
quiet = all(busy < 12 for _, busy in runs)

lines = [f"# Frame times, {datetime.date.today():%d %B %Y}", "",
         f"{first['device']}, macOS {platform.mac_ver()[0]}, {first['width']} x {first['height']}, commit `{commit}`. "
         "All times are in milliseconds. A frame must take less than 8.3 ms for 120 frames per second.", ""]
if not quiet:
    lines += ["> **Not a clean run.** Other apps were already using the GPU, so these times are slower than the game "
              "alone would be. The last row of the table shows how busy it was.", ""]
lines += ["| | " + " | ".join(NAMES[r["load"]] for r, _ in runs) + " |", "| :--- | " + " | ".join("---:" for _ in runs) + " |"]
row = lambda name, get: lines.append(f"| {name} | " + " | ".join(get(r, b) for r, b in runs) + " |")
row("Time between frames, median", lambda r, b: f"**{r['frame_apart_ms']['median']:.2f}**")
row("Time between frames, slowest 1 in 100", lambda r, b: f"{r['frame_apart_ms']['p99']:.2f}")
row("Frames per second this allows, median", lambda r, b: f"{1000 / r['frame_apart_ms']['median']:.0f}")
row("GPU time for one frame alone, median", lambda r, b: f"{r['gpu_ms']['median']:.2f}")
row("CPU time to prepare a frame, median", lambda r, b: f"{r['cpu_ms']['median']:.2f}")
row("CPU time to animate, median", lambda r, b: f"{r['animation_ms']['median']:.2f}")
row("Most triangles in view", lambda r, b: f"{r['most_triangles']:,}")
row("Most triangles drawn for shadows", lambda r, b: f"{r['most_shadow_triangles']:,}")
row("Most draw calls", lambda r, b: f"{r['most_draws']:,}")
row("Lamps", lambda r, b: str(r["lamps"]))
row("GPU memory", lambda r, b: f"{r['gpu_memory_mb']:.0f} MB")
row("Working out bounced light at load", lambda r, b: f"{r['bake_seconds']:.2f} s")
row("GPU already in use before the run", lambda r, b: f"{b}%")
lines += ["", "## Each part of the frame, drawn one frame at a time", "",
          "| Part | Budget | " + " | ".join(NAMES[r["load"]] for r, _ in runs) + " |", "| :--- | ---: | " + " | ".join("---:" for _ in runs) + " |"]
for i, part in enumerate(first["passes"]):
    lines.append(f"| {part['name']} | {BUDGET[part['name']]:.1f} | " + " | ".join(f"{r['passes'][i]['ms']['median']:.2f}" for r, _ in runs) + " |")
lines += ["", "The GPU works on several parts at once, so the parts add up to more than the frame.", ""]
text = "\n".join(lines)
print(text)
if "--quick" not in sys.argv:
    path = pathlib.Path("docs/architecture/measurements") / f"{datetime.date.today():%Y-%m-%d}-m3-max.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    print(f"Saved to {path}")
