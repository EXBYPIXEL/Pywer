# ---------------------------------------------------------------- vanilla crafting recipes
"""Crafting/shapeless/furnace recipe engine loaded from PocketMine's bedrock-data.

Recipes reference items by name; the network uses runtime ids, so ingredients and outputs
are resolved through the item table. Shaped recipes match at any offset, allow the mirrored
pattern, and honour ``meta`` wildcards; shapeless recipes match as a multiset. Recipes are
bucketed by their multiset of input ids so a craft only checks the handful that can match.
"""

import json
from pathlib import Path

from ..data.item_table import ITEM_TABLE

_ITEM_ID = {name: rid for name, rid, cb in ITEM_TABLE}

# Convenience ids (resolved from the item table) for callers/tests.
ID_LOG = _ITEM_ID.get("minecraft:oak_log", 17)
ID_LOG2 = _ITEM_ID.get("minecraft:acacia_log", 162)
ID_PLANKS = _ITEM_ID.get("minecraft:oak_planks", 5)
ID_CRAFTING_TABLE = _ITEM_ID.get("minecraft:crafting_table", 58)
ID_STICK = _ITEM_ID.get("minecraft:stick", 345)
ID_TORCH = _ITEM_ID.get("minecraft:torch", 50)
ID_COAL = _ITEM_ID.get("minecraft:coal", 326)
ID_WOODEN_PICKAXE = _ITEM_ID.get("minecraft:wooden_pickaxe", 334)
ID_WOODEN_SWORD = _ITEM_ID.get("minecraft:wooden_sword", 332)
ID_WOODEN_AXE = _ITEM_ID.get("minecraft:wooden_axe", 335)
ID_WOODEN_SHOVEL = _ITEM_ID.get("minecraft:wooden_shovel", 333)
ID_CHEST = _ITEM_ID.get("minecraft:chest", 54)
_RECIPES_DIR = Path(__file__).resolve().parent.parent / "data" / "recipes"

_EMPTY = frozenset()
_WOOD = (
    "oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove",
    "cherry", "bamboo", "pale_oak", "crimson", "warped",
)


def _short(name):
    return name.split(":", 1)[-1]


def _tag_ids(tag):
    out = set()
    for name, rid in _ITEM_ID.items():
        s = _short(name)
        if tag == "minecraft:planks":
            if s.endswith("_planks"):
                out.add(rid)
        elif tag == "minecraft:wool":
            if s.endswith("_wool"):
                out.add(rid)
        elif tag == "minecraft:wooden_slabs":
            if s.endswith("_slab") and any(s.startswith(w + "_") for w in _WOOD):
                out.add(rid)
        elif tag == "minecraft:logs":
            if s.endswith(("_log", "_wood", "_stem", "_hyphae")):
                out.add(rid)
        elif tag in ("minecraft:stone_tool_materials", "minecraft:stone_crafting_materials"):
            if s in ("cobblestone", "cobbled_deepslate", "blackstone"):
                out.add(rid)
        elif tag == "minecraft:coals":
            if s in ("coal", "charcoal"):
                out.add(rid)
        elif tag == "minecraft:soul_fire_base_blocks":
            if s in ("soul_sand", "soul_soil"):
                out.add(rid)
    return frozenset(out)


_TAG_CACHE = {}


def _ingredient(desc):
    tag = desc.get("tag")
    if tag is not None:
        if tag not in _TAG_CACHE:
            _TAG_CACHE[tag] = _tag_ids(tag)
        return _TAG_CACHE[tag]
    rid = _ITEM_ID.get(desc.get("name"))
    return frozenset((rid,)) if rid is not None else _EMPTY


def _output(entry):
    rid = _ITEM_ID.get(entry.get("name"))
    if rid is None:
        return None
    return (rid, int(entry.get("count", 1) or 1), int(entry.get("meta", 0) or 0))


def _trim(m):
    rows = [i for i, row in enumerate(m) if any(row)]
    if not rows:
        return []
    cols = [j for j in range(len(m[0])) if any(m[i][j] for i in range(len(m)))]
    return [row[min(cols):max(cols) + 1] for row in m[min(rows):max(rows) + 1]]


