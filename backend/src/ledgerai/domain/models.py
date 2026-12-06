"""Pydantic v2 domain models for LedgerAI. Every persisted record carries `shop_id`."""
import re
import secrets
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

_INVITE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(UTC)


def new_id(prefix: str) -> str:
    """Generate a prefixed unique ID."""
    return f"{prefix}_{uuid4().hex[:12]}"


def generate_invite_code(length: int = 6) -> str:
    """Generate a human-friendly uppercase shop invite code."""
    return "".join(secrets.choice(_INVITE_ALPHABET) for _ in range(length))


def normalize_phone(phone: str) -> str:
    """Strip formatting spaces/hyphens from a phone number while keeping leading +."""
    cleaned = re.sub(r"[\s\-().]", "", (phone or "").strip())
    return cleaned


def phones_match(a: str, b: str) -> bool:
    """Return True if two phone strings match exactly or by last 10 digits."""
    na = normalize_phone(a)
    nb = normalize_phone(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    da = "".join(ch for ch in na if ch.isdigit())
    db = "".join(ch for ch in nb if ch.isdigit())
    return len(da) >= 10 and len(db) >= 10 and da[-10:] == db[-10:]


class Role(StrEnum):
    OWNER = "owner"
    STAFF = "staff"


class TransactionType(StrEnum):
    CREDIT_SALE = "credit_sale"
    CASH_SALE = "cash_sale"
    PAYMENT_RECEIVED = "payment_received"
    REVERSAL = "reversal"


class PolicyStatus(StrEnum):
    ALLOWED = "allowed"
    NEEDS_OWNER_APPROVAL = "needs_owner_approval"
    BLOCKED_DUPLICATE = "blocked_duplicate"
    BLOCKED_OUT_OF_STOCK = "blocked_out_of_stock"
    NEEDS_SANITY_CONFIRM = "needs_sanity_confirm"
    INVALID = "invalid"


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"


class Shop(BaseModel):
    shop_id: str
    name: str
    address: str = ""
    state_code: str = "29"  # Karnataka default
    gstin: str = ""
    owner_user_id: str
    owner_phone: str
    default_language: str = "en"
    invoice_prefix: str = "INV"
    next_invoice_seq: int = 1
    allow_negative_stock: bool = False
    invite_code: str = Field(default_factory=generate_invite_code)
    created_at: datetime = Field(default_factory=utc_now)


class User(BaseModel):
    user_id: str
    shop_id: str
    name: str
    phone: str
    role: Role
    language: str = "en"
    email: str = ""
    is_active: bool = True
    created_at: datetime = Field(default_factory=utc_now)


class Party(BaseModel):
    party_id: str
    shop_id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    phone: str = ""
    address: str = ""
    gstin: str = ""
    state_code: str = "29"
    language: str = "en"
    credit_limit_paise: int = 500_000
    outstanding_paise: int = 0
    on_time_score_pct: int = 85
    last_payment_at: datetime | None = None
    last_payment_paise: int = 0
    created_at: datetime = Field(default_factory=utc_now)


class Supplier(BaseModel):
    supplier_id: str
    shop_id: str
    name: str
    phone: str
    language: str = "en"
    created_at: datetime = Field(default_factory=utc_now)


class Item(BaseModel):
    sku: str
    shop_id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    unit: str = "kg"
    price_paise: int
    gst_rate_bps: int = 0  # e.g. 500 = 5%
    hsn: str = ""
    stock_qty: Decimal = Decimal("0")
    reorder_level: Decimal = Decimal("10")
    reorder_qty: Decimal = Decimal("25")
    supplier_id: str = ""
    updated_at: datetime = Field(default_factory=utc_now)


class ProposalLineInput(BaseModel):
    sku: str
    qty: Decimal
    unit: str | None = None
    override_price_paise: int | None = None


class ProposalLine(BaseModel):
    sku: str
    item_name: str
    qty: Decimal
    unit: str
    unit_price_paise: int
    line_total_paise: int
    gst_rate_bps: int = 0
    hsn: str = ""


class Proposal(BaseModel):
    proposal_id: str = Field(default_factory=lambda: new_id("prop"))
    shop_id: str
    session_id: str
    created_by_user_id: str
    party_id: str
    party_name: str
    txn_type: TransactionType
    lines: list[ProposalLine] = Field(default_factory=list)
    subtotal_paise: int
    cgst_paise: int = 0
    sgst_paise: int = 0
    igst_paise: int = 0
    total_paise: int
    previous_outstanding_paise: int
    projected_outstanding_paise: int
    credit_limit_paise: int
    over_limit_paise: int = 0
    policy_status: PolicyStatus
    policy_reason: str = ""
    readback_text: str
    language: str = "en"
    payload_hash: str
    duplicate_of_entry_id: str | None = None
    replaces_entry_id: str | None = None
    committed: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    expires_at: datetime


class LedgerEntry(BaseModel):
    entry_id: str = Field(default_factory=lambda: new_id("led"))
    shop_id: str
    proposal_id: str | None = None
    party_id: str
    party_name: str
    txn_type: TransactionType
    lines: list[ProposalLine] = Field(default_factory=list)
    subtotal_paise: int
    cgst_paise: int = 0
    sgst_paise: int = 0
    igst_paise: int = 0
    total_paise: int
    balance_delta_paise: int  # + for credit_sale, - for payment_received, inverse for reversal
    balance_after_paise: int
    reversal_of_entry_id: str | None = None
    reversed_by_entry_id: str | None = None
    approval_id: str | None = None
    confirm_token_nonce: str | None = None
    idempotency_key: str
    created_by_user_id: str
    session_id: str
    created_at: datetime = Field(default_factory=utc_now)


class StockMovement(BaseModel):
    movement_id: str = Field(default_factory=lambda: new_id("stk"))
    shop_id: str
    entry_id: str
    sku: str
    delta_qty: Decimal  # negative for sale, positive for reversal/restock
    stock_after_qty: Decimal
    reason: str
    created_at: datetime = Field(default_factory=utc_now)


class ApprovalRecord(BaseModel):
    approval_id: str = Field(default_factory=lambda: new_id("apr"))
    shop_id: str
    proposal_id: str
    payload_hash: str
    party_id: str
    party_name: str
    requested_by_user_id: str
    amount_paise: int
    over_limit_paise: int
    reason: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    decided_by_user_id: str | None = None
    decided_via: str | None = None  # "whatsapp_webhook" | "in_app"
    decision_note: str = ""
    consumed: bool = False
    created_at: datetime = Field(default_factory=utc_now)
    decided_at: datetime | None = None
    expires_at: datetime


class InvoiceRecord(BaseModel):
    invoice_id: str = Field(default_factory=lambda: new_id("inv"))
    shop_id: str
    entry_id: str
    party_id: str
    invoice_number: str
    total_paise: int
    pdf_path: str = ""
    pdf_url: str = ""
    whatsapp_message_id: str = ""
    whatsapp_status: str = "pending"  # pending | sent | delivered | read | failed
    language: str = "en"
    created_at: datetime = Field(default_factory=utc_now)


class PurchaseOrderDraft(BaseModel):
    po_id: str = Field(default_factory=lambda: new_id("po"))
    shop_id: str
    sku: str
    item_name: str
    qty: Decimal
    unit: str
    supplier_id: str
    supplier_name: str
    message_text: str
    language: str = "en"
    status: str = "draft_pending_owner_approval"
    created_at: datetime = Field(default_factory=utc_now)


class SessionEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: new_id("evt"))
    shop_id: str
    session_id: str
    step_type: str
    title: str
    detail: str = ""
    actor: str = "agent"  # "agent" | "system" | "human_owner" | "human_staff"
    human_approved: bool = False
    latency_ms: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class AuditLogEntry(BaseModel):
    audit_id: str = Field(default_factory=lambda: new_id("aud"))
    shop_id: str
    session_id: str
    actor_user_id: str
    action: str
    resource_id: str
    approval_id: str | None = None
    confirm_nonce: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
