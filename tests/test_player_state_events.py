"""Tests for the player-state and inventory events added for PocketMine parity.

Covers toggle/jump/miss-swing/item-held dispatch in ``handle_auth_input`` and the
container open/close and inventory-transaction/craft veto points.
"""

import unittest
from unittest.mock import MagicMock

from pywer.event import (
    CraftItemEvent,
    InventoryCloseEvent,
    InventoryOpenEvent,
    InventoryTransactionEvent,
    PlayerItemHeldEvent,
    PlayerJumpEvent,
    PlayerMissSwingEvent,
    PlayerToggleFlightEvent,
    PlayerToggleSneakEvent,
    PlayerToggleSprintEvent,
)
from pywer.event import manager as events
from pywer.player.inventory_manager import (
    ACTION_CREATE_OUTPUT,
    ACTION_MINE_BLOCK,
    InventoryError,
)
from pywer.player.session import Session
from pywer.protocol.flags import F_MISSED_SWING, F_START_FLYING, F_START_JUMPING
from pywer.util.serializer import ByteWriter


def auth_input_body(flags, pos=(0.0, 65.62, 0.0)):
    """PlayerAuthInputPacket with no optional tails (no item interaction, no block actions)."""
    w = ByteWriter()
    w.write_float(0.0)  # pitch
    w.write_float(0.0)  # yaw
    w.write_float(pos[0]).write_float(pos[1]).write_float(pos[2])
    w.write_float(0.0)  # move_x
    w.write_float(0.0)  # move_z
    w.write_float(0.0)  # head_yaw
    w.write_varuint64(flags)
    w.write_varuint32(0)  # input mode
    w.write_varuint32(0)  # play mode
    w.write_varuint32(0)  # interaction mode
    w.write_float(0.0).write_float(0.0)  # interact rot
    w.write_varuint64(1)  # tick
    w.write_float(0.0).write_float(0.0).write_float(0.0)  # delta
    return w.get()


class StateEventCase(unittest.TestCase):
    def setUp(self):
        self._plugin = object()

    def tearDown(self):
        events.unregister_by_plugin(self._plugin)

    def watch(self, cls, cancel=False, handle_cancelled=False):
        seen = []

        def handler(ev):
            seen.append(ev)
            if cancel:
                ev.cancel()

        events.subscribe(
            cls, handler, handle_cancelled=handle_cancelled, plugin=self._plugin
        )
        return seen

    def make_session(self):
        srv = MagicMock()
        srv.next_rid = 1
        srv.next_window_id.return_value = 5
        srv.container_id.return_value = 5
        srv.key = (MagicMock(), MagicMock())
        srv.chests = {}
        srv.playing.return_value = []
        sess = Session(srv, ("127.0.0.1", 19132), 1400, 100)
        sess.spawned = True
        sess.send_packet = MagicMock()
        sess.handle_movement = MagicMock()
        sess.stream_chunks = MagicMock()
        sess.send_data = MagicMock()
        sess.sync_abilities = MagicMock()
        sess.broadcast_arm_swing = MagicMock()
        sess.sync_selected_hotbar = MagicMock()
        return sess


class TestToggleEvents(StateEventCase):
    def test_sneak_fires_and_can_be_cancelled(self):
        sess = self.make_session()
        seen = self.watch(PlayerToggleSneakEvent, cancel=True)

        self.assertFalse(sess.toggle_sneak(True))

        self.assertEqual(len(seen), 1)
        self.assertTrue(seen[0].is_sneaking)
        self.assertFalse(sess.sneaking)

    def test_sneak_applies_when_allowed(self):
        sess = self.make_session()
        self.watch(PlayerToggleSneakEvent)

        self.assertTrue(sess.toggle_sneak(True))
        self.assertTrue(sess.sneaking)

    def test_sprint_toggle(self):
        sess = self.make_session()
        self.watch(PlayerToggleSprintEvent, cancel=True)
        self.assertFalse(sess.toggle_sprint(True))
        self.assertFalse(sess.sprinting)

    def test_flight_denied_without_permission_is_pre_cancelled(self):
        sess = self.make_session()
        sess.allow_flight = False
        # A default listener is skipped for an already-cancelled event, so observing a
        # refused toggle requires opting into cancelled events.
        seen = self.watch(PlayerToggleFlightEvent, handle_cancelled=True)

        self.assertFalse(sess.toggle_flight(True))
        self.assertFalse(sess.flying)
        # The event is still dispatched so a plugin can observe the refused attempt.
        self.assertTrue(seen[0].is_cancelled)

    def test_flight_allowed_when_permitted(self):
        sess = self.make_session()
        sess.allow_flight = True
        self.watch(PlayerToggleFlightEvent)

        self.assertTrue(sess.toggle_flight(True))
        self.assertTrue(sess.flying)


