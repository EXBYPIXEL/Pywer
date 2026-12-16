"""Player-related event classes."""

from typing import Any, Optional, Tuple
from .base import Event, Cancellable


class PlayerEvent(Event):
    """Base class for events initiated by or concerning a player."""

    def __init__(self, player: Any, **kwargs: Any) -> None:
        super().__init__()
        self.player = player
        self.__dict__.update(kwargs)


class PlayerPreLoginEvent(Cancellable, Event):
    """Fired after the login packet is parsed, before the player is created.

    This is where bans, whitelists, and "server full" checks belong. The player is
    not authenticated yet, so any field here can be spoofed. Cancelling the event
    (or leaving ``kick_message`` set) disconnects the client, matching PocketMine's
    ``PlayerPreLoginEvent``.
    """

    def __init__(
        self,
        session: Any,
        name: str,
        uuid: Any = None,
        xuid: str = "",
        kick_message: Optional[str] = None,
    ) -> None:
        super().__init__()
        self.session = session
        self.name = name
        self.uuid = uuid
        self.xuid = xuid
        self.kick_message = kick_message

    @property
    def is_allowed(self) -> bool:
        return not self.is_cancelled and not self.kick_message


class PlayerLoginEvent(Cancellable, PlayerEvent):
    """Fired just before a spawned player is registered into the server.

    Cancelling it disconnects the player with ``kick_message``. Mirrors
    PocketMine's ``PlayerLoginEvent`` (``Server::addOnlinePlayer``).
    """

    def __init__(self, player: Any, kick_message: Optional[str] = None) -> None:
        super().__init__(player)
        self.kick_message = kick_message


class PlayerJoinEvent(PlayerEvent):
    """Fired when a player completes authentication and enters the world."""

    def __init__(self, player: Any, message: Optional[str] = None) -> None:
        super().__init__(player)
        self.message = message


class PlayerQuitEvent(PlayerEvent):
    """Fired when a player disconnects from the server."""

    def __init__(self, player: Any, message: Optional[str] = None) -> None:
        super().__init__(player)
        self.message = message


class PlayerChatEvent(Cancellable, PlayerEvent):
    """Fired when a player sends a public in-game chat message."""

    def __init__(self, player: Any, message: str, chat_format: str = "<%s> %s") -> None:
        super().__init__(player)
        self.message = message
        self.format = chat_format


class PlayerCommandPreprocessEvent(Cancellable, PlayerEvent):
    """Fired before a command string starting with '/' or '!' is executed."""

    def __init__(self, player: Any, message: str) -> None:
        super().__init__(player)
        self.message = message

    @property
    def command(self) -> str:
        return self.message

    @command.setter
    def command(self, val: str) -> None:
        self.message = val


class PlayerMoveEvent(Cancellable, PlayerEvent):
    """Fired when a player moves between positions."""

    def __init__(
        self,
        player: Any,
        from_pos: Tuple[float, float, float],
        to_pos: Tuple[float, float, float],
    ) -> None:
        super().__init__(player)
        self.from_pos = from_pos
        self.to_pos = to_pos


class PlayerToggleSneakEvent(Cancellable, PlayerEvent):
    """Fired when a player toggles sneaking. Cancelling refuses the change."""

    def __init__(
        self, player: Any, is_sneaking: bool, is_sneak_pressed: bool = True
    ) -> None:
        super().__init__(player)
        self.is_sneaking = bool(is_sneaking)
        self.is_sneak_pressed = bool(is_sneak_pressed)


class PlayerToggleSprintEvent(Cancellable, PlayerEvent):
    """Fired when a player toggles sprinting."""

    def __init__(self, player: Any, is_sprinting: bool) -> None:
        super().__init__(player)
        self.is_sprinting = bool(is_sprinting)


class PlayerToggleSwimEvent(Cancellable, PlayerEvent):
    """Fired when a player toggles swimming."""

    def __init__(self, player: Any, is_swimming: bool) -> None:
        super().__init__(player)
        self.is_swimming = bool(is_swimming)


class PlayerToggleGlideEvent(Cancellable, PlayerEvent):
    """Fired when a player toggles gliding (elytra)."""

    def __init__(self, player: Any, is_gliding: bool) -> None:
        super().__init__(player)
        self.is_gliding = bool(is_gliding)


class PlayerToggleFlightEvent(Cancellable, PlayerEvent):
    """Fired when a player toggles flight. Pre-cancelled when flight is not allowed."""

    def __init__(self, player: Any, is_flying: bool) -> None:
        super().__init__(player)
        self.is_flying = bool(is_flying)


class PlayerJumpEvent(PlayerEvent):
    """Fired when a player jumps."""

    def __init__(self, player: Any) -> None:
        super().__init__(player)


class PlayerMissSwingEvent(Cancellable, PlayerEvent):
    """Fired when a player swings their arm without hitting anything."""

    def __init__(self, player: Any) -> None:
        super().__init__(player)


class PlayerItemHeldEvent(Cancellable, PlayerEvent):
    """Fired when a player switches their selected hotbar slot."""

    def __init__(self, player: Any, item: Any, hotbar_slot: int) -> None:
        super().__init__(player)
        self.item = item
        self.hotbar_slot = int(hotbar_slot)

    @property
    def slot(self) -> int:
        return self.hotbar_slot


class PlayerInteractEvent(Cancellable, PlayerEvent):
    """Fired when a player clicks a block or uses an item in air."""

    def __init__(
        self,
        player: Any,
        item: Tuple[int, int, int],
        action: int,
        block_pos: Optional[Tuple[int, int, int]] = None,
        face: Optional[int] = None,
    ) -> None:
        super().__init__(player)
        self.item = item
        self.action = action
        self.block_pos = block_pos
        self.face = face


class PlayerDropItemEvent(Cancellable, PlayerEvent):
    """Fired when a player drops an item into the world."""

    def __init__(self, player: Any, item: Tuple[int, int, int]) -> None:
        super().__init__(player)
        self.item = item


class PlayerDeathEvent(PlayerEvent):
    """Fired when a player dies."""

    def __init__(
        self,
        player: Any,
        death_message: Optional[str] = None,
        keep_inventory: bool = False,
    ) -> None:
        super().__init__(player)
        self.death_message = death_message
        self.keep_inventory = keep_inventory


class PlayerRespawnEvent(PlayerEvent):
    """Fired when a dead player respawns."""

    def __init__(self, player: Any, respawn_pos: Tuple[float, float, float]) -> None:
        super().__init__(player)
        self.respawn_pos = respawn_pos
