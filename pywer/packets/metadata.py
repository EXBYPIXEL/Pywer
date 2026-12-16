# ---------------------------------------------------------------- entity network metadata (SetActorData)
"""Entity network metadata encoder and SetActorDataPacket builder."""

from ..util.serializer import ByteWriter
from ..protocol.flags import (
    MF_NAMETAG,
    MF_ALWAYS_NAMETAG,
    MF_CAN_CLIMB,
    MF_BREATHING,
    MF_COLLISION,
    MF_GRAVITY,
    MF_SNEAKING,
    MF_SPRINTING,
    MF_GLIDING,
    MF_SWIMMING,
    MF_CRAWLING,
)
from ..player.movement import player_size


def entity_metadata_empty():
    return b"\x00"


def entity_flags(p):
    """FLAGS (key 0) + FLAGS2 (key 92) of a player, as Entity/Living::syncNetworkData sets them."""
    lo = 0
    hi = 0
    flag_defs = (
        (MF_NAMETAG, True),
        (MF_CAN_CLIMB, True),
        (MF_ALWAYS_NAMETAG, False),
        (MF_BREATHING, True),
        (MF_COLLISION, True),
        (MF_GRAVITY, True),
        (MF_SNEAKING, p.sneaking),
        (MF_SPRINTING, p.sprinting),
        (MF_GLIDING, p.gliding),
        (MF_SWIMMING, p.swimming),
        (MF_CRAWLING, p.crawling),
    )
    for bit, on in flag_defs:
        if on:
            if bit >= 64:
                hi |= 1 << (bit - 64)
            else:
                lo |= 1 << bit
    return lo, hi


def entity_metadata(p):
    """[(key, type, value)] - the exact player key/type/value set PocketMine sends.

    PocketMine's current metadata IDs include player flags at 26, death position at 127,
    death dimension at 128, death state at 129, and visible effects at 131. Keep the
    player-specific fields at their protocol IDs; assigning bed position to 127 gives the
    client a valid-looking but semantically wrong value. Types: 0 byte, 1 short, 2 int,
    3 float, 4 string, 6 block position, 7 long.
    """
    lo, hi = entity_flags(p)
    w, h = player_size(p)
    md = [
        (0, 7, lo),           # FLAGS
        (3, 0, 0),            # COLOR
        (4, 4, p.name),       # NAMETAG
        (5, 7, -1),           # OWNER_EID
        (6, 7, 0),            # TARGET_EID
        (7, 1, int(getattr(p, "air", 300))),  # AIR (drives the drown bubble bar)
        (28, 6, (0, 0, 0)),   # PLAYER_BED_POSITION
        (37, 7, -1),          # LEAD_HOLDER_EID
        (38, 3, 1.0),         # SCALE
        (42, 1, 300),         # MAX_AIR
        (53, 3, w),           # BOUNDING_BOX_WIDTH
        (54, 3, h),           # BOUNDING_BOX_HEIGHT
        (81, 0, 1),           # ALWAYS_SHOW_NAMETAG
        (84, 4, ""),          # SCORE_TAG
        (127, 6, (0, 0, 0)),  # PLAYER_DEATH_POSITION
        (128, 2, 0),          # PLAYER_DEATH_DIMENSION
        (129, 0, 0),          # PLAYER_HAS_DIED
        (131, 7, 0),          # VISIBLE_MOB_EFFECTS
    ]
    if hi:
        md.append((92, 7, hi))  # FLAGS2
    return sorted(md, key=lambda e: e[0])


def write_metadata(w, md):
    w.write_varuint32(len(md))
    for key, typ, val in md:
        w.write_varuint32(key).write_varuint32(typ)
        if typ == 0:
            w.write_u8(int(val) & 0xFF)
        elif typ == 1:
            w.write_i16(int(val))
        elif typ == 2:
            w.write_varint32(int(val))
        elif typ == 3:
            w.write_float(float(val))
        elif typ == 4:
            w.write_string(str(val))
        elif typ == 6:
            w.write_varint32(int(val[0]))
            w.write_varuint32(int(val[1]) & 0xFFFFFFFF)
            w.write_varint32(int(val[2]))
        elif typ == 7:
            w.write_varint64(int(val))
    return w


def build_set_actor_data(p):
    w = ByteWriter()
    w.write_varuint64(p.rid)
    write_metadata(w, entity_metadata(p))
    w.write_varuint32(0).write_varuint32(0)  # synced properties (int, float)
    w.write_varuint64(0)  # tick
    return w.get()
