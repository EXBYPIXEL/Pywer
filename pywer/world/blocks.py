# ---------------------------------------------------------------- blocks, terrain, chunks
"""Block definitions, tool tiers, hardness, sound tables, and drop calculation."""

import math

from ..util.nbt import T_BYTE, T_INT, T_STR, block_state_hash
from ..data.item_table import item_runtime_id

BLOCK_DEFS = {}  # key -> (identifier, states)
BLOCK_RUNTIME = {}  # key -> network block runtime id
BLOCK_KEYS = []  # index -> key (used by the chunk builder)
BLOCK_INDEX = {}  # key -> index

# Canonical network runtime ids for protocol 766 (Bedrock 1.21.50).
#
# The wire runtime id is NOT a hash of the block state: it is the *index* of the
# state in the client's built-in block palette
# (canonical_block_states-1.21.50.nbt, 15162 entries). PocketMine-MP sends an
# empty StartGame block palette and ``blockNetworkIdsAreHashes = false`` for this
# version, so chunk palettes and UpdateBlock carry these indices and the client
# resolves them against its own palette. Using a state hash here (the previous
# behaviour) produced ids the client could not resolve, so no block rendered.
CANONICAL_RUNTIME = {
    "air": 11996,
    "stone": 2403,
    "grass_block": 10539,
    "dirt": 9362,
    "coarse_dirt": 6304,
    "sand": 5895,
    "gravel": 15123,
    "cobblestone": 4904,
    "oak_planks": 13758,
    "sandstone": 4953,
    "bedrock": 12537,
    "water": 8785,
    "oak_log": 1254,
    "oak_leaves": 2623,
    "crafting_table": 10023,
    # 1.21.50 chest carries ``minecraft:cardinal_direction``; "north" is the
    # vanilla default facing.
    "chest": 12695,
    "furnace": 14121,
    "lit_furnace": 13245,
    "blast_furnace": 13782,
    "smoker": 2398,
    "tnt": 12014,
    "enchanting_table": 12058,
    "brewing_stand": 13766,
    "stonecutter_block": 13789,
    "anvil": 11963,
    "gold_block": 1305,
}


def register_block(key, identifier=None, states=None, runtime_id=None):
    """Add a block to the server. states example: {"pillar_axis": (T_STR, "y"), "persistent_bit": (T_BYTE, 0)}

    ``runtime_id`` is the canonical network runtime id. When omitted it is taken
    from :data:`CANONICAL_RUNTIME`; an unknown block falls back to a state hash
    only so custom registrations do not crash (such a block will not render).
    """
    identifier = identifier or ("minecraft:" + key)
    states = dict(states or {})
    BLOCK_DEFS[key] = (identifier, states)
    if runtime_id is None:
        runtime_id = CANONICAL_RUNTIME.get(key)
    if runtime_id is None:
        runtime_id = block_state_hash(identifier, states)
    BLOCK_RUNTIME[key] = runtime_id
    if key not in BLOCK_INDEX:
        BLOCK_INDEX[key] = len(BLOCK_KEYS)
        BLOCK_KEYS.append(key)


for _k in (
    "air",
    "stone",
    "grass_block",
    "dirt",
    "coarse_dirt",
    "sand",
    "gravel",
    "cobblestone",
    "oak_planks",
    "sandstone",
):
    register_block(_k)

