"""Pure inventory checks and stock movement builders."""
from decimal import Decimal

from pydantic import BaseModel

from ledgerai.domain.models import Item, ProposalLine, StockMovement


class StockCheckResult(BaseModel):
    sku: str
    item_name: str
    requested_qty: Decimal
    available_qty: Decimal
    sufficient: bool
    shortfall_qty: Decimal
    needs_reorder: bool


def check_stock_availability(item: Item, requested_qty: Decimal) -> StockCheckResult:
    """Check whether `item` has enough stock for `requested_qty` and flag reorder need."""
    if requested_qty < 0:
        raise ValueError("Requested quantity must be non-negative")
    sufficient = item.stock_qty >= requested_qty
    shortfall = Decimal("0") if sufficient else (requested_qty - item.stock_qty)
    projected_after = item.stock_qty - requested_qty
    needs_reorder = projected_after <= item.reorder_level
    return StockCheckResult(
        sku=item.sku,
        item_name=item.name,
        requested_qty=requested_qty,
        available_qty=item.stock_qty,
        sufficient=sufficient,
        shortfall_qty=shortfall,
        needs_reorder=needs_reorder,
    )


def build_sale_stock_movements(
    *,
    shop_id: str,
    entry_id: str,
    lines: list[ProposalLine],
    items_by_sku: dict[str, Item],
    allow_negative_stock: bool = False,
    reason: str = "sale_commit",
) -> list[StockMovement]:
    """Create stock deduction movements for committed sale lines."""
    movements: list[StockMovement] = []
    for line in lines:
        item = items_by_sku[line.sku]
        new_qty = item.stock_qty - line.qty
        if new_qty < 0 and not allow_negative_stock:
            raise ValueError(
                f"Insufficient stock for {item.name} ({item.sku}): "
                f"have {item.stock_qty}, requested {line.qty}"
            )
        movements.append(
            StockMovement(
                shop_id=shop_id,
                entry_id=entry_id,
                sku=item.sku,
                delta_qty=-line.qty,
                stock_after_qty=new_qty,
                reason=reason,
            )
        )
    return movements


def build_reversal_stock_movements(
    *,
    shop_id: str,
    reversal_entry_id: str,
    original_lines: list[ProposalLine],
    items_by_sku: dict[str, Item],
) -> list[StockMovement]:
    """Restore stock quantities when a sale entry is reversed."""
    movements: list[StockMovement] = []
    for line in original_lines:
        item = items_by_sku[line.sku]
        new_qty = item.stock_qty + line.qty
        movements.append(
            StockMovement(
                shop_id=shop_id,
                entry_id=reversal_entry_id,
                sku=item.sku,
                delta_qty=line.qty,
                stock_after_qty=new_qty,
                reason="entry_reversal",
            )
        )
    return movements
