"""Follow-up cleanup for level.tscn: remove orphaned child blocks of dropped
nodes and give the NPC trigger its own collision shape."""

import re

TSCN = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot\scenes\level\level.tscn"

with open(TSCN, encoding="utf-8") as f:
    lines = f.read().splitlines()

DROP_PARENTS = {
    "Map/Destroyable_Platform",
    "Map/Moveing_Platform",
    "Map/walls_102",
    "Map/walls_103",
    "Map/walls_104",
    "Map/walls_105",
}


def is_block_start(line: str) -> bool:
    return line.startswith("[node ") or line.startswith("[connection")


out = []
skipping = False
for line in lines:
    m = re.match(r'\[node name="[^"]+"[^\]]*parent="([^"]+)"', line)
    if m and m.group(1) in DROP_PARENTS:
        skipping = True
        continue
    if skipping and is_block_start(line):
        skipping = False
    if not skipping:
        out.append(line)
lines = out

# Give the NPC its own shape instead of reusing the camera trigger shape.
npc_shape_id = "RectangleShape2D_npc"
first_sub = next(i for i, l in enumerate(lines) if l.startswith("[sub_resource"))
lines.insert(first_sub, "")
lines.insert(first_sub + 1, f'[sub_resource type="RectangleShape2D" id="{npc_shape_id}"]')
lines.insert(first_sub + 2, "size = Vector2(8.522386, 12.587791)")
for i, l in enumerate(lines):
    if l.strip() == 'shape = SubResource("RectangleShape2D_trigger")' and i > first_sub + 3:
        # only the NPC usage comes after the theme/camera blocks; find by context
        pass

# Replace specifically within the FucktardNPC block.
in_npc = False
for i, l in enumerate(lines):
    if l.startswith('[node name="FucktardNPC"'):
        in_npc = True
    elif l.startswith("[node ") or l.startswith("[connection"):
        in_npc = False
    if in_npc and l.strip() == 'shape = SubResource("RectangleShape2D_trigger")':
        lines[i] = f'shape = SubResource("{npc_shape_id}")'

n_resources = sum(
    1 for l in lines if l.startswith("[ext_resource") or l.startswith("[sub_resource")
)
for i, l in enumerate(lines):
    if l.startswith("[gd_scene"):
        lines[i] = f"[gd_scene load_steps={n_resources + 1} format=3]"
        break

with open(TSCN, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines) + "\n")

print("cleanup OK:", len(lines), "lines")
