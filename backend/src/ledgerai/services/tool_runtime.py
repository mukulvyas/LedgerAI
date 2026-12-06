"""Tool runtime implementing LedgerAI domain tools with strict guardrails."""
import re
import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ledgerai.agents.backoffice import compose_invoice_caption
from ledgerai.config import Settings, get_settings
from ledgerai.domain.approvals import (
    create_approval_request,
    decide_approval,
    verify_approval_for_commit,
)
from ledgerai.domain.inventory import (
    StockCheckResult,
    build_reversal_stock_movements,
    build_sale_stock_movements,
    check_stock_availability,
)
from ledgerai.domain.ledger import build_committed_entry, build_reversal_entry
from ledgerai.domain.matching import (
    ItemResolutionResult,
    PartyResolutionResult,
    resolve_item_candidates,
    resolve_party_candidates,
)
from ledgerai.domain.models import (
    ApprovalRecord,
    AuditLogEntry,
    InvoiceRecord,
    Item,
    LedgerEntry,
    Party,
    PolicyStatus,
    Proposal,
    ProposalLineInput,
    PurchaseOrderDraft,
    Role,
    SessionEvent,
    StockMovement,
    TransactionType,
    User,
    new_id,
    utc_now,
)
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.domain.policy_engine import evaluate_proposal
from ledgerai.guardrails.injection import sanitize_untrusted_text
from ledgerai.guardrails.redaction import redact_phone
from ledgerai.guardrails.tokens import verify_confirm_token
from ledgerai.integrations.invoice_pdf import generate_gst_invoice_pdf
from ledgerai.integrations.whatsapp import MessagingProvider
from ledgerai.repositories.base import LedgerRepository


class CreatePartyResult(BaseModel):
    party_id: str
    name: str
    phone: str = ""
    address: str = ""
    credit_limit_paise: int
    language: str
    already_existed: bool = False


class ResolveItemsQuery(BaseModel):
    query: str
    qty: Decimal = Decimal("1")
    unit: str | None = None


class ResolvedItemEntry(BaseModel):
    query: str
    qty: Decimal
    resolution: ItemResolutionResult


class CreditStatusResult(BaseModel):
    party_id: str
    party_name: str
    outstanding_paise: int
    credit_limit_paise: int
    available_credit_paise: int
    over_limit: bool
    last_payment_at: str | None = None
    last_payment_paise: int = 0


class ProposeTransactionResult(BaseModel):
    proposal_id: str
    shop_id: str
    party_id: str
    party_name: str
    txn_type: str
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    total_display: str
    previous_outstanding_paise: int
    projected_outstanding_paise: int
    credit_limit_paise: int
    over_limit_paise: int
    policy_status: str
    policy_reason: str
    readback_text: str
    payload_hash: str
    can_commit_with_user_yes: bool
    requires_owner_approval: bool
    replaces_entry_id: str | None = None


class CommitTransactionResult(BaseModel):
    entry_id: str
    proposal_id: str
    party_id: str
    party_name: str
    total_paise: int
    total_display: str
    balance_after_paise: int
    balance_after_display: str
    low_stock_skus: list[str] = Field(default_factory=list)
    invoice_id: str | None = None
    invoice_number: str | None = None
    whatsapp_status: str | None = None


class ApprovalRequestResult(BaseModel):
    approval_id: str
    proposal_id: str
    party_name: str
    amount_paise: int
    over_limit_paise: int
    status: str
    delivery_status: str
    message: str


class ReverseTransactionResult(BaseModel):
    reversal_entry_id: str
    original_entry_id: str
    party_id: str
    party_name: str
    balance_after_paise: int
    balance_after_display: str


class SendInvoiceResult(BaseModel):
    invoice_id: str
    invoice_number: str
    entry_id: str
    channel: str
    whatsapp_status: str
    pdf_path: str


class DraftPurchaseOrderResult(BaseModel):
    po_id: str
    sku: str
    item_name: str
    qty: Decimal
    unit: str
    supplier_name: str
    language: str
    message_text: str
    status: str


