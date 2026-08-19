#!/usr/bin/env python3
"""
Convert the Unity TestScene.unity level layout into the Godot level.tscn.

Pure stdlib Python. Parses Unity YAML by line scanning (no PyYAML), resolves
sprite metadata from Assets/Sprites/**/*.meta, resolves world positions through
the parent chain, and regenerates scenes/level/level.tscn so the Godot level
matches the Unity level's static geometry 1:1.

Usage:
    python tools/convert_level.py
"""

import os
import re
import struct
import sys

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
UNITY_PROJECT = r"D:\Unity Projekty\rd_rewrite\Rising_Demon"
GODOT_PROJECT = r"D:\Unity Projekty\rd_rewrite\Rising_demon_godot"

SCENE_PATH = os.path.join(UNITY_PROJECT, "Assets", "Scenes", "TestScene.unity")
SPRITES_DIR = os.path.join(UNITY_PROJECT, "Assets", "Sprites")
PREFABS_DIR = os.path.join(UNITY_PROJECT, "Assets", "Prefabs")
GODOT_SPRITES = os.path.join(GODOT_PROJECT, "assets", "sprites")
OUT_SCENE = os.path.join(GODOT_PROJECT, "scenes", "level", "level.tscn")

# Built-in Unity white square sprite (not in the project).
BUILTIN_SQUARE_GUID = "311925a002f4447b3a28927169b83ea6"
BUILTIN_SQUARE_FILEID = "7482667652216324306"

# Triangle.png (real texture) used by slopes.
TRIANGLE_GUID = "cbcac8143d24ae747be41c3b58f0326c"

# Main Camera transform fileID in TestScene.unity. Objects under it are
# camera-attached (follow the player vertically in Unity) and must be emitted
# as children of the Godot Camera2D node, not fixed world positions.
CAMERA_TRANSFORM = 519420032


def is_camera_child(tid, trans_father):
    """True if transform tid's ancestor chain includes the Main Camera."""
    cur = tid
    seen = set()
    while cur != 0:
        if cur == CAMERA_TRANSFORM:
            return True
        if cur in seen:
            return False
        seen.add(cur)
        cur = trans_father.get(cur, 0)
    return False

# Objects to exclude by name.
EXCLUDED_NAMES = {
    "Main Camera", "GameManager", "Player", "Jump King map reference",
    "Theme Changer", "EventSystem", "Camera Down Trigger",
    "Fucktard Text", "Fucktard Text Exit Check", "Hell Biome Theme",
    "hell_platforms",  # dev placeholder (uses character_sprite.png)
}

# ---------------------------------------------------------------------------
# Unity YAML parsing
# ---------------------------------------------------------------------------
def parse_docs(path):
    """Parse a Unity YAML file into a list of {tag, id, lines} dicts."""
    docs = []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    cur = None
    for line in lines:
        m = re.match(r'^--- !u!(\d+) &(\d+)\s*$', line.strip())
        if m:
            cur = {"tag": int(m.group(1)), "id": int(m.group(2)), "lines": []}
            docs.append(cur)
        elif cur is not None:
            cur["lines"].append(line.rstrip("\n"))
    return docs


def get_val(text, field):
    m = re.search(rf'^\s*{field}:\s*(.*)$', text, re.M)
    return m.group(1).strip() if m else None


def get_go_field(doc, field):
    return get_val("\n".join(doc["lines"]), field)


def parse_vec3(text, field):
    """Parse '{x: a, y: b[, z: c]}' for a field into (x, y, z) floats.

    Unity 2D fields like spritePivot only serialize x and y, so z is optional.
    """
    v = get_val(text, field)
    if not v:
        return (0.0, 0.0, 0.0)
    m = re.match(r'\{x:\s*([-\d.eE]+),\s*y:\s*([-\d.eE]+)(?:,\s*z:\s*([-\d.eE]+))?\}', v)
    if not m:
        return (0.0, 0.0, 0.0)
    return (
        float(m.group(1)),
        float(m.group(2)),
        float(m.group(3)) if m.group(3) is not None else 0.0,
    )


def parse_color(text, field):
    v = get_val(text, field)
    if not v:
        return (1.0, 1.0, 1.0, 1.0)
    m = re.match(r'\{r:\s*([-\d.eE]+),\s*g:\s*([-\d.eE]+),\s*b:\s*([-\d.eE]+),\s*a:\s*([-\d.eE]+)\}', v)
    if not m:
        return (1.0, 1.0, 1.0, 1.0)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)))


def godot_path_to_abs(res_path):
    """Convert a res:// asset path to an absolute path in the Godot project."""
    rel = res_path[len("res://"):]
    return os.path.join(GODOT_PROJECT, rel.replace("/", os.sep))


