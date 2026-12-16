# ---------------------------------------------------------------- death / respawn packets
"""RespawnPacket (45) and DeathInfoPacket (189) builders for the death screen."""

from ..util.serializer import ByteWriter, write_vec3

RESPAWN_SEARCHING_FOR_SPAWN = 0
RESPAWN_READY_TO_SPAWN = 1
RESPAWN_CLIENT_READY_TO_SPAWN = 2


def build_respawn(state, position, rid):
    w = ByteWriter()
    write_vec3(w, position)
    w.write_u8(state)
    w.write_varuint64(rid)
    return w.get()


def build_death_info(message_key, parameters=()):
    w = ByteWriter()
    w.write_string(message_key)
    w.write_varuint32(len(parameters))
    for p in parameters:
        w.write_string(p)
    return w.get()