class LedgerToolRuntime:
    """Authoritative domain execution runtime for MCP tools, voice gateway, and REST endpoints."""

    def __init__(
        self,
        *,
        repo: LedgerRepository,
        messaging: MessagingProvider,
        settings: Settings | None = None,
        invoice_dir: Path | None = None,
    ) -> None:
        self.repo = repo
        self.messaging = messaging
        self.settings = settings or get_settings()
        self.invoice_dir = invoice_dir or (Path(tempfile.gettempdir()) / "ledgerai_invoices")

    async def _require_shop_actor(self, shop_id: str, actor_user_id: str) -> User:
        shop = await self.repo.get_shop(shop_id)
        if shop is None:
            raise PermissionError(f"Unknown shop_id: {shop_id}")
        user = await self.repo.get_user(actor_user_id)
        if user is None or user.shop_id != shop_id:
            raise PermissionError(f"Actor {actor_user_id} is not authorized for shop {shop_id}")
        return user

    async def _record_event(
        self,
        *,
        shop_id: str,
        session_id: str,
        step_type: str,
        title: str,
        detail: str,
        actor: str = "agent",
        human_approved: bool = False,
        latency_ms: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        await self.repo.append_session_event(
            SessionEvent(
                shop_id=shop_id,
                session_id=session_id,
                step_type=step_type,
                title=title,
                detail=detail,
                actor=actor,
                human_approved=human_approved,
                latency_ms=latency_ms,
                metadata=metadata or {},
            )
        )

    async def _resolve_sku(
        self,
        *,
        sku: str,
        shop_id: str,
        items_by_sku: dict[str, Item] | None = None,
        unit_hint: str | None = None,
    ) -> Item:
        """Resolve an exact or guessed SKU string against the shop's catalog."""
        if items_by_sku is None:
            catalog = await self.repo.list_items(shop_id)
            items_by_sku = {i.sku: i for i in catalog}

        raw = sku.strip()
        if raw in items_by_sku:
            return items_by_sku[raw]
        upper = raw.upper()
        if upper in items_by_sku:
            return items_by_sku[upper]

        cleaned = re.sub(r"[_-]+", " ", raw)
        cleaned = re.sub(r"^\s*sku\s+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(
            r"\b\d+(?:\.\d+)?\s*(?:kg|g|gm|gms|l|ltr|litre|litres|ml|pc|pcs|bag|pack)\b",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        catalog_list = list(items_by_sku.values())
        if cleaned and catalog_list:
            res = resolve_item_candidates(cleaned, catalog_list, unit_hint=unit_hint)
            if res.resolved_sku and res.resolved_sku in items_by_sku:
                return items_by_sku[res.resolved_sku]
            if len(res.candidates) == 1 and res.candidates[0].score >= 0.72:
                cand_sku = res.candidates[0].sku
                if cand_sku in items_by_sku:
                    return items_by_sku[cand_sku]

        available = ", ".join(f"{it.sku} ({it.name})" for it in catalog_list[:10])
        raise KeyError(
            f"Unknown SKU '{sku}' in shop {shop_id}. "
            f"Call resolve_items first and use one of the exact shop SKUs: {available}"
        )

    async def resolve_party(
        self,
        *,
        query: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> PartyResolutionResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        safe_q = sanitize_untrusted_text(query, max_len=100)
        parties = await self.repo.list_parties(shop_id)
        result = resolve_party_candidates(safe_q, parties)
        detail = (
            f"Multiple matches for '{safe_q}': "
            + ", ".join(c.name for c in result.candidates[:3])
            if result.ambiguous
            else (
                f"Matched {result.candidates[0].name}"
                if result.candidates
                else f"No customer matched '{safe_q}'"
            )
        )
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="resolve_party",
            title="Looked up customer",
            detail=detail,
        )
        return result

    async def create_party(
        self,
        *,
        name: str,
        shop_id: str,
        actor_user_id: str,
        phone: str = "",
        address: str = "",
        credit_limit_paise: int = 500_000,
        language: str = "en",
        session_id: str = "default",
    ) -> CreatePartyResult:
        """Create a new customer account (phone/WhatsApp number is optional)."""
        actor = await self._require_shop_actor(shop_id, actor_user_id)
        safe_name = sanitize_untrusted_text(name, max_len=100).strip()
        if not safe_name:
            raise ValueError("Customer name cannot be empty")
        clean_phone = sanitize_untrusted_text(phone, max_len=24).strip()
        safe_addr = sanitize_untrusted_text(address, max_len=160).strip()

        existing_parties = await self.repo.list_parties(shop_id)
        for existing in existing_parties:
            if existing.name.strip().lower() == safe_name.lower():
                if clean_phone and not existing.phone:
                    existing.phone = clean_phone
                    await self.repo.upsert_party(existing)
                return CreatePartyResult(
                    party_id=existing.party_id,
                    name=existing.name,
                    phone=existing.phone,
                    address=existing.address,
                    credit_limit_paise=existing.credit_limit_paise,
                    language=existing.language,
                    already_existed=True,
                )

        effective_limit = max(0, credit_limit_paise)
        if actor.role != Role.OWNER:
            effective_limit = min(effective_limit, 500_000)

        party = Party(
            party_id=new_id("party"),
            shop_id=shop_id,
            name=safe_name,
            phone=clean_phone,
            address=safe_addr,
            credit_limit_paise=effective_limit,
            language=language or "en",
        )
        await self.repo.upsert_party(party)
        await self.repo.append_audit_log(
            AuditLogEntry(
                shop_id=shop_id,
                session_id=session_id,
                actor_user_id=actor.user_id,
                action="create_party",
                resource_id=party.party_id,
                details={"name": party.name, "has_phone": str(bool(party.phone))},
            )
        )
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="create_party",
            title="Added new customer",
            detail=f"{party.name}" + (f" ({redact_phone(party.phone)})" if party.phone else " (no phone)"),
        )
        return CreatePartyResult(
            party_id=party.party_id,
            name=party.name,
            phone=party.phone,
            address=party.address,
            credit_limit_paise=party.credit_limit_paise,
            language=party.language,
            already_existed=False,
        )

    async def resolve_items(
        self,
        *,
        query_items: list[ResolveItemsQuery],
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> list[ResolvedItemEntry]:
        await self._require_shop_actor(shop_id, actor_user_id)
        items = await self.repo.list_items(shop_id)
        results: list[ResolvedItemEntry] = []
        matched_names: list[str] = []
        for qi in query_items:
            safe_q = sanitize_untrusted_text(qi.query, max_len=100)
            res = resolve_item_candidates(safe_q, items, unit_hint=qi.unit)
            results.append(ResolvedItemEntry(query=safe_q, qty=qi.qty, resolution=res))
            if res.resolved_sku:
                matched_names.append(f"{qi.qty} {res.candidates[0].unit} {res.candidates[0].name}")
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="resolve_items",
            title="Matched inventory items",
            detail=", ".join(matched_names) if matched_names else "Items require clarification",
        )
        return results

    async def check_stock(
        self,
        *,
        sku: str,
        qty: Decimal,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> StockCheckResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        item = await self._resolve_sku(sku=sku, shop_id=shop_id)
        res = check_stock_availability(item, qty)
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="check_stock",
            title="Checked stock availability",
            detail=(
                f"{item.name}: {res.available_qty} {item.unit} available "
                f"(requested {res.requested_qty} {item.unit})"
            ),
        )
        return res

    async def get_credit_status(
        self,
        *,
        party_id: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> CreditStatusResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        party = await self.repo.get_party(shop_id, party_id)
        if party is None:
            raise KeyError(f"Unknown party_id {party_id} in shop {shop_id}")
        avail = max(0, party.credit_limit_paise - party.outstanding_paise)
        return CreditStatusResult(
            party_id=party.party_id,
            party_name=party.name,
            outstanding_paise=party.outstanding_paise,
            credit_limit_paise=party.credit_limit_paise,
            available_credit_paise=avail,
            over_limit=party.outstanding_paise > party.credit_limit_paise,
            last_payment_at=party.last_payment_at.isoformat() if party.last_payment_at else None,
            last_payment_paise=party.last_payment_paise,
        )

    async def list_recent_entries(
        self,
        *,
        shop_id: str,
        actor_user_id: str,
        party_id: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        await self._require_shop_actor(shop_id, actor_user_id)
        entries = await self.repo.list_ledger_entries(shop_id, party_id=party_id, limit=limit)
        out: list[dict[str, Any]] = []
        for e in entries:
            if e.txn_type == TransactionType.REVERSAL or e.reversed_by_entry_id is not None:
                continue
            out.append(
                {
                    "entry_id": e.entry_id,
                    "party_id": e.party_id,
                    "party_name": e.party_name,
                    "txn_type": e.txn_type.value,
                    "total_paise": e.total_paise,
                    "total_display": paise_to_rupees_str(e.total_paise),
                    "lines": [
                        {
                            "sku": ln.sku,
                            "item_name": ln.item_name,
                            "qty": float(ln.qty),
                            "unit": ln.unit,
                            "unit_price_paise": ln.unit_price_paise,
                        }
                        for ln in e.lines
                    ],
                    "created_at": e.created_at.isoformat(),
                }
            )
        return out

    async def propose_transaction(
        self,
        *,
        party_id: str,
        lines: list[ProposalLineInput],
        txn_type: TransactionType,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
        language: str = "en",
        payment_amount_paise: int | None = None,
        allow_duplicate_override: bool = False,
        replaces_entry_id: str | None = None,
    ) -> ProposeTransactionResult:
        actor = await self._require_shop_actor(shop_id, actor_user_id)
        shop = await self.repo.get_shop(shop_id)
        assert shop is not None
        party = await self.repo.get_party(shop_id, party_id)
        if party is None:
            raise KeyError(f"Unknown party_id {party_id} in shop {shop_id}")

        all_items = await self.repo.list_items(shop_id)
        items_by_sku = {i.sku: i for i in all_items}
        normalized_lines: list[ProposalLineInput] = []
        for li in lines:
            resolved_item = await self._resolve_sku(
                sku=li.sku,
                shop_id=shop_id,
                items_by_sku=items_by_sku,
                unit_hint=li.unit,
            )
            normalized_lines.append(
                li.model_copy(update={"sku": resolved_item.sku})
                if resolved_item.sku != li.sku
                else li
            )
        recent_entries = await self.repo.list_ledger_entries(shop_id, party_id=party_id, limit=25)

        if replaces_entry_id:
            orig = await self.repo.get_ledger_entry(shop_id, replaces_entry_id)
            if orig is None:
                raise KeyError(f"Unknown entry to replace: {replaces_entry_id}")
            if orig.txn_type == TransactionType.REVERSAL:
                raise ValueError("Cannot update a cancellation entry")
            if orig.reversed_by_entry_id is not None:
                raise ValueError("This entry has already been cancelled or replaced")
            if orig.party_id != party_id:
                raise ValueError("Replacement entry must belong to the same customer")
            if actor.role != Role.OWNER:
                deadline = orig.created_at + timedelta(seconds=self.settings.undo_window_seconds)
                if utc_now() > deadline:
                    raise PermissionError(
                        f"Undo window of {self.settings.undo_window_seconds}s expired; owner role required to update saved entries."
                    )
            party = party.model_copy(
                update={"outstanding_paise": party.outstanding_paise - orig.balance_delta_paise}
            )
            if orig.txn_type in {TransactionType.CREDIT_SALE, TransactionType.CASH_SALE}:
                qty_restore: dict[str, Decimal] = {}
                for orig_line in orig.lines:
                    qty_restore[orig_line.sku] = qty_restore.get(orig_line.sku, Decimal("0")) + orig_line.qty
                items_by_sku = {
                    sku: (
                        it.model_copy(update={"stock_qty": it.stock_qty + qty_restore[sku]})
                        if sku in qty_restore
                        else it
                    )
                    for sku, it in items_by_sku.items()
                }
            recent_entries = [e for e in recent_entries if e.entry_id != replaces_entry_id]

        proposal: Proposal = evaluate_proposal(
            shop=shop,
            party=party,
            txn_type=txn_type,
            line_inputs=normalized_lines,
            items_by_sku=items_by_sku,
            recent_entries=recent_entries,
            session_id=session_id,
            created_by_user_id=actor_user_id,
            language=language,
            payment_amount_paise=payment_amount_paise,
            duplicate_window_seconds=self.settings.duplicate_window_seconds,
            sanity_max_qty=self.settings.sanity_max_qty,
            sanity_max_amount_paise=self.settings.sanity_max_amount_paise,
            allow_duplicate_override=allow_duplicate_override or bool(replaces_entry_id),
        )
        if replaces_entry_id:
            proposal.replaces_entry_id = replaces_entry_id
        await self.repo.save_proposal(proposal)

        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="propose_transaction",
            title="Prepared updated entry proposal" if replaces_entry_id else "Prepared transaction proposal",
            detail=f"{proposal.readback_text} [{proposal.policy_status.value}]",
            metadata={
                "proposal_id": proposal.proposal_id,
                "policy_status": proposal.policy_status.value,
                "total_paise": proposal.total_paise,
                "replaces_entry_id": replaces_entry_id,
            },
        )
        return ProposeTransactionResult(
            proposal_id=proposal.proposal_id,
            shop_id=proposal.shop_id,
            party_id=proposal.party_id,
            party_name=proposal.party_name,
            txn_type=proposal.txn_type.value,
            subtotal_paise=proposal.subtotal_paise,
            cgst_paise=proposal.cgst_paise,
            sgst_paise=proposal.sgst_paise,
            igst_paise=proposal.igst_paise,
            total_paise=proposal.total_paise,
            total_display=paise_to_rupees_str(proposal.total_paise),
            previous_outstanding_paise=proposal.previous_outstanding_paise,
            projected_outstanding_paise=proposal.projected_outstanding_paise,
            credit_limit_paise=proposal.credit_limit_paise,
            over_limit_paise=proposal.over_limit_paise,
            policy_status=proposal.policy_status.value,
            policy_reason=proposal.policy_reason,
            readback_text=proposal.readback_text,
            payload_hash=proposal.payload_hash,
            can_commit_with_user_yes=proposal.policy_status == PolicyStatus.ALLOWED,
            requires_owner_approval=proposal.policy_status == PolicyStatus.NEEDS_OWNER_APPROVAL,
            replaces_entry_id=replaces_entry_id,
        )

    async def request_owner_approval(
        self,
        *,
        proposal_id: str,
        reason: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> ApprovalRequestResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        shop = await self.repo.get_shop(shop_id)
        assert shop is not None
        proposal = await self.repo.get_proposal(shop_id, proposal_id)
        if proposal is None:
            raise KeyError(f"Unknown proposal_id {proposal_id}")

        existing = await self.repo.get_approval_by_proposal(shop_id, proposal_id)
        if existing is not None:
            return ApprovalRequestResult(
                approval_id=existing.approval_id,
                proposal_id=existing.proposal_id,
                party_name=existing.party_name,
                amount_paise=existing.amount_paise,
                over_limit_paise=existing.over_limit_paise,
                status=existing.status.value,
                delivery_status="already_sent",
                message="Approval request already sent to the owner.",
            )

        safe_reason = sanitize_untrusted_text(reason or proposal.policy_reason, max_len=240)
        approval = create_approval_request(
            proposal=proposal,
            reason=safe_reason,
            ttl_seconds=self.settings.approval_ttl_seconds,
        )
        await self.repo.save_approval(approval)

        receipt = await self.messaging.send_owner_approval_request(
            owner_phone=shop.owner_phone,
            approval=approval,
            shop_name=shop.name,
        )
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="request_owner_approval",
            title="Sent to owner for approval",
            detail=(
                f"WhatsApp approval sent to owner ({redact_phone(shop.owner_phone)}) "
                f"for {paise_to_rupees_str(approval.amount_paise)}"
            ),
            metadata={"approval_id": approval.approval_id, "delivery_status": receipt.status},
        )
        return ApprovalRequestResult(
            approval_id=approval.approval_id,
            proposal_id=approval.proposal_id,
            party_name=approval.party_name,
            amount_paise=approval.amount_paise,
            over_limit_paise=approval.over_limit_paise,
            status=approval.status.value,
            delivery_status=receipt.status,
            message="Owner approval requested on WhatsApp. You can keep serving other customers.",
        )

    async def process_owner_approval_decision(
        self,
        *,
        shop_id: str,
        approval_id: str,
        actor_user_id: str,
        approve: bool,
        via: str,
        note: str = "",
        session_id: str = "default",
    ) -> ApprovalRecord:
        actor = await self._require_shop_actor(shop_id, actor_user_id)
        approval = await self.repo.get_approval(shop_id, approval_id)
        if approval is None:
            raise KeyError(f"Unknown approval_id {approval_id}")

        safe_note = sanitize_untrusted_text(note, max_len=200)
        updated = decide_approval(
            approval=approval, actor=actor, approve=approve, via=via, note=safe_note
        )
        await self.repo.save_approval(updated)
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="owner_decision",
            title="Owner approved" if approve else "Owner rejected",
            detail=(
                f"{actor.name} ({Role.OWNER.value}) {'approved' if approve else 'rejected'} "
                f"via {via}"
            ),
            actor="human_owner",
            human_approved=approve,
            metadata={"approval_id": approval_id, "status": updated.status.value},
        )
        return updated

    async def commit_transaction(
        self,
        *,
        proposal_id: str,
        confirm_token: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
        auto_send_invoice: bool = True,
    ) -> CommitTransactionResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        shop = await self.repo.get_shop(shop_id)
        assert shop is not None
        proposal = await self.repo.get_proposal(shop_id, proposal_id)
        if proposal is None:
            raise KeyError(f"Unknown proposal_id {proposal_id}")

        # Idempotent replay by proposal_id if already committed
        idem_key = f"commit:{proposal.proposal_id}"
        existing = await self.repo.get_ledger_by_idempotency(shop_id, idem_key)
        if existing is not None:
            inv = await self.repo.get_invoice_by_entry(shop_id, existing.entry_id)
            return CommitTransactionResult(
                entry_id=existing.entry_id,
                proposal_id=proposal.proposal_id,
                party_id=existing.party_id,
                party_name=existing.party_name,
                total_paise=existing.total_paise,
                total_display=paise_to_rupees_str(existing.total_paise),
                balance_after_paise=existing.balance_after_paise,
                balance_after_display=paise_to_rupees_str(existing.balance_after_paise),
                invoice_id=inv.invoice_id if inv else None,
                invoice_number=inv.invoice_number if inv else None,
                whatsapp_status=inv.whatsapp_status if inv else None,
            )

        if proposal.policy_status in {
            PolicyStatus.BLOCKED_OUT_OF_STOCK,
            PolicyStatus.BLOCKED_DUPLICATE,
            PolicyStatus.INVALID,
        }:
            raise PermissionError(f"Proposal cannot be committed: {proposal.policy_reason}")

        consumed = await self.repo.get_consumed_nonces()
        claims = verify_confirm_token(
            token=confirm_token,
            secret=self.settings.confirm_token_secret,
            expected_shop_id=shop_id,
            expected_proposal_id=proposal_id,
            expected_payload_hash=proposal.payload_hash,
            consumed_nonces=consumed,
        )

        # G4: Strict owner approval check on credit breaches (never bypassed, including live balance race check)
        live_party = await self.repo.get_party(shop_id, proposal.party_id)
        if live_party is None:
            raise KeyError(f"Unknown party_id {proposal.party_id}")
        live_outstanding = live_party.outstanding_paise
        if proposal.replaces_entry_id:
            orig_entry = await self.repo.get_ledger_entry(shop_id, proposal.replaces_entry_id)
            if orig_entry is None:
                raise KeyError(f"Entry to replace not found: {proposal.replaces_entry_id}")
            if orig_entry.reversed_by_entry_id is not None:
                raise ValueError("Original entry was already cancelled or replaced.")
            live_outstanding -= orig_entry.balance_delta_paise

        live_breach = (
            proposal.txn_type == TransactionType.CREDIT_SALE
            and (live_outstanding + proposal.total_paise) > live_party.credit_limit_paise
        )
        approval_id: str | None = None
        if proposal.policy_status == PolicyStatus.NEEDS_OWNER_APPROVAL or live_breach:
            if proposal.policy_status != PolicyStatus.NEEDS_OWNER_APPROVAL and live_breach:
                proposal.policy_status = PolicyStatus.NEEDS_OWNER_APPROVAL
                proposal.over_limit_paise = (
                    live_outstanding + proposal.total_paise - live_party.credit_limit_paise
                )
                proposal.projected_outstanding_paise = live_outstanding + proposal.total_paise
                proposal.policy_reason = (
                    f"Credit limit exceeded against current balance. Projected balance "
                    f"{paise_to_rupees_str(proposal.projected_outstanding_paise)} exceeds limit "
                    f"{paise_to_rupees_str(live_party.credit_limit_paise)}."
                )
                await self.repo.save_proposal(proposal)
            approval = await self.repo.get_approval_by_proposal(shop_id, proposal_id)
            decider = (
                await self.repo.get_user(approval.decided_by_user_id)
                if approval and approval.decided_by_user_id
                else None
            )
            verify_approval_for_commit(proposal=proposal, approval=approval, decider=decider)
            assert approval is not None
            approval_id = approval.approval_id

        if proposal.replaces_entry_id:
            await self.reverse_transaction(
                txn_id=proposal.replaces_entry_id,
                reason="Replaced by updated entry",
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )

        party = await self.repo.get_party(shop_id, proposal.party_id)
        assert party is not None
        all_items = await self.repo.list_items(shop_id)
        items_by_sku = {i.sku: i for i in all_items}

        entry: LedgerEntry = build_committed_entry(
            proposal=proposal,
            party=party,
            idempotency_key=idem_key,
            confirm_token_nonce=claims.nonce,
            approval_id=approval_id,
        )
        stock_movements: list[StockMovement] = []
        if proposal.txn_type in {TransactionType.CREDIT_SALE, TransactionType.CASH_SALE}:
            stock_movements = build_sale_stock_movements(
                shop_id=shop_id,
                entry_id=entry.entry_id,
                lines=proposal.lines,
                items_by_sku=items_by_sku,
                allow_negative_stock=shop.allow_negative_stock,
            )

        audit = AuditLogEntry(
            shop_id=shop_id,
            session_id=session_id,
            actor_user_id=actor_user_id,
            action="commit_transaction",
            resource_id=entry.entry_id,
            approval_id=approval_id,
            confirm_nonce=claims.nonce,
            details={"proposal_id": proposal_id, "total_paise": entry.total_paise},
        )
        committed = await self.repo.commit_proposal_atomic(
            proposal=proposal,
            entry=entry,
            stock_movements=stock_movements,
            new_party_outstanding_paise=entry.balance_after_paise,
            approval_id=approval_id,
            confirm_nonce=claims.nonce,
            audit=audit,
        )

        low_stock_skus: list[str] = []
        for mov in stock_movements:
            item = items_by_sku[mov.sku]
            if mov.stock_after_qty <= item.reorder_level:
                low_stock_skus.append(item.sku)

        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="commit_transaction",
            title="Saved to ledger & updated stock",
            detail=(
                f"Entry {committed.entry_id} saved ({paise_to_rupees_str(committed.total_paise)}). "
                f"New balance: {paise_to_rupees_str(committed.balance_after_paise)}."
            ),
            metadata={"entry_id": committed.entry_id, "low_stock_skus": low_stock_skus},
        )

        inv_id: str | None = None
        inv_num: str | None = None
        wa_status: str | None = None
        if proposal.txn_type != TransactionType.REVERSAL:
            inv_res = await self.send_invoice(
                txn_id=committed.entry_id,
                channel="whatsapp" if auto_send_invoice else "pdf_only",
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
            inv_id = inv_res.invoice_id
            inv_num = inv_res.invoice_number
            wa_status = inv_res.whatsapp_status

        return CommitTransactionResult(
            entry_id=committed.entry_id,
            proposal_id=proposal.proposal_id,
            party_id=committed.party_id,
            party_name=committed.party_name,
            total_paise=committed.total_paise,
            total_display=paise_to_rupees_str(committed.total_paise),
            balance_after_paise=committed.balance_after_paise,
            balance_after_display=paise_to_rupees_str(committed.balance_after_paise),
            low_stock_skus=low_stock_skus,
            invoice_id=inv_id,
            invoice_number=inv_num,
            whatsapp_status=wa_status,
        )

    async def reverse_transaction(
        self,
        *,
        txn_id: str,
        reason: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> ReverseTransactionResult:
        actor = await self._require_shop_actor(shop_id, actor_user_id)
        original = await self.repo.get_ledger_entry(shop_id, txn_id)
        if original is None:
            raise KeyError(f"Unknown transaction {txn_id}")
        party = await self.repo.get_party(shop_id, original.party_id)
        assert party is not None

        reversal = build_reversal_entry(
            original=original,
            party=party,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            session_id=session_id,
            undo_window_seconds=self.settings.undo_window_seconds,
        )
        all_items = await self.repo.list_items(shop_id)
        items_by_sku = {i.sku: i for i in all_items}
        rev_moves: list[StockMovement] = []
        if original.txn_type in {TransactionType.CREDIT_SALE, TransactionType.CASH_SALE}:
            rev_moves = build_reversal_stock_movements(
                shop_id=shop_id,
                reversal_entry_id=reversal.entry_id,
                original_lines=original.lines,
                items_by_sku=items_by_sku,
            )

        safe_reason = sanitize_untrusted_text(reason or "User requested undo", max_len=200)
        audit = AuditLogEntry(
            shop_id=shop_id,
            session_id=session_id,
            actor_user_id=actor.user_id,
            action="reverse_transaction",
            resource_id=reversal.entry_id,
            details={"original_entry_id": original.entry_id, "reason": safe_reason},
        )
        saved_rev = await self.repo.reverse_entry_atomic(
            original_entry_id=original.entry_id,
            reversal_entry=reversal,
            stock_movements=rev_moves,
            new_party_outstanding_paise=reversal.balance_after_paise,
            audit=audit,
        )
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="reverse_transaction",
            title="Reversed ledger entry",
            detail=f"Reversed {original.entry_id}; restored balance to {paise_to_rupees_str(saved_rev.balance_after_paise)}.",
        )
        return ReverseTransactionResult(
            reversal_entry_id=saved_rev.entry_id,
            original_entry_id=original.entry_id,
            party_id=saved_rev.party_id,
            party_name=saved_rev.party_name,
            balance_after_paise=saved_rev.balance_after_paise,
            balance_after_display=paise_to_rupees_str(saved_rev.balance_after_paise),
        )

    async def draft_purchase_order(
        self,
        *,
        sku: str,
        qty: Decimal,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> DraftPurchaseOrderResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        item = await self._resolve_sku(sku=sku, shop_id=shop_id)
        supplier = (
            await self.repo.get_supplier(shop_id, item.supplier_id)
            if item.supplier_id
            else None
        )
        sup_name = supplier.name if supplier else "Default Supplier"
        sup_id = supplier.supplier_id if supplier else "sup_default"
        lang = supplier.language if supplier else "en"
        qty_str = format(qty.normalize(), "f")
        msg = (
            f"Purchase Order Draft for {sup_name}: Please supply {qty_str} {item.unit} "
            f"of {item.name}. (Awaiting owner approval before dispatch)"
        )
        po = PurchaseOrderDraft(
            shop_id=shop_id,
            sku=item.sku,
            item_name=item.name,
            qty=qty,
            unit=item.unit,
            supplier_id=sup_id,
            supplier_name=sup_name,
            message_text=msg,
            language=lang,
        )
        await self.repo.save_po_draft(po)
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="draft_purchase_order",
            title="Drafted supplier purchase order",
            detail=f"PO {po.po_id} for {qty_str} {item.unit} {item.name} -> {sup_name}",
        )
        return DraftPurchaseOrderResult(
            po_id=po.po_id,
            sku=po.sku,
            item_name=po.item_name,
            qty=po.qty,
            unit=po.unit,
            supplier_name=po.supplier_name,
            language=po.language,
            message_text=po.message_text,
            status=po.status,
        )

    async def decide_purchase_order(
        self,
        *,
        shop_id: str,
        po_id: str,
        actor_user_id: str,
        approve: bool,
        note: str = "",
        session_id: str = "default",
    ) -> PurchaseOrderDraft:
        """Approve or reject a pending stock purchase order draft (owner role required)."""
        actor = await self._require_shop_actor(shop_id, actor_user_id)
        if actor.role != Role.OWNER:
            raise PermissionError("Only the shop owner can approve or reject stock orders")
        pos = await self.repo.list_po_drafts(shop_id)
        po = next((p for p in pos if p.po_id == po_id), None)
        if po is None:
            raise KeyError(f"Unknown purchase order {po_id}")
        if po.status != "draft_pending_owner_approval":
            raise ValueError(f"Purchase order already decided ({po.status})")

        po.status = "approved" if approve else "rejected"
        if note.strip():
            po.message_text = f"{po.message_text} | Note: {note.strip()}"
        await self.repo.save_po_draft(po)

        await self.repo.append_audit_log(
            AuditLogEntry(
                shop_id=shop_id,
                session_id=session_id,
                actor_user_id=actor.user_id,
                action="approve_purchase_order" if approve else "reject_purchase_order",
                resource_id=po.po_id,
                details={"sku": po.sku, "qty": str(po.qty), "status": po.status},
            )
        )
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="stock_po_decision",
            title=f"Owner {'approved' if approve else 'rejected'} stock purchase order",
            detail=f"{po.item_name} ({po.qty} {po.unit}) -> {po.supplier_name}",
            actor="human_owner",
            human_approved=approve,
            metadata={"po_id": po.po_id, "sku": po.sku, "status": po.status},
        )
        return po

    async def send_invoice(
        self,
        *,
        txn_id: str,
        channel: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
        caption_override: str | None = None,
        force_resend: bool = False,
        phone_override: str | None = None,
        language_override: str | None = None,
    ) -> SendInvoiceResult:
        await self._require_shop_actor(shop_id, actor_user_id)
        shop = await self.repo.get_shop(shop_id)
        assert shop is not None
        entry = await self.repo.get_ledger_entry(shop_id, txn_id)
        if entry is None:
            raise KeyError(f"Unknown transaction {txn_id}")
        party = await self.repo.get_party(shop_id, entry.party_id)
        assert party is not None

        if phone_override and phone_override.strip():
            clean_phone = sanitize_untrusted_text(phone_override, max_len=24).strip()
            if clean_phone and clean_phone != party.phone:
                party.phone = clean_phone
                await self.repo.upsert_party(party)

        lang = language_override or party.language or shop.default_language
        existing = await self.repo.get_invoice_by_entry(shop_id, txn_id)
        if existing is not None:
            pdf_path = Path(existing.pdf_path)
            if not pdf_path.is_file():
                pdf_path = self.invoice_dir / shop_id / f"{existing.invoice_number}.pdf"
                generate_gst_invoice_pdf(
                    output_path=pdf_path,
                    invoice_number=existing.invoice_number,
                    shop=shop,
                    party=party,
                    entry=entry,
                    language=lang,
                )
                existing.pdf_path = str(pdf_path)

            already_sent = existing.whatsapp_status in {"sent", "delivered", "read"}
            if channel != "whatsapp" or (already_sent and not force_resend):
                return SendInvoiceResult(
                    invoice_id=existing.invoice_id,
                    invoice_number=existing.invoice_number,
                    entry_id=existing.entry_id,
                    channel=channel,
                    whatsapp_status=existing.whatsapp_status,
                    pdf_path=existing.pdf_path,
                )

            if not party.phone:
                existing.whatsapp_status = "generated"
                await self.repo.save_invoice(existing)
                return SendInvoiceResult(
                    invoice_id=existing.invoice_id,
                    invoice_number=existing.invoice_number,
                    entry_id=existing.entry_id,
                    channel=channel,
                    whatsapp_status=existing.whatsapp_status,
                    pdf_path=existing.pdf_path,
                )

            if caption_override:
                caption = caption_override
            else:
                composed = await compose_invoice_caption(
                    shop_name=shop.name,
                    customer_name=party.name,
                    invoice_number=existing.invoice_number,
                    total_paise=entry.total_paise,
                    new_balance_paise=party.outstanding_paise,
                    language=lang,
                    settings=self.settings,
                )
                caption = composed.caption

            receipt = await self.messaging.send_invoice_document(
                customer_phone=party.phone,
                invoice_number=existing.invoice_number,
                caption=caption,
                pdf_path=pdf_path,
            )
            existing.whatsapp_message_id = receipt.message_id
            existing.whatsapp_status = receipt.status
            await self.repo.save_invoice(existing)
            await self._record_event(
                shop_id=shop_id,
                session_id=session_id,
                step_type="send_invoice",
                title="Sent GST invoice on WhatsApp",
                detail=f"Invoice #{existing.invoice_number} ({receipt.status}) sent via whatsapp",
                metadata={"invoice_id": existing.invoice_id, "invoice_number": existing.invoice_number},
            )
            return SendInvoiceResult(
                invoice_id=existing.invoice_id,
                invoice_number=existing.invoice_number,
                entry_id=existing.entry_id,
                channel=channel,
                whatsapp_status=existing.whatsapp_status,
                pdf_path=existing.pdf_path,
            )

        invoice_number = await self.repo.next_invoice_number(shop_id)
        pdf_path = self.invoice_dir / shop_id / f"{invoice_number}.pdf"
        generate_gst_invoice_pdf(
            output_path=pdf_path,
            invoice_number=invoice_number,
            shop=shop,
            party=party,
            entry=entry,
            language=lang,
        )

        if caption_override:
            caption = caption_override
        else:
            composed = await compose_invoice_caption(
                shop_name=shop.name,
                customer_name=party.name,
                invoice_number=invoice_number,
                total_paise=entry.total_paise,
                new_balance_paise=party.outstanding_paise,
                language=lang,
                settings=self.settings,
            )
            caption = composed.caption

        wa_msg_id = ""
        wa_status = "generated"
        if channel == "whatsapp" and party.phone:
            receipt = await self.messaging.send_invoice_document(
                customer_phone=party.phone,
                invoice_number=invoice_number,
                caption=caption,
                pdf_path=pdf_path,
            )
            wa_msg_id = receipt.message_id
            wa_status = receipt.status

        inv = InvoiceRecord(
            shop_id=shop_id,
            entry_id=entry.entry_id,
            party_id=party.party_id,
            invoice_number=invoice_number,
            total_paise=entry.total_paise,
            pdf_path=str(pdf_path),
            whatsapp_message_id=wa_msg_id,
            whatsapp_status=wa_status,
            language=lang or "en",
        )
        await self.repo.save_invoice(inv)
        await self._record_event(
            shop_id=shop_id,
            session_id=session_id,
            step_type="send_invoice",
            title="Generated & sent GST invoice",
            detail=f"Invoice #{invoice_number} ({wa_status}) sent via {channel}",
            metadata={"invoice_id": inv.invoice_id, "invoice_number": invoice_number},
        )
        return SendInvoiceResult(
            invoice_id=inv.invoice_id,
            invoice_number=inv.invoice_number,
            entry_id=inv.entry_id,
            channel=channel,
            whatsapp_status=inv.whatsapp_status,
            pdf_path=inv.pdf_path,
        )

    async def get_workflow_timeline(
        self,
        *,
        session_id: str,
        shop_id: str,
        actor_user_id: str,
    ) -> list[SessionEvent]:
        await self._require_shop_actor(shop_id, actor_user_id)
        return await self.repo.list_session_events(shop_id, session_id)