def parse_components(doc):
    """Return list of component fileIDs for a GameObject doc."""
    out = []
    for line in doc["lines"]:
        m = re.match(r'^\s*-\s*component:\s*\{fileID:\s*(-?\d+)\}', line)
        if m:
            out.append(int(m.group(1)))
    return out


# ---------------------------------------------------------------------------
# Sprite metadata (.meta) parsing
# ---------------------------------------------------------------------------
def parse_png_size(path):
    """Return (width, height) of a PNG by reading its IHDR header."""
    with open(path, "rb") as f:
        data = f.read(26)
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return (0, 0)
    w, h = struct.unpack(">II", data[16:24])
    return (w, h)


def parse_meta(path):
    """Parse a .meta file -> dict with guid, ppu, pivot, sprites.

    sprites: {internalID(int): (name, rect(x,y,w,h), pivot(x,y))}
    single: True if single-sprite mode (whole texture).
    """
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    text = "".join(lines)

    guid = get_val(text, "guid")
    mode = get_val(text, "spriteMode")
    ppu = float(get_val(text, "spritePixelsToUnits") or "25")
    pivot = parse_vec3(text, "spritePivot")[:2]
    alignment = int(get_val(text, "alignment") or 0)

    sprites = {}
    single = True
    if mode == "2":
        single = False
        # Parse each sprite block under spriteSheet -> sprites.
        # Each block starts with '    - serializedVersion: 2' and contains
        # name, rect (x,y,width,height), pivot, alignment, internalID.
        sprite_blocks = re.split(r'^\s{4}-\s*serializedVersion:\s*2\s*$', text, flags=re.M)
        for block in sprite_blocks[1:]:
            name = get_val(block, "name")
            rx = get_val(block, "x")
            ry = get_val(block, "y")
            rw = get_val(block, "width")
            rh = get_val(block, "height")
            pv = parse_vec3(block, "pivot")[:2]
            al = int(get_val(block, "alignment") or 0)
            iid = get_val(block, "internalID")
            if name and iid is not None:
                try:
                    rect = (float(rx), float(ry), float(rw), float(rh))
                except (TypeError, ValueError):
                    rect = (0.0, 0.0, 0.0, 0.0)
                sprites[int(iid)] = (name, rect, pv, al)

    return {
        "guid": guid,
        "ppu": ppu,
        "pivot": pivot,
        "alignment": alignment,
        "sprites": sprites,
        "single": single,
    }


ALIGNMENT_PIVOTS = {
    0: (0.5, 0.5),  # Center
    1: (0.0, 1.0),  # Top Left
    2: (0.5, 1.0),  # Top Center
    3: (1.0, 1.0),  # Top Right
    4: (0.0, 0.5),  # Left Center
    5: (1.0, 0.5),  # Right Center
    6: (0.0, 0.0),  # Bottom Left
    7: (0.5, 0.0),  # Bottom Center
    8: (1.0, 0.0),  # Bottom Right
}


def effective_pivot(stored_pivot, alignment):
    """Return the sprite pivot Unity actually uses.

    Unity's SpriteAlignment enum drives the pivot; the stored pivot value is
    only honored when alignment is Custom (9). For any preset alignment the
    enum's fixed pivot wins.
    """
    if alignment == 9:
        return stored_pivot
    return ALIGNMENT_PIVOTS.get(alignment, stored_pivot)


def index_metas():
    """Index all Assets/Sprites/**/*.meta by guid.

    Returns (meta_by_guid, godot_path_by_guid).
    """
    meta_by_guid = {}
    godot_path_by_guid = {}
    for root, _dirs, files in os.walk(SPRITES_DIR):
        for fn in files:
            if not fn.endswith(".meta"):
                continue
            meta_path = os.path.join(root, fn)
            meta = parse_meta(meta_path)
            if not meta["guid"]:
                continue
            # PNG path: same dir, strip .meta
            png_path = meta_path[:-5]  # remove '.meta'
            # Godot path: Assets/Sprites/... -> res://assets/sprites/...
            rel = os.path.relpath(png_path, UNITY_PROJECT)
            # rel is like 'Assets\Sprites\platforms\castle_platforms.png'
            parts = rel.split(os.sep)
            # parts[0]='Assets', parts[1]='Sprites', rest = subpath
            sub = "/".join(parts[2:])
            godot_path = "res://assets/sprites/" + sub
            meta_by_guid[meta["guid"]] = meta
            godot_path_by_guid[meta["guid"]] = godot_path
    return meta_by_guid, godot_path_by_guid


