"""Deterministic business policy engine: pricing, GST, stock, duplicates, credit limits."""
import hashlib
import json
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from ledgerai.domain.inventory import check_stock_availability
from ledgerai.domain.ledger import compute_balance_delta, render_readback
from ledgerai.domain.matching import normalize_unit
from ledgerai.domain.models import (
    Item,
    LedgerEntry,
    Party,
    PolicyStatus,
    Proposal,
    ProposalLine,
    ProposalLineInput,
    Shop,
    TransactionType,
    utc_now,
)
from ledgerai.domain.money import compute_gst_paise, compute_line_total_paise, paise_to_rupees_str


def compute_payload_hash(
    *,
    shop_id: str,
    party_id: str,
    txn_type: TransactionType,
    lines: list[ProposalLine],
    total_paise: int,
) -> str:
    """Compute canonical SHA-256 hash over transaction payload for token & approval binding."""
    canonical = {
        "shop_id": shop_id,
        "party_id": party_id,
        "txn_type": txn_type.value,
        "total_paise": total_paise,
        "lines": [
            {
                "sku": line.sku,
                "qty": format(line.qty.normalize(), "f"),
                "unit": line.unit,
                "unit_price_paise": line.unit_price_paise,
                "line_total_paise": line.line_total_paise,
            }
            for line in lines
        ],
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _find_recent_duplicate(
    *,
    party_id: str,
    txn_type: TransactionType,
    total_paise: int,
    lines: list[ProposalLine],
    recent_entries: Sequence[LedgerEntry],
    window_seconds: int,
    now: datetime,
) -> LedgerEntry | None:
    cutoff = now - timedelta(seconds=window_seconds)
    line_sig = [(line.sku, str(line.qty.normalize())) for line in lines]
    for entry in recent_entries:
        if entry.reversed_by_entry_id is not None:
            continue
        if entry.created_at < cutoff:
            continue
        if entry.party_id != party_id or entry.txn_type != txn_type:
            continue
        if entry.total_paise != total_paise:
            continue
        entry_sig = [(line.sku, str(line.qty.normalize())) for line in entry.lines]
        if entry_sig == line_sig:
            return entry
    return None


def evaluate_proposal(
    *,
    shop: Shop,
    party: Party,
    txn_type: TransactionType,
    line_inputs: Sequence[ProposalLineInput],
    items_by_sku: dict[str, Item],
    recent_entries: Sequence[LedgerEntry],
    session_id: str,
    created_by_user_id: str,
    language: str = "en",
    payment_amount_paise: int | None = None,
    proposal_ttl_seconds: int = 1800,
    duplicate_window_seconds: int = 180,
    sanity_max_qty: float = 10000.0,
    sanity_max_amount_paise: int = 50_000_000,
    allow_duplicate_override: bool = False,
    now: datetime | None = None,
) -> Proposal:
    """Dry-run validation and policy evaluation. Never mutates ledger or stock."""
    ts = now or utc_now()
    seller_state = (shop.state_code or "").strip() or (
        shop.gstin[:2] if len(shop.gstin or "") >= 2 and shop.gstin[:2].isdigit() else ""
    )
    buyer_state = (party.state_code or "").strip() or (
        party.gstin[:2] if len(party.gstin or "") >= 2 and party.gstin[:2].isdigit() else ""
    )
    inter_state = bool(buyer_state and seller_state and buyer_state != seller_state)

    lines: list[ProposalLine] = []
    subtotal_paise = 0
    cgst_total = 0
    sgst_total = 0
    igst_total = 0
    stock_errors: list[str] = []
    sanity_flags: list[str] = []

    if txn_type == TransactionType.PAYMENT_RECEIVED:
        if payment_amount_paise is None or payment_amount_paise <= 0:
            raise ValueError("Payment received requires a positive payment_amount_paise")
        subtotal_paise = payment_amount_paise
        total_paise = payment_amount_paise
    else:
        if not line_inputs:
            raise ValueError("Sale proposal requires at least one line item")
        for li in line_inputs:
            if li.sku not in items_by_sku:
                raise KeyError(f"Unknown SKU: {li.sku}")
            item = items_by_sku[li.sku]
            if li.qty <= Decimal("0"):
                raise ValueError(f"Quantity for {item.name} must be positive")
            if float(li.qty) > sanity_max_qty:
                sanity_flags.append(f"Unusually high quantity ({li.qty} {item.unit}) for {item.name}")

            unit = normalize_unit(li.unit, default=item.unit)
            unit_price = li.override_price_paise if li.override_price_paise is not None else item.price_paise
            line_total = compute_line_total_paise(li.qty, unit_price)
            cgst, sgst, igst = compute_gst_paise(line_total, item.gst_rate_bps, inter_state=inter_state)
            subtotal_paise += line_total
            cgst_total += cgst
            sgst_total += sgst
            igst_total += igst

            stock_res = check_stock_availability(item, li.qty)
            if not stock_res.sufficient and not shop.allow_negative_stock:
                stock_errors.append(
                    f"{item.name}: requested {li.qty} {item.unit}, available {item.stock_qty} {item.unit}"
                )

            lines.append(
                ProposalLine(
                    sku=item.sku,
                    item_name=item.name,
                    qty=li.qty,
                    unit=unit,
                    unit_price_paise=unit_price,
                    line_total_paise=line_total,
                    gst_rate_bps=item.gst_rate_bps,
                    hsn=item.hsn,
                )
            )
        total_paise = subtotal_paise + cgst_total + sgst_total + igst_total

    if total_paise > sanity_max_amount_paise:
        sanity_flags.append(f"Total amount {paise_to_rupees_str(total_paise)} exceeds sanity limit")

    delta = compute_balance_delta(txn_type, total_paise)
    projected_outstanding = party.outstanding_paise + delta
    over_limit = max(0, projected_outstanding - party.credit_limit_paise)

    payload_hash = compute_payload_hash(
        shop_id=shop.shop_id,
        party_id=party.party_id,
        txn_type=txn_type,
        lines=lines,
        total_paise=total_paise,
    )

    dup = None
    if not allow_duplicate_override:
        dup = _find_recent_duplicate(
            party_id=party.party_id,
            txn_type=txn_type,
            total_paise=total_paise,
            lines=lines,
            recent_entries=recent_entries,
            window_seconds=duplicate_window_seconds,
            now=ts,
        )

    policy_status = PolicyStatus.ALLOWED
    policy_reason = "Within credit limit and stock available."

    if stock_errors:
        policy_status = PolicyStatus.BLOCKED_OUT_OF_STOCK
        policy_reason = "Out of stock: " + "; ".join(stock_errors)
    elif dup is not None:
        policy_status = PolicyStatus.BLOCKED_DUPLICATE
        policy_reason = f"Similar entry ({dup.entry_id}) recorded recently. Confirm if intentional."
    elif sanity_flags:
        policy_status = PolicyStatus.NEEDS_SANITY_CONFIRM
        policy_reason = "; ".join(sanity_flags)
    elif txn_type == TransactionType.CREDIT_SALE and projected_outstanding > party.credit_limit_paise:
        policy_status = PolicyStatus.NEEDS_OWNER_APPROVAL
        policy_reason = (
            f"Credit limit exceeded. Projected balance {paise_to_rupees_str(projected_outstanding)} "
            f"exceeds limit {paise_to_rupees_str(party.credit_limit_paise)} by "
            f"{paise_to_rupees_str(over_limit)}."
        )

    readback = render_readback(
        language=language,
        party_name=party.name,
        txn_type=txn_type,
        lines=lines,
        total_paise=total_paise,
    )

    return Proposal(
        shop_id=shop.shop_id,
        session_id=session_id,
        created_by_user_id=created_by_user_id,
        party_id=party.party_id,
        party_name=party.name,
        txn_type=txn_type,
        lines=lines,
        subtotal_paise=subtotal_paise,
        cgst_paise=cgst_total,
        sgst_paise=sgst_total,
        igst_paise=igst_total,
        total_paise=total_paise,
        previous_outstanding_paise=party.outstanding_paise,
        projected_outstanding_paise=projected_outstanding,
        credit_limit_paise=party.credit_limit_paise,
        over_limit_paise=over_limit,
        policy_status=policy_status,
        policy_reason=policy_reason,
        readback_text=readback,
        language=language,
        payload_hash=payload_hash,
        duplicate_of_entry_id=dup.entry_id if dup else None,
        expires_at=ts + timedelta(seconds=proposal_ttl_seconds),
    )
