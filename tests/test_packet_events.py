"""Tests for the PocketMine-style packet events and player login lifecycle events.

Covers the packet receive/send hooks that were previously missing entirely, plus
``PlayerPreLoginEvent`` / ``PlayerLoginEvent`` which are the veto points PocketMine
exposes during login.
"""

import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from pywer.event import (
    DataPacketDecodeEvent,
    DataPacketReceiveEvent,
    DataPacketSendEvent,
    PlayerLoginEvent,
    PlayerMoveEvent,
    PlayerPreLoginEvent,
)
from pywer.event import manager as events
from pywer.player.session import Session
from pywer.protocol.packet_ids import PID_PLAYER_ACTION
from pywer.server.server import Server


class PacketEventCase(unittest.TestCase):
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
        # send_packet is stubbed so handlers do not need a live socket; send_packets
        # stays real so the DataPacketSendEvent path is exercised.
        sess.send_packet = MagicMock()
        sess.spawned = True
        sess.state = "SPAWNED"
        sess.handle_player_action = MagicMock()
        return sess


class TestDataPacketReceiveEvent(PacketEventCase):
    def test_fires_for_inbound_packets(self):
        sess = self.make_session()
        seen = self.watch(DataPacketReceiveEvent)

        sess.on_packet(PID_PLAYER_ACTION, b"")

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].packet_id, PID_PLAYER_ACTION)
        self.assertIs(seen[0].session, sess)

    def test_cancelling_drops_the_packet_before_handling(self):
        sess = self.make_session()
        self.watch(DataPacketReceiveEvent, cancel=True)

        sess.on_packet(PID_PLAYER_ACTION, b"")

        sess.handle_player_action.assert_not_called()

    def test_uncancelled_packet_reaches_its_handler(self):
        sess = self.make_session()
        self.watch(DataPacketReceiveEvent)

        sess.on_packet(PID_PLAYER_ACTION, b"")

        sess.handle_player_action.assert_called_once()


class TestDataPacketSendEvent(PacketEventCase):
    def test_fires_when_packets_are_sent(self):
        sess = self.make_session()
        seen = self.watch(DataPacketSendEvent)

        sess.send_packets([b"\x00"])

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].packets, [b"\x00"])
        self.assertIs(seen[0].session, sess)
        sess.srv.send.assert_called()

    def test_cancelling_drops_the_whole_batch(self):
        sess = self.make_session()
        self.watch(DataPacketSendEvent, cancel=True)

        sess.send_packets([b"\x00"])

        sess.srv.send.assert_not_called()

    def test_set_packets_rewrites_the_batch(self):
        sess = self.make_session()

        def rewrite(ev):
            ev.set_packets([b"\xff\xff"])

        events.subscribe(DataPacketSendEvent, rewrite, plugin=self._plugin)
        sess.send_packets([b"\x00"])

        # The rewritten batch is what reached the transport.
        sent = sess.srv.send.call_args[0][0]
        self.assertIn(b"\xff\xff", sent)


class TestPlayerMoveEvent(PacketEventCase):
    def _moving_session(self):
        sess = self.make_session()
        sess.srv.broadcast = MagicMock()
        sess.revert_movement = MagicMock()
        sess.teleport = MagicMock()
        sess.last_loc = (0.0, 0.0, 0.0, 0.0, 0.0)
        sess._set_feet((1.0, 65.0, 2.0))
        return sess

    def test_fires_when_the_player_moves(self):
        sess = self._moving_session()
        seen = self.watch(PlayerMoveEvent)

        sess.process_movement(time.time())

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].from_pos, (0.0, 0.0, 0.0))
        self.assertEqual(seen[0].to_pos, (1.0, 65.0, 2.0))
        sess.srv.broadcast.assert_called()

    def test_cancelling_reverts_the_player(self):
        sess = self._moving_session()
        self.watch(PlayerMoveEvent, cancel=True)

        sess.process_movement(time.time())

        sess.revert_movement.assert_called_once_with((0.0, 0.0, 0.0))
        sess.srv.broadcast.assert_not_called()

    def test_redirecting_teleports_instead_of_broadcasting(self):
        sess = self._moving_session()

        def redirect(ev):
            ev.to_pos = (5.0, 70.0, 5.0)

        events.subscribe(PlayerMoveEvent, redirect, plugin=self._plugin)
        sess.process_movement(time.time())

        sess.teleport.assert_called_once_with(5.0, 70.0, 5.0)
        sess.srv.broadcast.assert_not_called()


class TestPacketDispatchRegistry(PacketEventCase):
    def test_known_packet_routes_to_its_handler(self):
        sess = self.make_session()

        sess.on_packet(PID_PLAYER_ACTION, b"")

        sess.handle_player_action.assert_called_once()

    def test_unknown_packet_fires_decode_event_and_is_dropped(self):
        sess = self.make_session()
        seen = self.watch(DataPacketDecodeEvent)

        sess.on_packet(999, b"payload")

        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].packet_id, 999)

    def test_receive_event_can_drop_before_any_handler_runs(self):
        sess = self.make_session()
        self.watch(DataPacketReceiveEvent, cancel=True)

        sess.on_packet(PID_PLAYER_ACTION, b"")

        sess.handle_player_action.assert_not_called()


class TestPlayerPreLoginEvent(unittest.TestCase):
    def test_defaults_to_allowed(self):
        ev = PlayerPreLoginEvent(None, "Bob")
        self.assertTrue(ev.is_allowed)
        self.assertIsNone(ev.kick_message)

    def test_cancel_denies_login(self):
        ev = PlayerPreLoginEvent(None, "Bob")
        ev.cancel()
        self.assertFalse(ev.is_allowed)

    def test_kick_message_denies_login(self):
        ev = PlayerPreLoginEvent(None, "Bob", kick_message="You are banned")
        self.assertFalse(ev.is_allowed)
        self.assertEqual(ev.kick_message, "You are banned")


class TestPlayerLoginEvent(PacketEventCase):
    def test_cancelled_login_disconnects_and_skips_join(self):
        self.watch(PlayerLoginEvent, cancel=True)
        player = MagicMock()
        player.name = "Bob"
        server = SimpleNamespace(
            playing=lambda exclude=None: [], broadcast=lambda pkts: None
        )

        Server.on_join(server, player)

        player.disconnect.assert_called_once()
        player.send_packets.assert_not_called()


if __name__ == "__main__":
    unittest.main()