# ---------------------------------------------------------------------------
# Scene / prefab indexing
# ---------------------------------------------------------------------------
def build_index(docs):
    """Build GameObject/Transform/SpriteRenderer/collider indexes from docs."""
    gos = {}
    trans = {}
    srs = {}
    colls = {}
    for d in docs:
        if d["tag"] == 1:
            gos[d["id"]] = d
        elif d["tag"] == 4:
            trans[d["id"]] = d
        elif d["tag"] == 212:
            srs[d["id"]] = d
        elif d["tag"] in (61, 60, 58):
            colls[d["id"]] = d

    go_to_trans = {}
    for tid, tf in trans.items():
        txt = "\n".join(tf["lines"])
        gm = re.search(r'm_GameObject:\s*\{fileID:\s*(-?\d+)\}', txt)
        if gm:
            go_to_trans[int(gm.group(1))] = tid

    trans_father = {}
    for tid, tf in trans.items():
        txt = "\n".join(tf["lines"])
        mf = re.search(r'm_Father:\s*\{fileID:\s*(-?\d+)\}', txt)
        trans_father[tid] = int(mf.group(1)) if mf else 0

    return gos, trans, srs, colls, go_to_trans, trans_father


def load_prefabs(scene_docs):
    """Parse prefab files referenced by PrefabInstances and merge their docs.

    Returns (merged_docs, prefab_root_overrides).
    prefab_root_overrides: {transform_id: (pos, scale, rot, father)}
    """
    merged = list(scene_docs)
    overrides = {}

    # Find PrefabInstances in the scene.
    for d in scene_docs:
        if d["tag"] != 1001:
            continue
        txt = "\n".join(d["lines"])
        src = re.search(r'm_SourcePrefab:\s*\{fileID:\s*\d+,\s*guid:\s*([0-9a-f]+)', txt)
        if not src:
            continue
        guid = src.group(1)
        # Find the prefab file by guid.
        prefab_path = None
        for root, _dirs, files in os.walk(PREFABS_DIR):
            for fn in files:
                if fn.endswith(".meta"):
                    mp = os.path.join(root, fn)
                    with open(mp, encoding="utf-8", errors="replace") as f:
                        head = f.read(200)
                    if re.search(rf'^guid:\s*{guid}\s*$', head, re.M):
                        prefab_path = mp[:-5]
                        break
            if prefab_path:
                break
        if not prefab_path:
            print(f"WARNING: prefab guid {guid} not found; skipping instance")
            continue

        prefab_docs = parse_docs(prefab_path)
        # Find the prefab root transform (m_Father == 0).
        root_tid = None
        for pd in prefab_docs:
            if pd["tag"] == 4:
                ptxt = "\n".join(pd["lines"])
                mf = re.search(r'm_Father:\s*\{fileID:\s*(-?\d+)\}', ptxt)
                if mf and int(mf.group(1)) == 0:
                    root_tid = pd["id"]
                    break
        if root_tid is None:
            print(f"WARNING: no root transform in prefab {prefab_path}")
            continue

        # Apply overrides from the PrefabInstance modifications.
        pos = None
        scale = None
        rot = None
        father = None
        tparent = re.search(r'm_TransformParent:\s*\{fileID:\s*(-?\d+)\}', txt)
        if tparent:
            father = int(tparent.group(1))
        for m in re.finditer(
            r'target:\s*\{fileID:\s*(-?\d+),\s*guid:\s*[0-9a-f]+.*?\}'
            r'\s*\n\s*propertyPath:\s*(\S+)\s*\n\s*value:\s*(\S+)',
            txt,
        ):
            tid, prop, val = m.group(1), m.group(2), m.group(3)
            if int(tid) != root_tid:
                continue
            try:
                fval = float(val)
            except ValueError:
                continue
            if prop == "m_LocalPosition.x":
                pos = (fval, pos[1] if pos else 0.0, pos[2] if pos else 0.0)
            elif prop == "m_LocalPosition.y":
                pos = (pos[0] if pos else 0.0, fval, pos[2] if pos else 0.0)
            elif prop == "m_LocalPosition.z":
                pos = (pos[0] if pos else 0.0, pos[1] if pos else 0.0, fval)
            elif prop == "m_LocalScale.x":
                scale = (fval, scale[1] if scale else 1.0, scale[2] if scale else 1.0)
            elif prop == "m_LocalScale.y":
                scale = (scale[0] if scale else 1.0, fval, scale[2] if scale else 1.0)
            elif prop == "m_LocalScale.z":
                scale = (scale[0] if scale else 1.0, scale[1] if scale else 1.0, fval)
            elif prop == "m_LocalRotation.z":
                rot = fval

        overrides[root_tid] = (pos, scale, rot, father)
        merged.extend(prefab_docs)

    return merged, overrides