class TestJumpAndMissSwing(StateEventCase):
    def test_jump_flag_fires_the_event(self):
        sess = self.make_session()
        seen = self.watch(PlayerJumpEvent)

        sess.handle_auth_input(auth_input_body(1 << F_START_JUMPING))

        self.assertEqual(len(seen), 1)
        self.assertEqual(sess.jumps, 1)

    def test_miss_swing_fires_and_broadcasts(self):
        sess = self.make_session()
        self.watch(PlayerMissSwingEvent)

        sess.handle_auth_input(auth_input_body(1 << F_MISSED_SWING))

        sess.broadcast_arm_swing.assert_called_once()

    def test_cancelled_miss_swing_does_not_broadcast(self):
        sess = self.make_session()
        self.watch(PlayerMissSwingEvent, cancel=True)

        sess.handle_auth_input(auth_input_body(1 << F_MISSED_SWING))

        sess.broadcast_arm_swing.assert_not_called()


class TestItemHeld(StateEventCase):
    def test_select_hotbar_fires_the_event(self):
        sess = self.make_session()
        seen = self.watch(PlayerItemHeldEvent)

        self.assertTrue(sess.select_hotbar_slot(3))

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].slot, 3)
        self.assertEqual(sess.selected_slot, 3)
        # PocketMine does not echo MobEquipment on a successful selection.
        sess.sync_selected_hotbar.assert_not_called()

    def test_cancelled_item_held_keeps_the_slot_and_resyncs(self):
        sess = self.make_session()
        self.watch(PlayerItemHeldEvent, cancel=True)

        self.assertFalse(sess.select_hotbar_slot(4))

        self.assertEqual(sess.selected_slot, 0)
        sess.sync_selected_hotbar.assert_called_once()


class TestInventoryOpenClose(StateEventCase):
    def test_chest_open_fires_and_can_be_cancelled(self):
        sess = self.make_session()
        self.watch(InventoryOpenEvent, cancel=True)

        self.assertFalse(sess.open_chest((12, 64, 12)))
        self.assertFalse(sess.open_window)

    def test_chest_open_succeeds_without_a_handler(self):
        sess = self.make_session()
        seen = self.watch(InventoryOpenEvent)

        self.assertTrue(sess.open_chest((12, 64, 12)))
        self.assertTrue(sess.open_window)
        self.assertEqual(len(seen), 1)

    def test_workbench_open_can_be_cancelled(self):
        sess = self.make_session()
        self.watch(InventoryOpenEvent, cancel=True)

        self.assertFalse(sess.open_crafting_table((10, 64, 10)))
        self.assertFalse(sess.open_window)

    def test_close_fires_the_event(self):
        sess = self.make_session()
        sess.open_chest((12, 64, 12))
        seen = self.watch(InventoryCloseEvent)

        sess.close_main_inventory()

        self.assertEqual(len(seen), 1)

    def test_opening_inventory_does_not_mint_new_stack_ids(self):
        # Re-syncing contents on open used to mint fresh stack ids the client never adopted,
        # so every later ItemStackRequest failed its stack-id check.
        sess = self.make_session()
        before = sess.next_stack_id
        sess.open_main_inventory()
        self.assertEqual(sess.next_stack_id, before)


class TestInventoryTransaction(StateEventCase):
    def test_transaction_event_can_reject_the_request(self):
        sess = self.make_session()
        seen = self.watch(InventoryTransactionEvent, cancel=True)

        sess._handle_stack_requests([(7, [(ACTION_MINE_BLOCK,)])])

        self.assertEqual(len(seen), 1)
        # A cancelled transaction is answered with an error response and a resync.
        sess.send_packet.assert_called()


class TestCraftItem(StateEventCase):
    def test_cancelled_craft_denies_the_result(self):
        sess = self.make_session()
        sess.inv_manager._evaluate_crafting = MagicMock(return_value=(1, 1, 0))
        seen = self.watch(CraftItemEvent, cancel=True)

        with self.assertRaises(InventoryError):
            sess.inv_manager.apply_request(1, [(ACTION_CREATE_OUTPUT,)])

        self.assertEqual(len(seen), 1)


if __name__ == "__main__":
    unittest.main()
