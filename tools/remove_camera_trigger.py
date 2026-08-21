"""Remove the now-unused CameraDownTrigger (level.gd chases continuously)."""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    lines = f.read().splitlines()

out = []
skip_block = False
for line in lines:
    m = re.match(r'\[node name="([^"]+)"[^\]]*\]', line)
    if m:
        name = m.group(1)
        pm = re.search(r'parent="([^"]+)"', line)
        parent = pm.group(1) if pm else ""
        skip_block = name == "CameraDownTrigger" or "CameraDownTrigger" in parent
    if skip_block:
        continue
    if "[connection" in line and "CameraDownTrigger" in line:
        continue
    if line.startswith('[sub_resource type="RectangleShape2D" id="RectangleShape2D_trigger"]'):
        # skip header + following size line
        out.append(("SKIP_NEXT", line))
        continue
    if (
        out
        and isinstance(out[-1], tuple)
        and out[-1][0] == "SKIP_NEXT"
        and line.startswith("size = ")
    ):
        out.pop()
        continue
    out.append(line)

lines = [l for l in out]

n_res = sum(1 for l in lines if l.startswith("[ext_resource") or l.startswith("[sub_resource"))
for i, l in enumerate(lines):
    if l.startswith("[gd_scene"):
        lines[i] = f"[gd_scene load_steps={n_res + 1} format=3]"
        break

with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

print(f"OK: {len(lines)} lines")