# ---------------------------------------------------------------------------
# World position resolution
# ---------------------------------------------------------------------------
def compute_world(goid, gos, trans, go_to_trans, trans_father, overrides):
    """Return (world_pos(x,y), world_scale(x,y), world_rot_z_deg)."""
    tid = go_to_trans.get(goid)
    if tid is None:
        return (0.0, 0.0), (1.0, 1.0), 0.0

    # Own local transform (with prefab override applied if any).
    txt = "\n".join(trans[tid]["lines"])
    pos = parse_vec3(txt, "m_LocalPosition")[:2]
    scale = parse_vec3(txt, "m_LocalScale")[:2]
    rot = parse_vec3(txt, "m_LocalEulerAnglesHint")[2]

    if tid in overrides:
        opos, oscale, orot, ofather = overrides[tid]
        if opos:
            pos = (opos[0], opos[1])
        if oscale:
            scale = (oscale[0], oscale[1])
        if orot is not None:
            rot = orot

    # Walk up the parent chain summing positions.
    wx, wy = pos
    cur = trans_father.get(tid, 0)
    while cur != 0:
        ptxt = "\n".join(trans[cur]["lines"])
        ppos = parse_vec3(ptxt, "m_LocalPosition")[:2]
        wx += ppos[0]
        wy += ppos[1]
        cur = trans_father.get(cur, 0)

    return (wx, wy), scale, rot


# ---------------------------------------------------------------------------
# Godot scene emission
# ---------------------------------------------------------------------------
class SceneWriter:
    def __init__(self):
        self.ext_resources = []  # list of (id, line)
        self.sub_resources = []  # list of (id, line)
        self.nodes = []
        self._ext_counter = 0
        self._sub_counter = 0
        self._texture_ids = {}   # res path -> ext id
        self._atlas_ids = {}     # (res path, rect) -> sub id
        self._shape_ids = {}     # (type, params) -> sub id

    def ext_texture(self, res_path):
        if res_path in self._texture_ids:
            return self._texture_ids[res_path]
        self._ext_counter += 1
        eid = f"{self._ext_counter}_tex"
        self._texture_ids[res_path] = eid
        self.ext_resources.append(
            (eid, f'[ext_resource type="Texture2D" path="{res_path}" id="{eid}"]')
        )
        return eid

    def sub_atlas(self, res_path, rect):
        key = (res_path, rect)
        if key in self._atlas_ids:
            return self._atlas_ids[key]
        self._sub_counter += 1
        sid = f"AtlasTexture_{self._sub_counter}"
        self._atlas_ids[key] = sid
        eid = self.ext_texture(res_path)
        x, y, w, h = rect
        # Godot AtlasTexture regions are top-left based, but Unity .meta sprite
        # rects are bottom-left based. Flip Y so the same band of the texture
        # is sampled as Unity shows.
        tex_h = parse_png_size(godot_path_to_abs(res_path))[1]
        gy = tex_h - (y + h) if tex_h else y
        self.sub_resources.append(
            f'[sub_resource type="AtlasTexture" id="{sid}"]\n'
            f"atlas = ExtResource(\"{eid}\")\n"
            f"region = Rect2({_fmt(x)}, {_fmt(gy)}, {_fmt(w)}, {_fmt(h)})"
        )
        return sid

    def sub_shape(self, stype, params):
        if stype == "ConvexPolygonShape2D":
            key = (stype, tuple(params))
        else:
            key = (stype, params)
        if key in self._shape_ids:
            return self._shape_ids[key]
        self._sub_counter += 1
        sid = f"{stype}_{self._sub_counter}"
        self._shape_ids[key] = sid
        if stype == "RectangleShape2D":
            body = f'size = Vector2({_fmt(params[0])}, {_fmt(params[1])})'
        elif stype == "CircleShape2D":
            body = f"radius = {_fmt(params)}"
        elif stype == "ConvexPolygonShape2D":
            pts = ", ".join(f"{_fmt(p[0])}, {_fmt(p[1])}" for p in params)
            body = f"points = PackedVector2Array({pts})"
        else:
            body = ""
        self.sub_resources.append(
            f'[sub_resource type="{stype}" id="{sid}"]\n{body}'
        )
        return sid

    def add_node(self, block):
        self.nodes.append(block)


def _fmt(v):
    """Format a float compactly for .tscn output."""
    if isinstance(v, int):
        return str(v)
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    if s in ("", "-"):
        s = "0"
    return s


def color_str(c):
    return f"Color({_fmt(c[0])}, {_fmt(c[1])}, {_fmt(c[2])}, {_fmt(c[3])})"


def vec2_str(v):
    return f"Vector2({_fmt(v[0])}, {_fmt(v[1])})"