def _shape_match(grid, recipe):
    if len(grid) != len(recipe) or len(grid[0]) != len(recipe[0]):
        return False
    for i in range(len(grid)):
        for j in range(len(grid[0])):
            cell = recipe[i][j]
            if cell:
                if grid[i][j] not in cell:
                    return False
            elif grid[i][j]:
                return False
    return True


def _shaped_fit(bbox, recipe_sets):
    recipe_sets = _trim(recipe_sets)
    if not recipe_sets:
        return False
    if _shape_match(bbox, recipe_sets):
        return True
    return _shape_match(bbox, [list(reversed(row)) for row in recipe_sets])


def _shapeless_fit(ids, recipe_sets):
    if len(ids) != len(recipe_sets):
        return False
    used = [False] * len(recipe_sets)
    for gid in ids:
        for i, s in enumerate(recipe_sets):
            if not used[i] and gid in s:
                used[i] = True
                break
        else:
            return False
    return True


def _load():
    shaped_exact, shaped_tag = {}, []
    shapeless_exact, shapeless_tag = {}, []
    try:
        shaped = json.loads((_RECIPES_DIR / "shaped_crafting.json").read_text())
        for e in shaped:
            out = _output(e["output"][0])
            if out is None:
                continue
            shape, inp = e["shape"], e["input"]
            sets = [[_ingredient(inp[ch]) if ch != " " else _EMPTY for ch in row] for row in shape]
            has_tag = any("tag" in inp[ch] for row in shape for ch in row if ch != " ")
            if has_tag:
                shaped_tag.append((sets, out))
            else:
                key = tuple(sorted(next(iter(s)) for row in sets for s in row if s))
                shaped_exact.setdefault(key, []).append((sets, out))
    except (OSError, ValueError, KeyError):
        pass
    try:
        shapeless = json.loads((_RECIPES_DIR / "shapeless_crafting.json").read_text())
        for e in shapeless:
            out = _output(e["output"][0])
            if out is None:
                continue
            sets = [_ingredient(desc) for desc in e["input"]]
            if any("tag" in desc for desc in e["input"]):
                shapeless_tag.append((sets, out))
            else:
                key = tuple(sorted(next(iter(s)) for s in sets if s))
                shapeless_exact.setdefault(key, []).append((sets, out))
    except (OSError, ValueError, KeyError):
        pass
    return shaped_exact, shaped_tag, shapeless_exact, shapeless_tag


_SHAPED_EXACT, _SHAPED_TAG, _SHAPELESS_EXACT, _SHAPELESS_TAG = _load()

# Furnace: input runtime id -> (output id, count, meta)
SMELTING = {}
try:
    for e in json.loads((_RECIPES_DIR / "smelting.json").read_text()):
        iid = _ITEM_ID.get(e["input"].get("name"))
        out = _output(e["output"])
        if iid is not None and out is not None:
            SMELTING[iid] = out
except (OSError, ValueError, KeyError):
    pass


def match_recipe(grid):
    """Match a 2x2 or 3x3 crafting grid. Returns (item_id, count, meta) or None.

    ``grid`` is a flat list of (item_id, count, meta) tuples; slot count decides the width.
    """
    n = len(grid)
    width = 2 if n <= 4 else 3
    if n not in (width * width,):
        width = 2 if n <= 4 else 3
    height = n // width
    if width * height != n:
        return None
    ids = [it[0] if it and it[0] else 0 for it in grid]
    cells = [[ids[r * width + c] for c in range(width)] for r in range(height)]
    present = [(r, c) for r in range(height) for c in range(width) if cells[r][c]]
    if not present:
        return None
    r0 = min(r for r, _ in present)
    r1 = max(r for r, _ in present)
    c0 = min(c for _, c in present)
    c1 = max(c for _, c in present)
    bbox = [row[c0:c1 + 1] for row in cells[r0:r1 + 1]]
    key = tuple(sorted(v for v in ids if v))

    for sets, out in _SHAPED_EXACT.get(key, ()):
        if _shaped_fit(bbox, sets):
            return out
    for sets, out in _SHAPELESS_EXACT.get(key, ()):
        if _shapeless_fit([v for v in ids if v], sets):
            return out
    flat = [v for v in ids if v]
    for sets, out in _SHAPED_TAG:
        if _shaped_fit(bbox, sets):
            return out
    for sets, out in _SHAPELESS_TAG:
        if _shapeless_fit(flat, sets):
            return out
    return None