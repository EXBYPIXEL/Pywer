"""Server lifecycle, packet, and plugin management event classes."""

from typing import Any, List
from .base import Event, Cancellable
from ..protocol.names import packet_name


class ServerEvent(Event):
    """Base class for server-wide lifecycle events."""

    def __init__(self, server: Any) -> None:
        super().__init__()
        self.server = server


class PacketEvent(ServerEvent):
    """Base class for events concerning a single network session's packets.

    Mirrors PocketMine's ``pocketmine\\event\\server`` packet events. Pywer routes
    raw encoded packets (rather than decoded packet objects), so the events expose
    the packet id, its protocol name, and the undecoded payload.
    """

    def __init__(self, server: Any, session: Any = None) -> None:
        super().__init__(server)
        self.session = session

    def _set_packet(self, packet_id: int, payload: bytes = b"") -> None:
        self.packet_id = int(packet_id)
        self.packet_name = packet_name(self.packet_id)
        self.payload = payload


class DataPacketReceiveEvent(Cancellable, PacketEvent):
    """Called for every serverbound packet before it is handled.

    Cancelling this event drops the packet entirely, matching PocketMine's
    ``DataPacketReceiveEvent`` - it is the hook anti-cheat and packet-logging
    plugins use to inspect or veto traffic.
    """

    def __init__(self, server: Any, session: Any, packet_id: int, payload: bytes = b"") -> None:
        super().__init__(server, session)
        self._set_packet(packet_id, payload)


class DataPacketSendEvent(Cancellable, PacketEvent):
    """Called when packets are about to be sent to a session.

    Cancelling the event drops the whole batch. ``set_packets`` replaces the
    outgoing packets (raw, id-prefixed bytes), matching PocketMine's ability to
    rewrite a ``DataPacketSendEvent``.
    """

    def __init__(self, server: Any, session: Any, packets: List[bytes]) -> None:
        super().__init__(server, session)
        self.packets = list(packets)

    def set_packets(self, packets: List[bytes]) -> None:
        self.packets = list(packets)


class DataPacketDecodeEvent(Cancellable, PacketEvent):
    """Called before a packet the session's handler would discard is decoded.

    Cancelling this event keeps the default behaviour (discard); un-cancelling it
    lets a plugin force a normally-ignored packet through, as in PocketMine.
    """

    def __init__(self, server: Any, session: Any, packet_id: int, payload: bytes = b"") -> None:
        super().__init__(server, session)
        self._set_packet(packet_id, payload)


class ServerLoadEvent(ServerEvent):
    """Fired when the server has finished world loading and network initialization."""

    pass


class ServerStopEvent(ServerEvent):
    """Fired when the server is beginning its shutdown process."""

    pass


class PluginEvent(Event):
    """Base class for events concerning plugin activation/deactivation."""

    def __init__(self, plugin: Any) -> None:
        super().__init__()
        self.plugin = plugin


class PluginEnableEvent(PluginEvent):
    """Fired when a plugin has been successfully enabled."""

    pass


class PluginDisableEvent(PluginEvent):
    """Fired when a plugin has been disabled."""

    pass
