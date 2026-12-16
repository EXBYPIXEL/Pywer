# ---------------------------------------------------------------- StartGamePacket
"""StartGamePacket builder for initializing the world session on client connect."""

import struct
import uuid
from .. import config
from ..util.serializer import ByteWriter
from ..util.nbt import EMPTY_NBT
from ..data.item_table import ITEM_TABLE
from ..world.terrain import SPAWN


def build_start_game(runtime_id, gamemode=None, player_feet=None):
    """Field order follows BedrockProtocol StartGamePacket for 1.21.50.

    `gamemode` is the *player's* game type; the LevelSettings game type below stays on
    config.GAMEMODE because that is the world default. Both are validated: a value the
    protocol does not define must not be written into a packet.

    `player_feet` is where the client spawns the player. PocketMine spawns the client at
    the player's *restored* position; using the world spawn here instead made a returning
    player appear at the world spawn and then get snapped back hundreds of blocks by the
    server, which crashes the client.
    """
    w = ByteWriter()
    world_gamemode = config.GAMEMODE if config.GAMEMODE in config.VALID_GAMEMODES else 0
    if gamemode is None:
        gamemode = world_gamemode
    if gamemode not in config.VALID_GAMEMODES:
        gamemode = 0
    feet = player_feet if player_feet is not None else SPAWN
    w.write_varint64(runtime_id)  # actorUniqueId
    w.write_varuint64(runtime_id)  # actorRuntimeId
    w.write_varint32(gamemode)  # player gamemode
    for v in (feet[0], feet[1] + 1.62, feet[2]):
        w.write_float(v)
    w.write_float(0.0)
    w.write_float(0.0)  # pitch, yaw

    # --- LevelSettings
    w.b += struct.pack("<q", -1)  # seed
    w.write_u16_le(0)
    w.write_string("")
    w.write_varint32(0)  # SpawnSettings: biomeType, biomeName, dimension(overworld)
    w.write_varint32(1)  # generator (infinite)
    w.write_varint32(world_gamemode)  # world gamemode
    w.write_bool(False)  # hardcore
    w.write_varint32(1)  # difficulty
    w.write_varint32(SPAWN[0])
    w.write_varuint32(SPAWN[1])
    w.write_varint32(SPAWN[2])  # spawn block pos
    w.write_bool(True)  # achievements disabled
    w.write_varint32(0)  # editor world type
    w.write_bool(False)
    w.write_bool(False)  # createdInEditor, exportedFromEditor
    w.write_varint32(6000)  # time
    w.write_varint32(0)  # edu edition offer
    w.write_bool(False)  # edu features
    w.write_string("")  # edu product uuid
    w.write_float(0.0)
    w.write_float(0.0)  # rain, lightning
    w.write_bool(False)  # confirmed platform locked content
    w.write_bool(True)  # isMultiplayerGame
    w.write_bool(True)  # LAN broadcast
    w.write_varint32(4)
    w.write_varint32(4)  # xbox / platform broadcast mode
    w.write_bool(True)  # commands enabled
    w.write_bool(True)  # texture packs required (PocketMine's LevelSettings default)
    # PocketMine-MP 5.24 sends only naturalregeneration here. Keep the rule set minimal:
    # unknown extra rules may be consumed by the client's Gameface menu code.
    # Format: count, then name, isPlayerModifiable, typeId(BOOL=1), value.
    w.write_varuint32(1)
    w.write_string("naturalregeneration").write_bool(False).write_varuint32(1).write_bool(False)
    w.write_u32_le(0)
    w.write_bool(False)  # experiments (count, previouslyToggled)
    w.write_bool(False)
    w.write_bool(False)  # bonus chest, start with map
    w.write_varint32(1)  # default player permission (member)
    w.write_i32(4)  # server chunk tick radius
    for _ in range(4):
        w.write_bool(False)  # locked BP, locked RP, from locked template, msa gamertags only
    for _ in range(2):
        w.write_bool(False)  # from world template, template option locked
    w.write_bool(False)  # only spawn v1 villagers
    w.write_bool(False)
    w.write_bool(False)  # disabling personas, disabling custom skins
    w.write_bool(False)  # mute emote announcements
    w.write_string(config.GAME_VERSION)  # vanilla version
    w.write_i32(0)
    w.write_i32(0)  # limited world width/length
    w.write_bool(True)  # new nether
    w.write_string("")
    w.write_string("")  # edu shared uri resource
    w.write_bool(False)  # experimental gameplay override (optional absent)
    w.write_u8(0)  # chat restriction level
    w.write_bool(False)  # disable player interactions
    w.write_string("")
    w.write_string("")
    w.write_string("")  # serverIdentifier, worldIdentifier, scenarioIdentifier (1.21.50)

    # --- rest of StartGame
    w.write_string("")  # level id (PocketMine sends an empty string here)
    w.write_string(config.SERVER_TITLE)  # world name
    w.write_string("")  # premium world template id
    w.write_bool(False)  # is trial
    w.write_varint32(1)
    w.write_varint32(0)
    w.write_bool(True)  # PlayerMovementSettings: SERVER_AUTHORITATIVE_V2 = 1, rewindHistorySize = 0, serverAuthoritativeBlockBreaking = true
    w.b += struct.pack("<q", 0)  # current tick
    w.write_varint32(0)  # enchantment seed
    w.write_varuint32(0)  # block palette (empty, client uses built-in)
    w.write_varuint32(len(ITEM_TABLE))  # item type dictionary
    for name, rid, cb in ITEM_TABLE:
        w.write_string(name)
        w.write_i16(rid)
        w.write_bool(cb)
    w.write_string("")  # multiplayer correlation id
    w.write_bool(True)  # new inventory system
    w.write_string("pywer-v0.9.1dev")  # server software version
    w.write_bytes(EMPTY_NBT)  # player actor properties
    w.b += struct.pack("<Q", 0)  # block palette checksum
    w.write_uuid(uuid.UUID(int=0))  # world template id
    w.write_bool(False)  # client side chunk generation
    w.write_bool(config.USE_BLOCK_HASHES)  # block network ids are hashes (false -> canonical indices)
    w.write_bool(False)  # network permissions: disableClientSounds (false = client sounds on)
    return w.get()
