"""One-off patcher: brings level.tscn to 1:1 parity with the Unity TestScene.

- Reparents CameraDownTrigger under the Camera (it follows the viewport in
  Unity), resizes it to the original trigger box.
- Removes the inert moving/destroyable platform placeholders and their stray
  bar/marker visuals.
- Adds 13 destroyable platform instances, the moving platform instance, the
  "Fucktard" NPC dialogue trigger and the Hell Biome Theme music zone.
"""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    lines = f.read().splitlines()

# --- 1. Extra resources -----------------------------------------------------
header_idx = next(i for i, l in enumerate(lines) if l.startswith("[gd_scene"))
new_ext = [
    '[ext_resource type="PackedScene" path="res://scenes/level/destroyable_platform.tscn" id="5_destroyable"]',
    '[ext_resource type="PackedScene" path="res://scenes/level/moving_platform.tscn" id="6_moving"]',
    '[ext_resource type="Script" path="res://scripts/npc_text.gd" id="7_npcscript"]',
    '[ext_resource type="Script" path="res://scripts/theme_zone.gd" id="8_themescript"]',
]
# Insert after the last ext_resource line.
last_ext = max(i for i, l in enumerate(lines) if l.startswith("[ext_resource"))
for off, resource in enumerate(new_ext, start=1):
    lines.insert(last_ext + off, resource)

# --- 2. Resize the camera-down trigger shape --------------------------------
for i, l in enumerate(lines):
    if l.startswith('[sub_resource type="RectangleShape2D" id="RectangleShape2D_trigger"]'):
        assert lines[i + 1].startswith("size = "), lines[i + 1]
        lines[i + 1] = "size = Vector2(7.158933, 7.420389)"
        break

# --- 3. Drop node blocks ----------------------------------------------------
DROP_NAMES = {
    "Destroyable_Platform",
    "Moveing_Platform",
    "walls_102",
    "walls_103",
    "walls_104",
    "walls_105",
}


def is_block_start(line: str) -> bool:
    return line.startswith("[node ") or line.startswith("[connection")


out = []
skipping = False
for i, line in enumerate(lines):
    m = re.match(r'\[node name="([^"]+)"', line)
    if m and m.group(1) in DROP_NAMES:
        skipping = True
        continue
    if skipping and is_block_start(line):
        skipping = False
    if not skipping:
        out.append(line)
lines = out

# --- 4. Reparent CameraDownTrigger under the Camera --------------------------
for i, l in enumerate(lines):
    if l.startswith('[node name="CameraDownTrigger"'):
        lines[i] = '[node name="CameraDownTrigger" type="Area2D" parent="Camera"]'
        break
for i, l in enumerate(lines):
    if l.strip() == 'position = Vector2(0, -8)':
        lines[i] = "position = Vector2(0.0739, 9.7081)"
        break

# --- 5. New nodes -------------------------------------------------------------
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

# NPC area sits at the original trigger center; the label sits where the
# world-space TMP text was (converted from Unity's Y-up coordinates).
blocks.append('[node name="FucktardNPC" type="Area2D" parent="."]')
blocks.append("position = Vector2(0.00693, -0.18111)")
blocks.append("z_index = 10")
blocks.append("collision_layer = 0")
blocks.append("collision_mask = 1")
blocks.append('script = ExtResource("7_npcscript")')
blocks.append(f"lines = PackedStringArray({packed})")
blocks.append("")
blocks.append("[node name=\"CollisionShape2D\" type=\"CollisionShape2D\" parent=\"FucktardNPC\"]")
blocks.append("shape = SubResource(\"RectangleShape2D_trigger\")")
blocks.append("")
PX = 89.66
label_w = 4.8923 * PX
label_h = 1.9508 * PX
label_cx = (0.70457) * PX
label_cy = (3.25881) * PX
blocks.append("[node name=\"Label\" type=\"Label\" parent=\"FucktardNPC\"]")
blocks.append(f"offset_left = {label_cx - label_w / 2:.1f}")
blocks.append(f"offset_top = {label_cy - label_h / 2:.1f}")
blocks.append(f"offset_right = {label_cx + label_w / 2:.1f}")
blocks.append(f"offset_bottom = {label_cy + label_h / 2:.1f}")
blocks.append("theme_override_font_sizes/font_size = 24")
blocks.append("autowrap_mode = 2")
blocks.append("")

blocks.append('[node name="HellBiomeTheme" type="Area2D" parent="."]')
blocks.append("position = Vector2(-0.097403, -21.096758)")
blocks.append("collision_layer = 0")
blocks.append("collision_mask = 1")
blocks.append('script = ExtResource("8_themescript")')
blocks.append("")
blocks.append("[node name=\"CollisionShape2D\" type=\"CollisionShape2D\" parent=\"HellBiomeTheme\"]")

# The trigger shape is now used by both CameraDownTrigger and the NPC, so give
# the theme zone its own sub_resource.
extra_sub = [
    '[sub_resource type="RectangleShape2D" id="RectangleShape2D_theme"]',
    "size = Vector2(8.857143, 53.128574)",
    "",
]
first_sub = next(i for i, l in enumerate(lines) if l.startswith("[sub_resource"))
for off, l in enumerate(extra_sub):
    lines.insert(first_sub + off, l)
blocks[-1] = "shape = SubResource(\"RectangleShape2D_theme\")"

# Insert new node blocks before the UI instance node.
ui_idx = next(i for i, l in enumerate(lines) if l.startswith('[node name="UI"'))
lines = lines[:ui_idx] + blocks + [""] + lines[ui_idx:]

# --- 6. Fix load_steps --------------------------------------------------------
n_resources = sum(
    1 for l in lines if l.startswith("[ext_resource") or l.startswith("[sub_resource")
)
lines[header_idx] = f"[gd_scene load_steps={n_resources + 1} format=3]"

with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

print("patched OK:", len(lines), "lines")
