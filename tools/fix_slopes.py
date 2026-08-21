"""Flip the Y coordinate of every slope CollisionPolygon2D in level.tscn.

The Unity -> Godot conversion mirrored world positions (Y-up -> Y-down) but
not the slope polygon vertices, turning the walkable ramp diagonals into
ceiling faces. This negates each vertex Y so the ramps stand upright again.
"""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    text = f.read()

blocks = re.split(r"(?=\[node )", text)
fixed = 0
out = []
current_parent = ""
for block in blocks:
    m = re.match(r'\[node name="([^"]+)"[^\]]*parent="([^"]+)"[^\]]*\]', block)
    if m and m.group(1) != "CollisionPolygon2D":
        current_parent = m.group(2) + "/" + m.group(1)
    if (
        m
        and m.group(1) == "CollisionPolygon2D"
        and re.search(r"/Square(_\d+)?$", current_parent)
    ):
        def flip(match):
            global fixed
            nums = [float(v) for v in match.group(1).split(", ")]
            flipped = []
            for i in range(0, len(nums), 2):
                flipped.append(nums[i])
                flipped.append(-nums[i + 1])
            fixed += 1
            parts = []
            for v in flipped:
                s = f"{v:.6f}".rstrip("0").rstrip(".")
                parts.append(s if s not in ("", "-") else "0")
            return "polygon = PackedVector2Array(" + ", ".join(parts) + ")"

        block = re.sub(r"polygon = PackedVector2Array\(([-\d., ]+)\)", flip, block)
    out.append(block)

text = "".join(out)
with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)

print(f"flipped {fixed} slope polygons")
