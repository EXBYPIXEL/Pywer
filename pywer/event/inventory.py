"""Inventory-related event classes.

Mirrors PocketMine's ``pocketmine\\event\\inventory`` events (open/close/transaction
and crafting).
"""

from typing import Any, List, Optional

from .base import Event, Cancellable


class InventoryEvent(Event):
    """Base class for events concerning a container window."""

    def __init__(
        self,
        player: Any,
        window_id: Optional[int] = None,
        window_type: Optional[int] = None,
        inventory: Any = None,
    ) -> None:
        super().__init__()
        self.player = player
        self.window_id = window_id
        self.window_type = window_type
        self.inventory = inventory


class InventoryOpenEvent(Cancellable, InventoryEvent):
    """Fired before a container window is opened. Cancelling keeps it closed."""

    pass


class InventoryCloseEvent(InventoryEvent):
    """Fired when a container window is closed."""

    pass


class InventoryTransactionEvent(Cancellable, Event):
    """Fired before a server-authoritative inventory transaction is applied.

    Cancelling it rejects the whole request, matching PocketMine's
    ``InventoryTransactionEvent`` - the hook used to audit, log, or veto inventory
    changes as a unit rather than per slot.
    """

    def __init__(
        self,
        player: Any,
        actions: List[Any],
        request_id: Optional[int] = None,
        transaction_type: str = "item_stack_request",
    ) -> None:
        super().__init__()
        self.player = player
        self.actions = list(actions)
        self.request_id = request_id
        self.transaction_type = transaction_type


class CraftItemEvent(Cancellable, Event):
    """Fired when a crafting recipe produces a result. Cancelling denies the craft."""

    def __init__(
        self,
        player: Any,
        inputs: List[Any],
        outputs: List[Any],
        recipe: Any = None,
    ) -> None:
        super().__init__()
        self.player = player
        self.inputs = list(inputs)
        self.outputs = list(outputs)
        self.recipe = recipe