def main():
    print("Parsing Unity scene...")
    scene_docs = parse_docs(SCENE_PATH)
    print(f"  scene docs: {len(scene_docs)}")

    print("Loading prefabs...")
    all_docs, overrides = load_prefabs(scene_docs)
    print(f"  total docs after prefabs: {len(all_docs)}")

    gos, trans, srs, colls, go_to_trans, trans_father = build_index(all_docs)

    print("Indexing sprite metadata...")
    meta_by_guid, godot_path_by_guid = index_metas()

    # Map collider component -> its GameObject.
    coll_go = {}
    for cid, c in colls.items():
        txt = "\n".join(c["lines"])
        gm = re.search(r'm_GameObject:\s*\{fileID:\s*(-?\d+)\}', txt)
        if gm:
            coll_go[cid] = int(gm.group(1))

    # Map SpriteRenderer -> its GameObject.
    sr_go = {}
    for sid, sr in srs.items():
        txt = "\n".join(sr["lines"])
        gm = re.search(r'm_GameObject:\s*\{fileID:\s*(-?\d+)\}', txt)
        if gm:
            sr_go[sid] = int(gm.group(1))

    # Group colliders and sprites by GameObject.
    go_colliders = {}
    for cid, goid in coll_go.items():
        go_colliders.setdefault(goid, []).append(cid)
    go_sprites = {}
    for sid, goid in sr_go.items():
        go_sprites.setdefault(goid, []).append(sid)

    # Determine which GameObjects to process: those with a sprite or collider.
    candidates = set(go_colliders.keys()) | set(go_sprites.keys())

    writer = SceneWriter()

    stats = {
        "objects_parsed": 0,
        "sprites_emitted": 0,
        "colliders_emitted": 0,
        "skipped": [],
        "warnings": [],
    }

    # Collect emitted node blocks, split into bodies and decorative.
    body_nodes = []
    decor_nodes = []

    for goid in sorted(candidates):
        go = gos.get(goid)
        if go is None:
            continue
        name = get_go_field(go, "m_Name") or "?"
        tag = get_go_field(go, "m_TagString") or "Untagged"
        layer = get_go_field(go, "m_Layer") or "0"
        active = get_go_field(go, "m_IsActive") or "1"

        stats["objects_parsed"] += 1

        # Exclusions.
        if name in EXCLUDED_NAMES:
            stats["skipped"].append(f"{name} (excluded)")
            continue
        if layer == "5":
            stats["skipped"].append(f"{name} (UI layer)")
            continue
        if active == "0":
            stats["skipped"].append(f"{name} (inactive)")
            continue
        # Exclude objects with RectTransform (UI).
        comps = parse_components(go)
        has_rect = any(cid in trans and False for cid in comps)  # placeholder
        # Check for RectTransform (tag 224) among components.
        rect_transform_ids = {d["id"] for d in all_docs if d["tag"] == 224}
        if any(cid in rect_transform_ids for cid in comps):
            stats["skipped"].append(f"{name} (RectTransform)")
            continue

        # World transform. Camera-attached objects resolve to camera-local
        # positions (the camera transform sits at the origin), so we emit them
        # as children of the Camera2D node to keep them following the player.
        wpos, wscale, wrot = compute_world(goid, gos, trans, go_to_trans, trans_father, overrides)
        godot_pos = (wpos[0], -wpos[1])
        rot_deg = -wrot
        tid = go_to_trans.get(goid)
        parent = "Camera" if (tid is not None and is_camera_child(tid, trans_father)) else "Map"

        collider_ids = go_colliders.get(goid, [])
        sprite_ids = go_sprites.get(goid, [])

        # Resolve sprite info.
        sprite_info = None
        if sprite_ids:
            sid = sprite_ids[0]
            stxt = "\n".join(srs[sid]["lines"])
            sm = re.search(r'm_Sprite:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]+)', stxt)
            if sm:
                sfileid = sm.group(1)
                sguid = sm.group(2)
                color = parse_color(stxt, "m_Color")
                flipx = (get_val(stxt, "m_FlipX") or "0") == "1"
                flipy = (get_val(stxt, "m_FlipY") or "0") == "1"
                sort = int(get_val(stxt, "m_SortingOrder") or "0")
                sprite_info = {
                    "fileid": sfileid,
                    "guid": sguid,
                    "color": color,
                    "flipx": flipx,
                    "flipy": flipy,
                    "sort": sort,
                }

        is_builtin_square = (
            sprite_info is not None
            and sprite_info["guid"] == BUILTIN_SQUARE_GUID
            and sprite_info["fileid"] == BUILTIN_SQUARE_FILEID
        )

        # Determine collision layer.
        coll_layer = None
        if collider_ids:
            if tag == "Wall":
                coll_layer = 4
            elif tag == "Ground":
                coll_layer = 2
            elif tag == "Slope":
                coll_layer = 8
            elif tag == "CameraTrigger":
                coll_layer = 16
            elif tag == "Platform":
                coll_layer = 32
            else:
                # Untagged colliders: treat as platform (moving/destroyable) or skip.
                # Prefab platform objects are tagged Ground/Wall but belong to platforms.
                # Detect by name containing 'Platform' or being a prefab object.
                if "Platform" in name or goid > 1000000000:
                    coll_layer = 32
                else:
                    # Untagged non-platform collider (e.g. dev triggers) -> skip physics.
                    coll_layer = None

        # Build the node.
        if collider_ids and coll_layer is not None:
            # StaticBody2D with collision + optional visual.
            block = _emit_body(
                writer, goid, name, godot_pos, wscale, rot_deg, coll_layer,
                collider_ids, sprite_info, is_builtin_square, colls,
                meta_by_guid, godot_path_by_guid, stats, parent,
            )
            if block:
                body_nodes.append(block)
                stats["colliders_emitted"] += 1
        elif sprite_info is not None:
            # Decorative sprite only.
            block = _emit_decor(
                writer, goid, name, godot_pos, wscale, rot_deg,
                sprite_info, is_builtin_square, meta_by_guid, godot_path_by_guid,
                stats, parent,
            )
            if block:
                decor_nodes.append(block)
                stats["sprites_emitted"] += 1
        else:
            stats["skipped"].append(f"{name} (no sprite/collider)")

    # Assemble the scene.
    scene = _assemble_scene(writer, body_nodes, decor_nodes)

    with open(OUT_SCENE, "w", encoding="utf-8", newline="\n") as f:
        f.write(scene)

    print("\n=== SUMMARY ===")
    print(f"Objects parsed: {stats['objects_parsed']}")
    print(f"Sprites emitted: {stats['sprites_emitted']}")
    print(f"Colliders emitted: {stats['colliders_emitted']}")
    print(f"Skipped: {len(stats['skipped'])}")
    for s in stats["skipped"]:
        print(f"  - {s}")
    print(f"Warnings: {len(stats['warnings'])}")
    for w in stats["warnings"]:
        print(f"  - {w}")
    print(f"Player spawn: (1.18, 4.681)")
    print(f"Camera zoom: (89.66, 89.66)")
    print(f"Wrote: {OUT_SCENE}")


