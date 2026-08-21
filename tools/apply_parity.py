"""Rebuild level.tscn parity changes on top of the pristine converter output.

Applies, in order:
1. New resources (platform scenes, NPC/theme scripts, extra shapes)
2. CameraDownTrigger reparented under Camera + original trigger box
3. Remove inert moving/destroyable placeholders and stray marker/bar nodes
4. 13 destroyable platform instances at Unity positions
5. Moving platform instance
6. "Fucktard" NPC dialogue area + world-space label
7. Hell Biome Theme music zone
8. Slope collider polygon Y-flip (converter mirrored positions but not vertices)
9. Slope Triangle.png sprites flipped vertically (same reason)
10. Fixed camera-down signal connection path
"""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    lines = f.read().splitlines()


def block_iter(lines):
    """Yield (start, end) index ranges for each [node]/[connection] block."""
    starts = [i for i, l in enumerate(lines) if l.startswith("[node ") or l.startswith("[connection")]
    for n, s in enumerate(starts):
        e = starts[n + 1] if n + 1 < len(starts) else len(lines)
        yield s, e


# --- 1a. Ext resources -------------------------------------------------------
new_ext = [
    '[ext_resource type="PackedScene" path="res://scenes/level/destroyable_platform.tscn" id="5_destroyable"]',
    '[ext_resource type="PackedScene" path="res://scenes/level/moving_platform.tscn" id="6_moving"]',
    '[ext_resource type="Script" path="res://scripts/npc_text.gd" id="7_npcscript"]',
    '[ext_resource type="Script" path="res://scripts/theme_zone.gd" id="8_themescript"]',
]
last_ext = max(i for i, l in enumerate(lines) if l.startswith("[ext_resource"))
for off, res in enumerate(new_ext, start=1):
    lines.insert(last_ext + off, res)

# --- 1b. Sub resources -------------------------------------------------------
new_subs = [
    ("RectangleShape2D_trigger", "Vector2(7.158933, 7.420389)"),   # resize existing
    ("RectangleShape2D_npc", "Vector2(8.522386, 12.587791)"),
    ("RectangleShape2D_theme", "Vector2(8.857143, 53.128574)"),
]
first_sub = next(i for i, l in enumerate(lines) if l.startswith("[sub_resource"))
insert_at = first_sub
for sid, size in new_subs[1:]:
    lines[insert_at:insert_at] = ["", f'[sub_resource type="RectangleShape2D" id="{sid}"]', f"size = {size}"]
    insert_at += 3
for i, l in enumerate(lines):
    if l.startswith('[sub_resource type="RectangleShape2D" id="RectangleShape2D_trigger"]'):
        assert lines[i + 1].startswith("size = ")
        lines[i + 1] = "size = Vector2(7.158933, 7.420389)"
        break

# --- 2 & 3 & 8: node-level surgery -------------------------------------------
DROP_ROOTS = {"Destroyable_Platform", "Moveing_Platform", "walls_102", "walls_103", "walls_104", "walls_105"}
out = []
current_path = ""
pending_slope_poly = False


def fmt(v):
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-") else "0"


for i, line in enumerate(lines):
    # 8b. Flip the polygon data belonging to a slope CollisionPolygon2D.
    if pending_slope_poly:
        pending_slope_poly = False
        pm2 = re.match(r"polygon = PackedVector2Array\(([-\d., ]+)\)", line)
        if pm2:
            nums = [float(v) for v in pm2.group(1).split(", ")]
            flipped = []
            for k in range(0, len(nums), 2):
                flipped += [fmt(nums[k]), fmt(-nums[k + 1])]
            out.append("polygon = PackedVector2Array(" + ", ".join(flipped) + ")")
            continue

    m = re.match(r'\[node name="([^"]+)"([^\]]*)\]', line)
    m = re.match(r'\[node name="([^"]+)"([^\]]*)\]', line)
    if m:
        name, attrs = m.group(1), m.group(2)
        pm = re.search(r'parent="([^"]+)"', attrs)
        parent = pm.group(1) if pm else ""
        current_path = (parent + "/" + name).strip("/")

        # 2. Reparent camera trigger under the camera node.
        if name == "CameraDownTrigger":
            line = '[node name="CameraDownTrigger" type="Area2D" parent="Camera"]'
        elif parent == "CameraDownTrigger":
            line = line.replace('parent="CameraDownTrigger"', 'parent="Camera/CameraDownTrigger"')

        # 3. Drop placeholders and their children.
        if name in DROP_ROOTS or any(current_path.startswith("Map/" + d + "/") for d in DROP_ROOTS):
            continue

        # 8. Flag the slope collider polygon for flipping (next line).
        if name == "CollisionPolygon2D" and re.search(r"/Square(_\d+)?(_\d+)?$", parent):
            pending_slope_poly = True

        # 9. Flip slope marker sprites vertically.
        if name == "Sprite2D" and re.search(r"/Square(_\d+)?(_\d+)?$", parent):
            out.append(line)
            out.append("flip_v = true")
            continue

    elif line.strip() == 'position = Vector2(0, -8)' :
        line = "position = Vector2(0.0739, 9.7081)"

    out.append(line)