register_block("bedrock", states={"infiniburn_bit": (T_BYTE, 0)})
register_block("water", states={"liquid_depth": (T_INT, 0)})
register_block("oak_log", states={"pillar_axis": (T_STR, "y")})
register_block("oak_leaves", states={"persistent_bit": (T_BYTE, 0), "update_bit": (T_BYTE, 0)})
register_block("crafting_table")
register_block("chest", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("furnace", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("lit_furnace", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("blast_furnace", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("smoker", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("tnt", states={"explode_bit": (T_BYTE, 0)})
register_block("enchanting_table")
register_block(
    "brewing_stand",
    states={
        "brewing_stand_slot_a_bit": (T_BYTE, 0),
        "brewing_stand_slot_b_bit": (T_BYTE, 0),
        "brewing_stand_slot_c_bit": (T_BYTE, 0),
    },
)
register_block("stonecutter_block", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("anvil", states={"minecraft:cardinal_direction": (T_STR, "north")})
register_block("gold_block")

# ---------------------------------------------------------------- tools
# BlockToolType (PocketMine bit values)
TOOL_NONE = 0
TOOL_SWORD = 1 << 0
TOOL_SHOVEL = 1 << 1
TOOL_PICKAXE = 1 << 2
TOOL_AXE = 1 << 3
TOOL_SHEARS = 1 << 4
TOOL_HOE = 1 << 5

# block key -> (required tool type, required harvest level)
BLOCK_TOOL = {
    "stone": (TOOL_PICKAXE, 1),
    "cobblestone": (TOOL_PICKAXE, 1),
    "sandstone": (TOOL_PICKAXE, 1),
    "bedrock": (TOOL_PICKAXE, 7),
    "dirt": (TOOL_SHOVEL, 0),
    "coarse_dirt": (TOOL_SHOVEL, 0),
    "grass_block": (TOOL_SHOVEL, 0),
    "sand": (TOOL_SHOVEL, 0),
    "gravel": (TOOL_SHOVEL, 0),
    "furnace": (TOOL_PICKAXE, 1),
    "lit_furnace": (TOOL_PICKAXE, 1),
    "blast_furnace": (TOOL_PICKAXE, 1),
    "smoker": (TOOL_PICKAXE, 1),
    "stonecutter_block": (TOOL_PICKAXE, 1),
    "anvil": (TOOL_PICKAXE, 1),
    "gold_block": (TOOL_PICKAXE, 1),
    "enchanting_table": (TOOL_PICKAXE, 1),
    "tnt": (TOOL_NONE, 0),
    "brewing_stand": (TOOL_NONE, 0),
    "oak_log": (TOOL_AXE, 0),
    "oak_planks": (TOOL_AXE, 0),
    "crafting_table": (TOOL_AXE, 0),
    "chest": (TOOL_AXE, 0),
    "oak_leaves": (TOOL_NONE, 0),
    "water": (TOOL_NONE, 0),
    "air": (TOOL_NONE, 0),
}

# ToolTier: item-name prefix -> (harvest level, mining speed)
TOOL_TIERS = {
    "wooden": (1, 2),
    "stone": (2, 4),
    "iron": (3, 6),
    "diamond": (4, 8),
    "netherite": (5, 9),
}

# item key -> (tool type, harvest level, mining speed)
TOOLS = {}
for _kind, _bit in (("sword", TOOL_SWORD), ("pickaxe", TOOL_PICKAXE), ("axe", TOOL_AXE), ("shovel", TOOL_SHOVEL), ("hoe", TOOL_HOE)):
    for _tier, (_lvl, _speed) in TOOL_TIERS.items():
        TOOLS["%s_%s" % (_tier, _kind)] = (_bit, _lvl, _speed)
TOOLS["shears"] = (TOOL_SHEARS, 1, 15)

# ---------------------------------------------------------------- items, drops, hardness, sounds
# Runtime item ids from item type dictionary
ITEM_RUNTIME = {
    k: item_runtime_id(k)
    for k in (
        "air",
        "stone",
        "grass_block",
        "dirt",
        "coarse_dirt",
        "sand",
        "gravel",
        "cobblestone",
        "sandstone",
        "oak_planks",
        "oak_log",
        "oak_leaves",
        "bedrock",
        "water",
        "crafting_table",
        "chest",
        "furnace",
        "lit_furnace",
        "blast_furnace",
        "smoker",
        "tnt",
        "enchanting_table",
        "brewing_stand",
        "stonecutter_block",
        "anvil",
        "gold_block",
        "stick",
        "flint",
        "shears",
        "bow",
        "arrow",
        "snowball",
    )
}
ITEM_RUNTIME.update({k: v for k, v in ((name, item_runtime_id(name)) for name in TOOLS) if v is not None})
ITEM_RUNTIME = {k: v for k, v in ITEM_RUNTIME.items() if v is not None}

RUNTIME_TO_KEY = {}  # network block id (unsigned) -> block key
ITEM_TO_KEY = {}  # legacy numeric item id -> item key

for _k, _rid in BLOCK_RUNTIME.items():
    RUNTIME_TO_KEY.setdefault(_rid & 0xFFFFFFFF, _k)

for _k, _iid in ITEM_RUNTIME.items():
    ITEM_TO_KEY.setdefault(_iid, _k)
    ITEM_TO_KEY.setdefault(_iid & 0xFFFF, _k)  # item ids travel as signed 16-bit

# Vanilla-style drops
DROP_FOR_BLOCK = {
    "stone": [("cobblestone", 1)],
    "cobblestone": [("cobblestone", 1)],
    "dirt": [("dirt", 1)],
    "grass_block": [("dirt", 1)],
    "coarse_dirt": [("dirt", 1)],
    "sand": [("sand", 1)],
    "gravel": [("gravel", 1)],
    "sandstone": [("sandstone", 1)],
    "oak_log": [("oak_log", 1)],
    "oak_planks": [("oak_planks", 1)],
    "crafting_table": [("crafting_table", 1)],
    "chest": [("chest", 1)],
    "furnace": [("furnace", 1)],
    "lit_furnace": [("furnace", 1)],
    "blast_furnace": [("blast_furnace", 1)],
    "smoker": [("smoker", 1)],
    "tnt": [("tnt", 1)],
    "enchanting_table": [("enchanting_table", 1)],
    "brewing_stand": [("brewing_stand", 1)],
    "stonecutter_block": [("stonecutter_block", 1)],
    "anvil": [("anvil", 1)],
    "gold_block": [("gold_block", 1)],
}

# Vanilla secondary drops
SECONDARY_DROP = {"coal_ore": [("coal", 1)], "iron_ore": [("iron_ingot", 1)]}

# Vanilla sound event ids per block material: (dig/break, step, place)
BLOCK_SOUND = {
    "stone": ("dig.stone", "step.stone", "place.stone"),
    "cobblestone": ("dig.stone", "step.stone", "place.stone"),
    "bedrock": ("dig.stone", "step.stone", "place.stone"),
    "dirt": ("dig.dirt", "step.dirt", "place.dirt"),
    "coarse_dirt": ("dig.dirt", "step.dirt", "place.dirt"),
    "grass_block": ("dig.grass", "step.grass", "place.grass"),
    "sand": ("dig.sand", "step.sand", "place.sand"),
    "gravel": ("dig.gravel", "step.gravel", "place.gravel"),
    "sandstone": ("dig.stone", "step.stone", "place.stone"),
    "oak_log": ("dig.wood", "step.wood", "place.wood"),
    "oak_planks": ("dig.wood", "step.wood", "place.wood"),
    "crafting_table": ("dig.wood", "step.wood", "place.wood"),
    "chest": ("dig.wood", "step.wood", "place.wood"),
    "furnace": ("dig.stone", "step.stone", "place.stone"),
    "lit_furnace": ("dig.stone", "step.stone", "place.stone"),
    "blast_furnace": ("dig.stone", "step.stone", "place.stone"),
    "smoker": ("dig.stone", "step.stone", "place.stone"),
    "tnt": ("dig.grass", "step.grass", "place.grass"),
    "enchanting_table": ("dig.stone", "step.stone", "place.stone"),
    "brewing_stand": ("dig.stone", "step.stone", "place.stone"),
    "stonecutter_block": ("dig.stone", "step.stone", "place.stone"),
    "anvil": ("dig.stone", "step.stone", "place.stone"),
    "gold_block": ("dig.stone", "step.stone", "place.stone"),
    "oak_leaves": ("dig.grass", "step.grass", "place.grass"),
    "water": ("dig.water", "step.water", "place.water"),
    "air": ("dig.grass", "step.grass", "place.grass"),
}


def block_sound(key, index):
    return (BLOCK_SOUND.get(key) or BLOCK_SOUND["air"])[index]


SOUND_BREAK, SOUND_STEP, SOUND_PLACE = 0, 1, 2

# PocketMine's BlockBreakInfo: hardness
BLOCK_HARDNESS = {
    "stone": 1.5,
    "cobblestone": 2.0,
    "dirt": 0.5,
    "grass_block": 0.6,
    "coarse_dirt": 0.75,
    "sand": 0.5,
    "gravel": 0.6,
    "sandstone": 0.8,
    "oak_log": 2.0,
    "oak_planks": 2.0,
    "crafting_table": 2.5,
    "chest": 2.5,
    "furnace": 3.5,
    "lit_furnace": 3.5,
    "blast_furnace": 3.5,
    "smoker": 3.5,
    "tnt": 0.0,
    "enchanting_table": 5.0,
    "brewing_stand": 0.5,
    "stonecutter_block": 3.5,
    "anvil": 5.0,
    "gold_block": 3.0,
    "oak_leaves": 0.2,
    "bedrock": float("inf"),
    "water": float("inf"),
    "air": 0.0,
}


COMPATIBLE_TOOL_MULTIPLIER = 1.5
INCOMPATIBLE_TOOL_MULTIPLIER = 5.0


def tool_info(item_id):
    """(tool type, harvest level, mining speed) for an item id, or None for bare hands."""
    return TOOLS.get(item_key_for_id(item_id))


def tool_compatible(key, item_id):
    """PocketMine BlockBreakInfo::isToolCompatible - tool type and harvest level must both match."""
    required_type, required_level = BLOCK_TOOL.get(key, (TOOL_NONE, 0))
    if required_type == TOOL_NONE or required_level == 0:
        return True
    info = tool_info(item_id)
    if info is None:
        return False
    tool_type, harvest_level, _speed = info
    return bool(tool_type & required_type) and harvest_level >= required_level


def break_seconds(key, item_id=0, on_ground=True, flying=False, underwater=False):
    """Seconds to break `key` while holding `item_id`, exactly as PocketMine computes it."""
    hardness = BLOCK_HARDNESS.get(key)
    if hardness is None or hardness < 0 or not math.isfinite(hardness):
        return None
    if hardness == 0.0:
        return 0.0
    if tool_compatible(key, item_id):
        base = hardness * COMPATIBLE_TOOL_MULTIPLIER
    else:
        base = hardness * INCOMPATIBLE_TOOL_MULTIPLIER
    info = tool_info(item_id)
    if info is not None:
        required_type, _lvl = BLOCK_TOOL.get(key, (TOOL_NONE, 0))
        base /= info[2] if (required_type == TOOL_NONE or (info[0] & required_type)) else 1
    if not on_ground and not flying:
        base *= 5.0
    if underwater:
        base *= 5.0
    return base


def drops_for(key, item_id=0):
    """Drops for a block, honouring tool requirements."""
    if key in ("air", "water", "bedrock"):
        return []
    drops = list(DROP_FOR_BLOCK.get(key, []))
    extra = SECONDARY_DROP.get(key, [])
    if extra and tool_compatible(key, item_id):
        drops += extra
    required_type, required_level = BLOCK_TOOL.get(key, (TOOL_NONE, 0))
    if required_type != TOOL_NONE and required_level > 0 and not tool_compatible(key, item_id):
        return []
    return drops


def item_key_for_id(item_id):
    if item_id <= 0:
        return None
    return ITEM_TO_KEY.get(item_id if item_id <= 0x7FFF else item_id & 0xFFFF)


def block_key_from_runtime(runtime_id):
    return RUNTIME_TO_KEY.get(runtime_id & 0xFFFFFFFF)


def item_key_from_id(item_id):
    key = item_key_for_id(item_id)
    return key if key in BLOCK_RUNTIME else None