"""Unit tests for policy engine, strict owner approval, duplicates, and reversals."""
from datetime import timedelta
from decimal import Decimal

import pytest

from ledgerai.domain.approvals import (
    create_approval_request,
    decide_approval,
    verify_approval_for_commit,
)
from ledgerai.domain.ledger import build_committed_entry, build_reversal_entry
from ledgerai.domain.models import (
    Item,
    Party,
    PolicyStatus,
    ProposalLineInput,
    Role,
    Shop,
    TransactionType,
    User,
    utc_now,
)
from ledgerai.domain.policy_engine import evaluate_proposal


def _fixtures() -> tuple[Shop, User, User, Party, dict[str, Item]]:
    shop = Shop(
        shop_id="shop_1",
        name="Sri Lakshmi Traders",
        owner_user_id="u_owner",
        owner_phone="+919876543210",
    )
    owner = User(
        user_id="u_owner",
        shop_id="shop_1",
        name="Suresh",
        phone="+919876543210",
        role=Role.OWNER,
    )
    staff = User(
        user_id="u_staff",
        shop_id="shop_1",
        name="Raju",
        phone="+919876500001",
        role=Role.STAFF,
    )
    party = Party(
        party_id="p_ramesh_naidu",
        shop_id="shop_1",
        name="Ramesh Naidu",
        credit_limit_paise=500_000,   # ₹5,000
        outstanding_paise=430_000,    # ₹4,300
    )
    items = {
        "RICE_SM": Item(
            sku="RICE_SM",
            shop_id="shop_1",
            name="Sona Masoori Rice",
            unit="kg",
            price_paise=5800,         # ₹58/kg
            stock_qty=Decimal("100"),
        ),
        "OIL_SF": Item(
            sku="OIL_SF",
            shop_id="shop_1",
            name="Sunflower Oil",
            unit="litre",
            price_paise=18000,        # ₹180/L
            stock_qty=Decimal("25"),
        ),
    }
    return shop, owner, staff, party, items


def test_over_limit_requires_strict_owner_approval() -> None:
    shop, owner, staff, party, items = _fixtures()

    # 10 kg rice (580) + 3L oil (540) = ₹1,120 -> projected ₹5,420 > ₹5,000 limit
    proposal = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[
            ProposalLineInput(sku="RICE_SM", qty=Decimal("10")),
            ProposalLineInput(sku="OIL_SF", qty=Decimal("3")),
        ],
        items_by_sku=items,
        recent_entries=[],
        session_id="sess_1",
        created_by_user_id=staff.user_id,
        language="en",
    )
    assert proposal.total_paise == 112_000
    assert proposal.over_limit_paise == 42_000
    assert proposal.policy_status == PolicyStatus.NEEDS_OWNER_APPROVAL
    assert "1,120 rupees" in proposal.readback_text

    # No code path allows commit without approval
    with pytest.raises(PermissionError):
        verify_approval_for_commit(proposal=proposal, approval=None, decider=owner)

    approval = create_approval_request(proposal=proposal, reason=proposal.policy_reason)

    # Staff CANNOT approve
    with pytest.raises(PermissionError):
        decide_approval(approval=approval, actor=staff, approve=True, via="in_app")

    # Cross-shop owner CANNOT approve
    other_owner = User(
        user_id="u_other", shop_id="shop_2", name="Other", phone="+911111111111", role=Role.OWNER
    )
    with pytest.raises(PermissionError):
        decide_approval(approval=approval, actor=other_owner, approve=True, via="in_app")

    # Pending approval fails commit check
    with pytest.raises(PermissionError):
        verify_approval_for_commit(proposal=proposal, approval=approval, decider=owner)

    # Real owner approves
    decide_approval(approval=approval, actor=owner, approve=True, via="whatsapp_webhook")
    verify_approval_for_commit(proposal=proposal, approval=approval, decider=owner)

    # Tampered proposal hash invalidates approval
    tampered = proposal.model_copy(update={"payload_hash": "deadbeef"})
    with pytest.raises(PermissionError):
        verify_approval_for_commit(proposal=tampered, approval=approval, decider=owner)

    # Consumed approval cannot be reused
    approval.consumed = True
    with pytest.raises(PermissionError):
        verify_approval_for_commit(proposal=proposal, approval=approval, decider=owner)


def test_duplicate_out_of_stock_and_reversal_rules() -> None:
    shop, owner, staff, party, items = _fixtures()
    party.outstanding_paise = 0

    now = utc_now()
    p1 = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[ProposalLineInput(sku="RICE_SM", qty=Decimal("5"))],
        items_by_sku=items,
        recent_entries=[],
        session_id="sess_1",
        created_by_user_id=staff.user_id,
        now=now,
    )
    assert p1.policy_status == PolicyStatus.ALLOWED
    entry = build_committed_entry(
        proposal=p1, party=party, idempotency_key="k1", confirm_token_nonce="n1"
    )
    entry.created_at = now

    # Duplicate within window
    p_dup = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[ProposalLineInput(sku="RICE_SM", qty=Decimal("5"))],
        items_by_sku=items,
        recent_entries=[entry],
        session_id="sess_1",
        created_by_user_id=staff.user_id,
        now=now + timedelta(seconds=30),
    )
    assert p_dup.policy_status == PolicyStatus.BLOCKED_DUPLICATE

    # Out of stock
    p_oos = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[ProposalLineInput(sku="OIL_SF", qty=Decimal("50"))],
        items_by_sku=items,
        recent_entries=[],
        session_id="sess_1",
        created_by_user_id=staff.user_id,
        now=now,
    )
    assert p_oos.policy_status == PolicyStatus.BLOCKED_OUT_OF_STOCK

    # Staff can reverse within 30s
    rev = build_reversal_entry(
        original=entry,
        party=party,
        actor_user_id=staff.user_id,
        actor_role=Role.STAFF,
        session_id="sess_1",
        now=now + timedelta(seconds=10),
    )
    assert rev.balance_delta_paise == -entry.balance_delta_paise

    # Staff blocked after 30s; owner allowed
    with pytest.raises(PermissionError):
        build_reversal_entry(
            original=entry,
            party=party,
            actor_user_id=staff.user_id,
            actor_role=Role.STAFF,
            session_id="sess_1",
            now=now + timedelta(seconds=60),
        )
    owner_rev = build_reversal_entry(
        original=entry,
        party=party,
        actor_user_id=owner.user_id,
        actor_role=Role.OWNER,
        session_id="sess_1",
        now=now + timedelta(seconds=60),
    )
    assert owner_rev.total_paise == -entry.total_paise
