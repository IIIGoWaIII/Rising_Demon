"""Bake the scaled camera-edge wall colliders into a dedicated shape resource
(scaling StaticBody2D shapes is unreliable in Godot) and drop their debug
polygon visuals."""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    lines = f.read().splitlines()

last_sub = max(i for i, l in enumerate(lines) if l.startswith("[sub_resource"))
lines[last_sub + 1:last_sub + 1] = [
    '[sub_resource type="RectangleShape2D" id="RectangleShape2D_screen_wall"]',
    "size = Vector2(21.032047, 1)",
    "",
]

out = []
skip_block = False
pending_shape = False
for line in lines:
    m = re.match(r'\[node name="([^"]+)"[^\]]*parent="([^"]+)"[^\]]*\]', line)
    if m:
        name, parent = m.group(1), m.group(2)
        in_wall = parent.startswith("Camera/Wall_")
        if in_wall and name == "Polygon2D":
            skip_block = True
            continue
        skip_block = False
        pending_shape = in_wall and name == "CollisionShape2D"
        out.append(line)
        continue
    if skip_block:
        continue
    if pending_shape and line.strip() == 'shape = SubResource("RectangleShape2D_3")':
        out.append('shape = SubResource("RectangleShape2D_screen_wall")')
        pending_shape = False
        continue
    # Remove leftover scale on the wall bodies.
    if re.match(r"scale = Vector2\(21\.032047, 1\)$", line.strip()) and out and "Wall_" in "\n".join(out[-6:]):
        continue
    out.append(line)

# Strip the scale lines from the two wall bodies.
lines = []
for i, l in enumerate(out):
    if l.strip() == "scale = Vector2(21.032047, 1)":
        context = "\n".join(out[max(0, i - 5):i])
        if 'name="Wall_Left"' in context or 'name="Wall_Right"' in context:
            continue
    lines.append(l)

out = lines

n_res = sum(1 for l in out if l.startswith("[ext_resource") or l.startswith("[sub_resource"))
for i, l in enumerate(out):
    if l.startswith("[gd_scene"):
        out[i] = f"[gd_scene load_steps={n_res + 1} format=3]"
        break

with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(out) + "\n")

print(f"OK: {len(out)} lines")
