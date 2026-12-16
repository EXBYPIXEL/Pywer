"""Tests for the PocketMine-parity block break/place flow and new packet handlers."""

import time
import unittest
from unittest.mock import MagicMock, patch

from pywer.event import PlayerCommandPreprocessEvent, PlayerInteractEvent
from pywer.event import manager as events
from pywer.player.session import Session
from pywer.protocol.flags import BA_ABORT_BREAK, BA_START_BREAK
from pywer.protocol.packet_ids import PID_LEVEL_SOUND_EVENT
from pywer.protocol.transaction import ACTION_CLICK_BLOCK
from pywer.util.serializer import ByteReader, ByteWriter


class BreakFlowCase(unittest.TestCase):
    def setUp(self):
        self._plugin = object()

    def tearDown(self):
        events.unregister_by_plugin(self._plugin)

    def watch(self, cls, cancel=False):
        seen = []

        def handler(ev):
            seen.append(ev)
            if cancel:
                ev.cancel()

        events.subscribe(cls, handler, plugin=self._plugin)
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
        sess.send_packets = MagicMock()
        sess.handle_movement = MagicMock()
        sess.stream_chunks = MagicMock()
        sess.sync_inventory = MagicMock()
        sess.broadcast_arm_swing = MagicMock()
        return sess


class TestAttackBlock(BreakFlowCase):
    def test_attack_block_fires_left_click_interact_event(self):
        sess = self.make_session()
        sess.start_break = MagicMock(return_value=True)
        sess._block_reach_ok = MagicMock(return_value=True)
        seen = self.watch(PlayerInteractEvent)

        with patch("pywer.player.session.get_block", return_value="stone"):
            self.assertTrue(sess.attack_block((10, 64, 10), 1))

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].action, ACTION_CLICK_BLOCK)
        self.assertEqual(seen[0].block_pos, (10, 64, 10))
        sess.broadcast_arm_swing.assert_called_once()
        sess.start_break.assert_called_once_with((10, 64, 10), 1)

    def test_cancelled_left_click_never_starts_a_break(self):
        sess = self.make_session()
        sess.start_break = MagicMock(return_value=True)
        sess._block_reach_ok = MagicMock(return_value=True)
        self.watch(PlayerInteractEvent, cancel=True)

        with patch("pywer.player.session.get_block", return_value="stone"):
            self.assertFalse(sess.attack_block((10, 64, 10), 1))

        sess.start_break.assert_not_called()


class TestPlacementBlockSource(BreakFlowCase):
    def test_placement_uses_the_held_item_not_the_clicked_block(self):
        # Holding oak_log while clicking stone must place oak_log, not stone.
        sess = self.make_session()
        sess.inventory[sess.selected_slot] = (17, 5, 0)  # oak_log
        tx = {"block_runtime_id": 2403, "item": {"id": 17, "block_runtime": 0}}

        key, source = sess._held_block_key(tx)

        self.assertEqual(key, "oak_log")
        self.assertEqual(source, "hand")

    def test_finish_break_uses_level_sound_event(self):
        # PocketMine plays block break via LevelSoundEvent, not a PlaySoundPacket.
        sess = self.make_session()
        sess._block_reach_ok = MagicMock(return_value=True)
        sess._break_duration = MagicMock(return_value=0.5)
        sess.srv.break_block = MagicMock(return_value=True)

        with patch("pywer.player.session.get_block", return_value="stone"):
            sess.finish_break((10, 64, 10))

        pids = []
        for call in sess.srv.broadcast.call_args_list:
            for pkt in call[0][0]:
                pids.append(ByteReader(pkt).read_varuint32() & 0x3FF)
        self.assertIn(PID_LEVEL_SOUND_EVENT, pids)


class TestTurnAwayStopsBreak(BreakFlowCase):
    def test_abort_break_clears_the_target(self):
        sess = self.make_session()
        sess.break_target = (10, 64, 10)
        sess.break_started = sess.break_last = sess.break_input = time.time()

        sess.player_action_from_data(BA_ABORT_BREAK, (10, 64, 10), 1)

        self.assertIsNone(sess.break_target)

    def test_tick_break_does_not_cancel_on_fresh_generic_input(self):
        # The old watchdog counted every PlayerAuthInput, so a break never stopped when the
        # player simply looked away (they kept sending movement). The timeout must not depend
        # on generic input at all.
        sess = self.make_session()
        sess._block_reach_ok = MagicMock(return_value=True)
        sess.break_target = (10, 64, 10)
        sess.break_started = time.time() - 3
        sess.break_last = time.time() - 0.05
        sess.break_input = time.time() - 5  # last break action was ages ago
        sess.last_input_at = time.time()  # but generic input is fresh
        sess.break_progress = 0.1

        with patch("pywer.player.session.get_block", return_value="stone"):
            sess.tick_break(time.time())

        self.assertEqual(sess.break_target, (10, 64, 10))


class TestCommandRequest(BreakFlowCase):
    def _body(self, command):
        return ByteWriter().write_string(command).get()

    def test_command_request_dispatches_a_command(self):
        sess = self.make_session()
        seen = self.watch(PlayerCommandPreprocessEvent)

        sess._handle_command_request(self._body("/ping hello"))

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].command, "/ping hello")
        sess.srv.command.assert_called_once_with(sess, "ping hello")

    def test_cancelled_command_request_is_not_dispatched(self):
        sess = self.make_session()
        self.watch(PlayerCommandPreprocessEvent, cancel=True)

        sess._handle_command_request(self._body("/ping"))

        sess.srv.command.assert_not_called()

    def test_empty_command_is_ignored(self):
        sess = self.make_session()
        sess._handle_command_request(self._body("/"))
        sess.srv.command.assert_not_called()


class TestExtraPacketHandlers(BreakFlowCase):
    def test_animate_is_dropped_without_error(self):
        sess = self.make_session()
        sess._handle_animate(b"\x01\x02\x03")

    def test_set_player_game_type_is_ignored(self):
        sess = self.make_session()
        sess.gamemode = 0
        sess._handle_set_player_game_type(ByteWriter().write_varint32(1).get())
        self.assertEqual(sess.gamemode, 0)


if __name__ == "__main__":
    unittest.main()


class TestItemPickupSound(BreakFlowCase):
    def test_take_item_actor_wire_order(self):
        # TakeItemActor carries the item actor runtime id first, then the taker.
        from pywer.packets.item_actor import build_take_item_actor

        r = ByteReader(build_take_item_actor(taker_rid=100, item_rid=7))
        self.assertEqual(r.read_varuint64(), 7)
        self.assertEqual(r.read_varuint64(), 100)