lines = out

# --- 10. Fix connection path ---------------------------------------------------
for i, l in enumerate(lines):
    if l.startswith("[connection") and 'from="CameraDownTrigger"' in l:
        lines[i] = l.replace('from="CameraDownTrigger"', 'from="Camera/CameraDownTrigger"')

# --- 4/5/6/7: new nodes ---------------------------------------------------------
DESTROYABLES = [
    ("Destroyable_1_1", 0.112440, -72.575867),
    ("Destroyable_0_4", 1.76, -92.52),
    ("Destroyable_3", -1.818583, -69.413467),
    ("Destroyable_2_1", 4.086428, -72.603851),
    ("Destroyable_0_5", -1.92, -96.49),
    ("Destroyable_2", 2.899773, -64.166054),
    ("Destroyable_0_1", 0.69, -83.45),
    ("Destroyable_0_2", 0.63, -88.52),
    ("Destroyable_0_3", -1.89, -92.43),
    ("Destroyable_1", -0.83, -55.42),
    ("Destroyable_4_1", 5.059672, -59.522274),
    ("Destroyable_4", -4.794864, -59.495274),
    ("Destroyable_0", -0.583251, -82.466575),
]
blocks = []
for name, x, y in DESTROYABLES:
    blocks.append(f'[node name="{name}" parent="Map" instance=ExtResource("5_destroyable")]')
    blocks.append(f"position = Vector2({x}, {y})")
    blocks.append("")
blocks.append('[node name="Moveing_Platform" parent="Map" instance=ExtResource("6_moving")]')
blocks.append("position = Vector2(-0.261786, -135.61908)")
blocks.append("")

npc_lines = [
    "",
    "Ohh, so you are going for that artifact... don't get your hopes up.",
    "You're already back?",
    "Ha ha ha hahaha ha haha...",
    "Don't even try anymore.",
    "You're not gonna make it anyway.",
    "Just sit with me here.",
    "",
]
packed = ", ".join('"' + s.replace('"', '\\"') + '"' for s in npc_lines)
PX = 89.66
label_w, label_h = 4.8923 * PX, 1.9508 * PX
label_cx, label_cy = 0.70457 * PX, 3.25881 * PX

blocks += [
    '[node name="FucktardNPC" type="Area2D" parent="."]',
    "position = Vector2(0.00693, -0.18111)",
    "z_index = 10",
    "collision_layer = 0",
    "collision_mask = 1",
    'script = ExtResource("7_npcscript")',
    f"lines = PackedStringArray({packed})",
    '',
    '[node name="CollisionShape2D" type="CollisionShape2D" parent="FucktardNPC"]',
    'shape = SubResource("RectangleShape2D_npc")',
    '',
    '[node name="Label" type="Label" parent="FucktardNPC"]',
    f"offset_left = {label_cx - label_w / 2:.1f}",
    f"offset_top = {label_cy - label_h / 2:.1f}",
    f"offset_right = {label_cx + label_w / 2:.1f}",
    f"offset_bottom = {label_cy + label_h / 2:.1f}",
    "theme_override_font_sizes/font_size = 24",
    "autowrap_mode = 2",
    "",
    '[node name="HellBiomeTheme" type="Area2D" parent="."]',
    "position = Vector2(-0.097403, -21.096758)",
    "collision_layer = 0",
    "collision_mask = 1",
    'script = ExtResource("8_themescript")',
    "",
    '[node name="CollisionShape2D" type="CollisionShape2D" parent="HellBiomeTheme"]',
    'shape = SubResource("RectangleShape2D_theme")',
    "",
]

ui_idx = next(i for i, l in enumerate(lines) if l.startswith('[node name="UI"'))
lines = lines[:ui_idx] + blocks + lines[ui_idx:]

# --- load_steps ------------------------------------------------------------------
n_res = sum(1 for l in lines if l.startswith("[ext_resource") or l.startswith("[sub_resource"))
for i, l in enumerate(lines):
    if l.startswith("[gd_scene"):
        lines[i] = f"[gd_scene load_steps={n_res + 1} format=3]"
        break

with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

print(f"OK: {len(lines)} lines")