def _emit_body(writer, goid, name, godot_pos, wscale, rot_deg, coll_layer,
               collider_ids, sprite_info, is_builtin_square, colls,
               meta_by_guid, godot_path_by_guid, stats, parent="Map"):
    """Emit a StaticBody2D node block (string)."""
    lines = []
    node_name = _unique_name(name, goid)
    lines.append(f'[node name="{node_name}" type="StaticBody2D" parent="{parent}"]')
    lines.append(f"collision_layer = {coll_layer}")
    lines.append(f"position = {vec2_str(godot_pos)}")
    if rot_deg != 0.0:
        lines.append(f"rotation_degrees = {_fmt(rot_deg)}")
    if sprite_info is not None:
        lines.append(f"z_index = {sprite_info['sort']}")

    # Body scale: built-in square -> unityLocalScale; real texture -> 1.
    if is_builtin_square:
        lines.append(f"scale = {vec2_str(wscale)}")
    else:
        lines.append("scale = Vector2(1, 1)")

    # Collision shape.
    for cid in collider_ids:
        c = colls[cid]
        ctxt = "\n".join(c["lines"])
        if c["tag"] == 61:  # BoxCollider2D
            size = parse_vec3(ctxt, "m_Size")[:2]
            if is_builtin_square:
                shape_id = writer.sub_shape("RectangleShape2D", (1.0, 1.0))
            else:
                shape_id = writer.sub_shape(
                    "RectangleShape2D", (size[0] * wscale[0], size[1] * wscale[1])
                )
            lines.append(f'[node name="CollisionShape2D" type="CollisionShape2D" parent="{parent}/{node_name}"]')
            lines.append(f'shape = SubResource("{shape_id}")')
        elif c["tag"] == 60:  # PolygonCollider2D
            # CollisionPolygon2D (SOLIDS) auto-decomposes concave polygons into
            # convex parts, matching Unity's PolygonCollider2D semantics.
            pts = _polygon_points(ctxt)
            if not is_builtin_square:
                pts = [(p[0] * wscale[0], p[1] * wscale[1]) for p in pts]
            poly_str = ", ".join(f"{_fmt(p[0])}, {_fmt(p[1])}" for p in pts)
            lines.append(f'[node name="CollisionPolygon2D" type="CollisionPolygon2D" parent="{parent}/{node_name}"]')
            lines.append(f"polygon = PackedVector2Array({poly_str})")
        elif c["tag"] == 58:  # CircleCollider2D
            radius = float(get_val(ctxt, "m_Radius") or "0")
            if is_builtin_square:
                shape_id = writer.sub_shape("CircleShape2D", radius)
            else:
                shape_id = writer.sub_shape("CircleShape2D", radius * wscale[0])
            lines.append(f'[node name="CollisionShape2D" type="CollisionShape2D" parent="{parent}/{node_name}"]')
            lines.append(f'shape = SubResource("{shape_id}")')

    # Visual child.
    if sprite_info is not None:
        if is_builtin_square:
            # Polygon2D 1x1 rect, color = tint.
            lines.append(f'[node name="Polygon2D" type="Polygon2D" parent="{parent}/{node_name}"]')
            lines.append(f"color = {color_str(sprite_info['color'])}")
            lines.append("polygon = PackedVector2Array(-0.5, -0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5)")
        else:
            # Real-texture sprite child at scale unityLocalScale/ppu.
            res = _resolve_sprite(writer, sprite_info, wscale, meta_by_guid,
                                  godot_path_by_guid, stats)
            if res is None:
                return None
            tex_ref, scale, offset = res
            lines.append(f'[node name="Sprite2D" type="Sprite2D" parent="{parent}/{node_name}"]')
            lines.append(f"texture = {tex_ref}")
            lines.append("centered = true")
            if offset[0] != 0.0 or offset[1] != 0.0:
                lines.append(f"offset = {vec2_str(offset)}")
            lines.append(f"scale = {vec2_str(scale)}")
            if sprite_info["flipx"]:
                lines.append("flip_h = true")
            if sprite_info["flipy"]:
                lines.append("flip_v = true")
            lines.append(f"modulate = {color_str(sprite_info['color'])}")

    return "\n".join(lines)


