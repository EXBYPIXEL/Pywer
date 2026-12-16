"""Round-trip tests for InventoryTransactionPacket decoding.

These lock in the PocketMine 766 layout: the standalone UseItemTransactionData reads the
inventory action list *before* its fields (TransactionData::decodeTransaction), and the
PlayerAuthInput ItemInteractionData is *only* the request id, changed slots and actions.
"""

import unittest

from pywer.protocol.item_stack import build_item_stack_descriptor
from pywer.protocol.transaction import (
    ACTION_ATTACK,
    parse_inventory_transaction,
    read_item_interaction_data,
    TX_NORMAL,
    TX_USE_ITEM,
    TX_USE_ITEM_ON_ENTITY,
)
from pywer.util.serializer import ByteReader, ByteWriter


def inventory_action(source, slot, old, new, window=0):
    w = ByteWriter()
    w.write_varuint32(source)
    if source in (0, 99999):
        w.write_varint32(window)
    elif source == 2:
        w.write_varuint32(0)
    w.write_varuint32(slot)
    w.write_bytes(old)
    w.write_bytes(new)
    return w.get()


def use_item_body(action, pos, face=1, hotbar=2, actions=(), request_id=0):
    w = ByteWriter()
    w.write_varint32(request_id)
    w.write_varuint32(TX_USE_ITEM)
    w.write_varuint32(len(actions))
    for a in actions:
        w.write_bytes(a)
    w.write_varuint32(action)  # actionType (unsigned for 766)
    w.write_varuint32(0)  # triggerType
    w.write_varint32(pos[0]).write_varuint32(pos[1] & 0xFFFFFFFF).write_varint32(pos[2])
    w.write_varint32(face)
    w.write_varint32(hotbar)
    w.write_bytes(build_item_stack_descriptor(3, 1, 0))  # dirt in hand
    for _ in range(3):  # player position
        w.write_float(0.0)
    for _ in range(3):  # click position
        w.write_float(0.0)
    w.write_varuint32(0)  # blockRuntimeId
    w.write_varuint32(0)  # prediction
    return w.get()


class TestUseItemTransaction(unittest.TestCase):
    def test_click_block_position_is_read(self):
        dirt = build_item_stack_descriptor(3, 7, 0)
        dirt6 = build_item_stack_descriptor(3, 6, 0)
        acts = [inventory_action(0, 0, dirt, dirt6)]
        body = use_item_body(0, (5, 70, -3), face=1, hotbar=2, actions=acts)

        [(tx_type, tx)] = parse_inventory_transaction(body)

        self.assertEqual(tx_type, TX_USE_ITEM)
        self.assertEqual(tx["action"], 0)  # CLICK_BLOCK
        self.assertEqual(tx["pos"], (5, 70, -3))
        self.assertEqual(tx["face"], 1)
        self.assertEqual(tx["hotbar"], 2)
        self.assertEqual(len(tx["actions"]), 1)

    def test_position_is_read_without_actions(self):
        body = use_item_body(0, (10, 64, 10))
        [(_, tx)] = parse_inventory_transaction(body)
        self.assertEqual(tx["pos"], (10, 64, 10))

    def test_negative_y_is_sign_extended(self):
        body = use_item_body(1, (5, -4, 5))  # CLICK_AIR
        [(_, tx)] = parse_inventory_transaction(body)
        self.assertEqual(tx["pos"], (5, -4, 5))
        self.assertEqual(tx["action"], 1)


class TestEntityAttackTransaction(unittest.TestCase):
    def test_attack_action_is_unsigned(self):
        w = ByteWriter()
        w.write_varint32(0)  # requestId
        w.write_varuint32(TX_USE_ITEM_ON_ENTITY)
        w.write_varuint32(0)  # actions count
        w.write_varuint64(42)  # target runtime id
        w.write_varuint32(ACTION_ATTACK)  # actionType unsigned
        w.write_varint32(0)  # hotbar
        w.write_bytes(build_item_stack_descriptor(0, 0, 0))
        for _ in range(3):
            w.write_float(0.0)
        for _ in range(3):
            w.write_float(0.0)

        [(tx_type, tx)] = parse_inventory_transaction(w.get())
        self.assertEqual(tx_type, TX_USE_ITEM_ON_ENTITY)
        self.assertEqual(tx["action"], ACTION_ATTACK)
        self.assertEqual(tx["target_rid"], 42)


class TestItemInteractionData(unittest.TestCase):
    def test_reads_only_request_id_and_actions(self):
        w = ByteWriter()
        w.write_varint32(0)  # requestId
        w.write_varuint32(0)  # actions count
        data = w.get()

        r = ByteReader(data)
        parsed = read_item_interaction_data(r)
        self.assertEqual(parsed, {"request_id": 0, "actions": []})
        self.assertEqual(r.left(), 0)  # consumed exactly the payload

    def test_changed_slots_then_actions(self):
        w = ByteWriter()
        w.write_varint32(7)  # requestId != 0
        w.write_varuint32(1)  # one changed-slots entry
        w.write_u8(29).write_varuint32(1).write_u8(0)
        w.write_varuint32(0)  # actions count
        r = ByteReader(w.get())
        parsed = read_item_interaction_data(r)
        self.assertEqual(parsed["request_id"], 7)
        self.assertEqual(r.left(), 0)


class TestNormalTransaction(unittest.TestCase):
    def test_normal_actions(self):
        w = ByteWriter()
        w.write_varint32(0)  # requestId
        w.write_varuint32(TX_NORMAL)
        dirt = build_item_stack_descriptor(3, 7, 0)
        w.write_varuint32(1)  # actions count
        w.write_bytes(inventory_action(0, 0, dirt, build_item_stack_descriptor(0, 0, 0)))
        [(tx_type, tx)] = parse_inventory_transaction(w.get())
        self.assertEqual(tx_type, TX_NORMAL)
        self.assertEqual(len(tx["actions"]), 1)


if __name__ == "__main__":
    unittest.main()
