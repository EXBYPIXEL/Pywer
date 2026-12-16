# ---------------------------------------------------------------- AddItemActorPacket (dropped items)
"""AddItemActorPacket builder for dropped item entities in world."""

from ..util.serializer import ByteWriter, write_vec3
from ..world.blocks import ITEM_RUNTIME, BLOCK_RUNTIME
from ..protocol.item_stack import build_item_stack_descriptor


def build_add_item_actor(runtime_id, item_key, count, pos, velocity=(0.0, 0.0, 0.0)):
    item_id = ITEM_RUNTIME[item_key]
    block_runtime = BLOCK_RUNTIME.get(item_key, 0)
    w = ByteWriter()
    w.write_varint64(runtime_id)
    w.write_varuint64(runtime_id)
    w.write_bytes(build_item_stack_descriptor(item_id, count, 0, block_runtime))
    write_vec3(w, pos)
    write_vec3(w, velocity)
    w.write_varuint32(0)  # ItemEntity network metadata is empty in this implementation
    w.write_bool(False)
    return w.get()


def build_take_item_actor(taker_rid, item_rid):
    """TakeItemActorPacket - the item entity was collected by a player.

    The client plays the item pickup sound and animates the stack flying to the player
    when it receives this (PocketMine's StandardEntityEventBroadcaster::onItemEntityDestroyed).
    Wire order is item actor runtime id first, then the taker (collector) id.
    """
    w = ByteWriter()
    w.write_varuint64(item_rid)
    w.write_varuint64(taker_rid)
    return w.get()