def _emit_decor(writer, goid, name, godot_pos, wscale, rot_deg, sprite_info,
                is_builtin_square, meta_by_guid, godot_path_by_guid, stats,
                parent="Map"):
    """Emit a decorative Sprite2D or Polygon2D node block."""
    node_name = _unique_name(name, goid)
    if is_builtin_square:
        # Built-in square with no collider -> Polygon2D (e.g. Fog).
        lines = [f'[node name="{node_name}" type="Polygon2D" parent="{parent}"]']
        lines.append(f"position = {vec2_str(godot_pos)}")
        if rot_deg != 0.0:
            lines.append(f"rotation_degrees = {_fmt(rot_deg)}")
        lines.append(f"scale = {vec2_str(wscale)}")
        lines.append(f"z_index = {sprite_info['sort']}")
        lines.append(f"color = {color_str(sprite_info['color'])}")
        lines.append("polygon = PackedVector2Array(-0.5, -0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5)")
        return "\n".join(lines)

    res = _resolve_sprite(writer, sprite_info, wscale, meta_by_guid,
                          godot_path_by_guid, stats)
    if res is None:
        return None
    tex_ref, scale, offset = res
    lines = [f'[node name="{node_name}" type="Sprite2D" parent="{parent}"]']
    lines.append(f"position = {vec2_str(godot_pos)}")
    if rot_deg != 0.0:
        lines.append(f"rotation_degrees = {_fmt(rot_deg)}")
    lines.append(f"texture = {tex_ref}")
    lines.append("centered = true")
    if offset[0] != 0.0 or offset[1] != 0.0:
        lines.append(f"offset = {vec2_str(offset)}")
    lines.append(f"scale = {vec2_str(scale)}")
    if sprite_info["flipx"]:
        lines.append("flip_h = true")
    if sprite_info["flipy"]:
        lines.append("flip_v = true")
    lines.append(f"modulate = {color_str(sprite_info['color'])}")
    lines.append(f"z_index = {sprite_info['sort']}")
    return "\n".join(lines)


def _resolve_sprite(writer, sprite_info, local_scale, meta_by_guid,
                    godot_path_by_guid, stats):
    """Resolve a sprite to (texture_ref, scale, offset).

    Returns None if the texture is missing.
    """
    guid = sprite_info["guid"]
    fileid = sprite_info["fileid"]
    meta = meta_by_guid.get(guid)
    if meta is None:
        stats["warnings"].append(f"sprite guid {guid} not in meta index")
        return None
    godot_path = godot_path_by_guid.get(guid)
    if godot_path is None:
        stats["warnings"].append(f"sprite guid {guid} has no godot path")
        return None

    # Verify the texture exists.
    abs_path = godot_path_to_abs(godot_path)
    if not os.path.exists(abs_path):
        stats["warnings"].append(f"missing texture: {godot_path}")
        return None

    ppu = meta["ppu"]
    scale = (local_scale[0] / ppu, local_scale[1] / ppu)
    if meta["single"]:
        # Whole texture.
        w, h = parse_png_size(abs_path)
        pivot = effective_pivot(meta["pivot"], meta["alignment"])
        tex_ref = f'ExtResource("{writer.ext_texture(godot_path)}")'
        offset = ((0.5 - pivot[0]) * w, (pivot[1] - 0.5) * h)
        return tex_ref, scale, offset
    else:
        # Sheet sub-sprite.
        entry = meta["sprites"].get(int(fileid))
        if entry is None:
            stats["warnings"].append(
                f"sprite fileID {fileid} not found in sheet {godot_path}"
            )
            return None
        _name, rect, pivot, alignment = entry
        x, y, w, h = rect
        sid = writer.sub_atlas(godot_path, (x, y, w, h))
        tex_ref = f'SubResource("{sid}")'
        pivot = effective_pivot(pivot, alignment)
        offset = ((0.5 - pivot[0]) * w, (pivot[1] - 0.5) * h)
        return tex_ref, scale, offset


