"""Property-based tests using Hypothesis for monetary, stock, and reversal invariants."""
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ledgerai.domain.inventory import build_reversal_stock_movements, build_sale_stock_movements
from ledgerai.domain.ledger import build_committed_entry, build_reversal_entry
from ledgerai.domain.models import (
    Item,
    Party,
    ProposalLineInput,
    Role,
    Shop,
    TransactionType,
)
from ledgerai.domain.policy_engine import evaluate_proposal


@given(
    qty_rice=st.integers(min_value=1, max_value=20),
    qty_oil=st.integers(min_value=1, max_value=10),
    price_rice=st.integers(min_value=100, max_value=20000),
    price_oil=st.integers(min_value=100, max_value=30000),
    opening_outstanding=st.integers(min_value=0, max_value=50000),
)
def test_proposal_totals_and_reversal_net_to_zero(
    qty_rice: int,
    qty_oil: int,
    price_rice: int,
    price_oil: int,
    opening_outstanding: int,
) -> None:
    shop = Shop(
        shop_id="s1", name="Test Shop", owner_user_id="o1", owner_phone="+919999999999"
    )
    party = Party(
        party_id="p1",
        shop_id="s1",
        name="Test Party",
        credit_limit_paise=10_000_000,
        outstanding_paise=opening_outstanding,
    )
    items = {
        "RICE": Item(
            sku="RICE",
            shop_id="s1",
            name="Rice",
            price_paise=price_rice,
            stock_qty=Decimal("100"),
        ),
        "OIL": Item(
            sku="OIL",
            shop_id="s1",
            name="Oil",
            price_paise=price_oil,
            stock_qty=Decimal("100"),
        ),
    }
    proposal = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[
            ProposalLineInput(sku="RICE", qty=Decimal(qty_rice)),
            ProposalLineInput(sku="OIL", qty=Decimal(qty_oil)),
        ],
        items_by_sku=items,
        recent_entries=[],
        session_id="sess",
        created_by_user_id="u1",
    )

    assert proposal.subtotal_paise == sum(line.line_total_paise for line in proposal.lines)
    assert proposal.total_paise == (
        proposal.subtotal_paise + proposal.cgst_paise + proposal.sgst_paise + proposal.igst_paise
    )

    entry = build_committed_entry(
        proposal=proposal, party=party, idempotency_key="k", confirm_token_nonce="n"
    )
    sale_moves = build_sale_stock_movements(
        shop_id="s1", entry_id=entry.entry_id, lines=entry.lines, items_by_sku=items
    )
    for m in sale_moves:
        assert m.stock_after_qty >= Decimal("0")
        items[m.sku].stock_qty = m.stock_after_qty

    party.outstanding_paise = entry.balance_after_paise

    rev = build_reversal_entry(
        original=entry,
        party=party,
        actor_user_id="o1",
        actor_role=Role.OWNER,
        session_id="sess",
    )
    rev_moves = build_reversal_stock_movements(
        shop_id="s1",
        reversal_entry_id=rev.entry_id,
        original_lines=entry.lines,
        items_by_sku=items,
    )
    for m in rev_moves:
        items[m.sku].stock_qty = m.stock_after_qty

    assert rev.balance_after_paise == opening_outstanding
    assert items["RICE"].stock_qty == Decimal("100")
    assert items["OIL"].stock_qty == Decimal("100")


@given(stock=st.integers(min_value=0, max_value=10), extra=st.integers(min_value=1, max_value=10))
def test_negative_stock_always_blocked_when_disallowed(stock: int, extra: int) -> None:
    items = {
        "RICE": Item(
            sku="RICE", shop_id="s1", name="Rice", price_paise=5000, stock_qty=Decimal(stock)
        )
    }
    shop = Shop(shop_id="s1", name="S", owner_user_id="o1", owner_phone="+919999999999")
    party = Party(party_id="p1", shop_id="s1", name="P", credit_limit_paise=10_000_000)
    prop = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[ProposalLineInput(sku="RICE", qty=Decimal(stock + extra))],
        items_by_sku=items,
        recent_entries=[],
        session_id="s",
        created_by_user_id="u",
    )
    from ledgerai.domain.models import PolicyStatus

    assert prop.policy_status == PolicyStatus.BLOCKED_OUT_OF_STOCK
    with pytest.raises(ValueError):
        build_sale_stock_movements(
            shop_id="s1",
            entry_id="e1",
            lines=prop.lines,
            items_by_sku=items,
            allow_negative_stock=False,
        )
