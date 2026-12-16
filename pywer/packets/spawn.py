# ---------------------------------------------------------------- AddPlayerPacket
"""AddPlayerPacket builder for spawning player actors in Bedrock clients."""

from .. import config
from ..util.serializer import ByteWriter, write_vec3
from .metadata import entity_metadata, write_metadata
from .abilities import build_abilities_payload


def build_add_player(p):
    w = ByteWriter()
    w.write_uuid(p.uuid)
    w.write_string(p.name)
    w.write_varuint64(p.rid)
    w.write_string("")
    # AddPlayerPacket carries the *feet* position, not eye position
    write_vec3(w, p.feet())
    write_vec3(w, (0.0, 0.0, 0.0))
    w.write_float(p.pitch)
    w.write_float(p.yaw)
    w.write_float(p.head_yaw)
    w.write_varint32(0)  # held item: air
    gamemode = getattr(p, "gamemode", config.GAMEMODE)
    if gamemode not in config.VALID_GAMEMODES:
        gamemode = 0
    w.write_varint32(gamemode)
    write_metadata(w, entity_metadata(p))  # flags, scale, bounding box
    w.write_varuint32(0)
    w.write_varuint32(0)  # synced properties (int, float)
    # abilities (UpdateAbilitiesPacket payload) - the *other* players see this player's
    # gamemode and flight state, so both come from the session, never from the config
    # default, or a restored creative player is rendered as survival by everyone else.
    w.write_bytes(
        build_abilities_payload(
            p.rid,
            gamemode=gamemode,
            flying=getattr(p, "flying", False),
            allow_flight=getattr(p, "allow_flight", None),
        )
    )
    w.write_varuint32(0)  # entity links
    # PocketMine deliberately omits device identifiers and reports UNKNOWN here.
    # Besides avoiding disclosure, this keeps the client-facing player data stable:
    # the pause menu may use the platform value when building player UI elements.
    w.write_string("")
    w.write_i32(-1)  # DeviceOS::UNKNOWN
    return w.get()

SET_SPAWN_TYPE_PLAYER = 0
SET_SPAWN_TYPE_WORLD = 1
_INT32_MIN = -2147483648


def build_set_spawn_position(spawn_type, position, dimension=0, causing_position=None):
    """SetSpawnPositionPacket (id 43).

    Tells the client where the world/player spawn is. PocketMine sends this right after
    spawn (``NetworkSession::syncWorldSpawnPoint``); without it the client's spawn point
    is unset and UIs that read it (the pause menu / respawn) fail.
    """
    import math

    w = ByteWriter()
    w.write_varint32(int(spawn_type))
    w.write_varint32(int(math.floor(position[0])))
    w.write_varuint32(int(math.floor(position[1])) & 0xFFFFFFFF)
    w.write_varint32(int(math.floor(position[2])))
    w.write_varint32(int(dimension))
    cp = causing_position if causing_position is not None else (_INT32_MIN, _INT32_MIN, _INT32_MIN)
    w.write_varint32(int(cp[0]))
    w.write_varuint32(int(cp[1]) & 0xFFFFFFFF)
    w.write_varint32(int(cp[2]))
    return w.get()