def _polygon_points(ctxt):
    """Extract flattened points from a PolygonCollider2D m_Points/m_Paths.

    Only the m_Points/m_Paths section is scanned, so offset/pivot/size fields
    (which also serialize as {x, y}) are not mistaken for polygon vertices.
    """
    section = ctxt.split("m_Points:", 1)[-1]
    pts = []
    for m in re.finditer(r'\{x:\s*([-\d.eE]+),\s*y:\s*([-\d.eE]+)\}', section):
        pts.append((float(m.group(1)), float(m.group(2))))
    return pts


_used_names = set()


def _unique_name(name, goid):
    """Return a name unique among all emitted siblings.

    Godot requires unique sibling names, and Unity sources can collide after
    sanitization (e.g. "walls (2)" and the 3rd "walls" both become "walls_2"),
    so every issued name is tracked against a global set.
    """
    base = re.sub(r'[^A-Za-z0-9_ ]', '', name).strip() or "Node"
    base = base.replace(" ", "_")
    candidate = base
    n = 0
    while candidate in _used_names:
        n += 1
        candidate = f"{base}_{n}"
    _used_names.add(candidate)
    return candidate


def _assemble_scene(writer, body_nodes, decor_nodes):
    """Assemble the final .tscn text."""
    # Fixed shell resources.
    shell_ext = [
        '[ext_resource type="Script" path="res://scenes/level/level.gd" id="1_script"]',
        '[ext_resource type="PackedScene" path="res://scenes/player/player.tscn" id="3_player"]',
        '[ext_resource type="PackedScene" path="res://scenes/ui/ui.tscn" id="4_ui"]',
    ]
    shell_sub = [
        '[sub_resource type="RectangleShape2D" id="RectangleShape2D_trigger"]\n'
        "size = Vector2(6, 1)"
    ]

    ext_lines = shell_ext + [line for _id, line in writer.ext_resources]
    sub_lines = shell_sub + writer.sub_resources

    load_steps = 1 + len(ext_lines) + len(sub_lines)

    out = []
    out.append(f"[gd_scene load_steps={load_steps} format=3]")
    out.append("")
    for line in ext_lines:
        out.append(line)
    if ext_lines:
        out.append("")
    for line in sub_lines:
        out.append(line)
    if sub_lines:
        out.append("")

    # Root.
    out.append('[node name="Level" type="Node2D"]')
    out.append('script = ExtResource("1_script")')
    out.append("")
    # Camera.
    out.append('[node name="Camera" type="Camera2D" parent="."]')
    out.append("zoom = Vector2(89.66, 89.66)")
    out.append("")
    # Player.
    out.append('[node name="Player" parent="." instance=ExtResource("3_player")]')
    out.append("position = Vector2(1.18, 4.681)")
    out.append("")
    # CameraDownTrigger.
    out.append('[node name="CameraDownTrigger" type="Area2D" parent="."]')
    out.append("collision_layer = 16")
    out.append("collision_mask = 1")
    out.append("position = Vector2(0, -8)")
    out.append("")
    out.append('[node name="CollisionShape2D" type="CollisionShape2D" parent="CameraDownTrigger"]')
    out.append('shape = SubResource("RectangleShape2D_trigger")')
    out.append("")
    # Map.
    out.append('[node name="Map" type="Node2D" parent="."]')
    out.append("")
    # Bodies first, then decorative.
    for b in body_nodes:
        out.append(b)
        out.append("")
    for d in decor_nodes:
        out.append(d)
        out.append("")
    # UI.
    out.append('[node name="UI" parent="." instance=ExtResource("4_ui")]')
    out.append("")
    # Connection.
    out.append('[connection signal="body_entered" from="CameraDownTrigger" to="." method="_on_camera_down_trigger_body_entered"]')

    return "\n".join(out)


if __name__ == "__main__":
    main()
