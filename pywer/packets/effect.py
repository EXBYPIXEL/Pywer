# ---------------------------------------------------------------- status effects (MobEffect)
"""MobEffect packet builder for protocol 766."""

from ..util.serializer import ByteWriter

EFFECT_ADD = 1
EFFECT_MODIFY = 2
EFFECT_REMOVE = 3


def build_mob_effect(rid, event_id, effect_id, amplifier, particles, duration, tick=0):
    w = ByteWriter()
    w.write_varuint64(rid)
    w.write_u8(event_id)
    w.write_varint32(effect_id)
    w.write_varint32(amplifier)
    w.write_bool(particles)
    w.write_varint32(duration)
    w.write_varuint64(tick)
    return w.get()