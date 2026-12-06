"""In-memory repository implementation for unit/integration tests and fast offline dev."""
import asyncio

from ledgerai.domain.models import (
    ApprovalRecord,
    ApprovalStatus,
    AuditLogEntry,
    InvoiceRecord,
    Item,
    LedgerEntry,
    Party,
    Proposal,
    PurchaseOrderDraft,
    SessionEvent,
    Shop,
    StockMovement,
    Supplier,
    User,
    phones_match,
)
from ledgerai.repositories.base import LedgerRepository


class InMemoryLedgerRepository(LedgerRepository):
    """Thread/async-safe in-memory implementation of LedgerRepository."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.shops: dict[str, Shop] = {}
        self.users: dict[str, User] = {}
        self.parties: dict[tuple[str, str], Party] = {}
        self.items: dict[tuple[str, str], Item] = {}
        self.suppliers: dict[tuple[str, str], Supplier] = {}
        self.proposals: dict[tuple[str, str], Proposal] = {}
        self.ledger_entries: dict[tuple[str, str], LedgerEntry] = {}
        self.stock_movements: list[StockMovement] = []
        self.approvals: dict[tuple[str, str], ApprovalRecord] = {}
        self.invoices: dict[tuple[str, str], InvoiceRecord] = {}
        self.po_drafts: dict[tuple[str, str], PurchaseOrderDraft] = {}
        self.session_events: list[SessionEvent] = []
        self.audit_logs: list[AuditLogEntry] = []
        self.consumed_nonces: set[str] = set()

    async def get_shop(self, shop_id: str) -> Shop | None:
        s = self.shops.get(shop_id)
        return s.model_copy(deep=True) if s else None

    async def upsert_shop(self, shop: Shop) -> Shop:
        self.shops[shop.shop_id] = shop.model_copy(deep=True)
        return shop

    async def get_shop_by_invite_code(self, invite_code: str) -> Shop | None:
        code = invite_code.strip().replace("-", "").upper()
        if not code:
            return None
        for s in self.shops.values():
            if s.invite_code.strip().replace("-", "").upper() == code:
                return s.model_copy(deep=True)
        return None

    async def get_user(self, user_id: str) -> User | None:
        u = self.users.get(user_id)
        return u.model_copy(deep=True) if u else None

    async def get_user_by_phone(self, shop_id: str, phone: str) -> User | None:
        for u in self.users.values():
            if u.shop_id == shop_id and phones_match(u.phone, phone):
                return u.model_copy(deep=True)
        return None

    async def find_user_by_phone(self, phone: str) -> User | None:
        for u in self.users.values():
            if phones_match(u.phone, phone):
                return u.model_copy(deep=True)
        return None

    async def find_user_by_email(self, email: str) -> User | None:
        target = email.strip().lower()
        if not target:
            return None
        for u in self.users.values():
            if u.email.strip().lower() == target:
                return u.model_copy(deep=True)
        return None

    async def list_shop_users(self, shop_id: str) -> list[User]:
        users = [u.model_copy(deep=True) for u in self.users.values() if u.shop_id == shop_id]
        users.sort(key=lambda u: (0 if u.role.value == "owner" else 1, u.name.lower()))
        return users

    async def upsert_user(self, user: User) -> User:
        self.users[user.user_id] = user.model_copy(deep=True)
        return user

    async def list_parties(self, shop_id: str) -> list[Party]:
        return [
            p.model_copy(deep=True)
            for (sid, _), p in self.parties.items()
            if sid == shop_id
        ]

    async def get_party(self, shop_id: str, party_id: str) -> Party | None:
        p = self.parties.get((shop_id, party_id))
        return p.model_copy(deep=True) if p else None

    async def upsert_party(self, party: Party) -> Party:
        self.parties[(party.shop_id, party.party_id)] = party.model_copy(deep=True)
        return party

    async def list_items(self, shop_id: str) -> list[Item]:
        return [
            i.model_copy(deep=True)
            for (sid, _), i in self.items.items()
            if sid == shop_id
        ]

    async def get_item(self, shop_id: str, sku: str) -> Item | None:
        i = self.items.get((shop_id, sku))
        return i.model_copy(deep=True) if i else None

    async def upsert_item(self, item: Item) -> Item:
        self.items[(item.shop_id, item.sku)] = item.model_copy(deep=True)
        return item

    async def list_suppliers(self, shop_id: str) -> list[Supplier]:
        return [
            s.model_copy(deep=True)
            for (sid, _), s in self.suppliers.items()
            if sid == shop_id
        ]

    async def get_supplier(self, shop_id: str, supplier_id: str) -> Supplier | None:
        s = self.suppliers.get((shop_id, supplier_id))
        return s.model_copy(deep=True) if s else None

    async def upsert_supplier(self, supplier: Supplier) -> Supplier:
        self.suppliers[(supplier.shop_id, supplier.supplier_id)] = supplier.model_copy(deep=True)
        return supplier

    async def save_proposal(self, proposal: Proposal) -> Proposal:
        self.proposals[(proposal.shop_id, proposal.proposal_id)] = proposal.model_copy(deep=True)
        return proposal

    async def get_proposal(self, shop_id: str, proposal_id: str) -> Proposal | None:
        p = self.proposals.get((shop_id, proposal_id))
        return p.model_copy(deep=True) if p else None

    async def list_ledger_entries(
        self, shop_id: str, party_id: str | None = None, limit: int = 50
    ) -> list[LedgerEntry]:
        entries = [
            e.model_copy(deep=True)
            for (sid, _), e in self.ledger_entries.items()
            if sid == shop_id and (party_id is None or e.party_id == party_id)
        ]
        entries.sort(key=lambda e: e.created_at, reverse=True)
        return entries[:limit]

    async def get_ledger_entry(self, shop_id: str, entry_id: str) -> LedgerEntry | None:
        e = self.ledger_entries.get((shop_id, entry_id))
        return e.model_copy(deep=True) if e else None

    async def get_ledger_by_idempotency(
        self, shop_id: str, idempotency_key: str
    ) -> LedgerEntry | None:
        for (sid, _), e in self.ledger_entries.items():
            if sid == shop_id and e.idempotency_key == idempotency_key:
                return e.model_copy(deep=True)
        return None

    async def commit_proposal_atomic(
        self,
        *,
        proposal: Proposal,
        entry: LedgerEntry,
        stock_movements: list[StockMovement],
        new_party_outstanding_paise: int,
        approval_id: str | None,
        confirm_nonce: str,
        audit: AuditLogEntry,
    ) -> LedgerEntry:
        async with self._lock:
            existing = await self.get_ledger_by_idempotency(proposal.shop_id, entry.idempotency_key)
            if existing is not None:
                return existing

            if confirm_nonce in self.consumed_nonces:
                raise PermissionError("confirm_token nonce already consumed")

            self.consumed_nonces.add(confirm_nonce)
            self.ledger_entries[(entry.shop_id, entry.entry_id)] = entry.model_copy(deep=True)

            party = self.parties[(proposal.shop_id, proposal.party_id)]
            party.outstanding_paise = new_party_outstanding_paise

            for mov in stock_movements:
                self.stock_movements.append(mov.model_copy(deep=True))
                item = self.items[(proposal.shop_id, mov.sku)]
                item.stock_qty = mov.stock_after_qty

            stored_prop = self.proposals[(proposal.shop_id, proposal.proposal_id)]
            stored_prop.committed = True

            if approval_id:
                apr = self.approvals[(proposal.shop_id, approval_id)]
                apr.consumed = True

            self.audit_logs.append(audit.model_copy(deep=True))
            return entry

    async def reverse_entry_atomic(
        self,
        *,
        original_entry_id: str,
        reversal_entry: LedgerEntry,
        stock_movements: list[StockMovement],
        new_party_outstanding_paise: int,
        audit: AuditLogEntry,
    ) -> LedgerEntry:
        async with self._lock:
            orig = self.ledger_entries[(reversal_entry.shop_id, original_entry_id)]
            if orig.reversed_by_entry_id is not None:
                existing_rev = self.ledger_entries.get(
                    (reversal_entry.shop_id, orig.reversed_by_entry_id)
                )
                if existing_rev:
                    return existing_rev.model_copy(deep=True)
                raise ValueError("Entry already reversed")

            orig.reversed_by_entry_id = reversal_entry.entry_id
            self.ledger_entries[(reversal_entry.shop_id, reversal_entry.entry_id)] = (
                reversal_entry.model_copy(deep=True)
            )
            party = self.parties[(reversal_entry.shop_id, reversal_entry.party_id)]
            party.outstanding_paise = new_party_outstanding_paise

            for mov in stock_movements:
                self.stock_movements.append(mov.model_copy(deep=True))
                item = self.items[(reversal_entry.shop_id, mov.sku)]
                item.stock_qty = mov.stock_after_qty

            self.audit_logs.append(audit.model_copy(deep=True))
            return reversal_entry

    async def save_approval(self, approval: ApprovalRecord) -> ApprovalRecord:
        self.approvals[(approval.shop_id, approval.approval_id)] = approval.model_copy(deep=True)
        return approval

    async def get_approval(self, shop_id: str, approval_id: str) -> ApprovalRecord | None:
        a = self.approvals.get((shop_id, approval_id))
        return a.model_copy(deep=True) if a else None

    async def find_approval_by_id(self, approval_id: str) -> ApprovalRecord | None:
        for (_sid, aid), a in self.approvals.items():
            if aid == approval_id:
                return a.model_copy(deep=True)
        return None

    async def get_approval_by_proposal(
        self, shop_id: str, proposal_id: str
    ) -> ApprovalRecord | None:
        matches = [
            a.model_copy(deep=True)
            for (sid, _), a in self.approvals.items()
            if sid == shop_id and a.proposal_id == proposal_id
        ]
        if not matches:
            return None
        matches.sort(key=lambda a: a.created_at, reverse=True)
        return matches[0]

    async def list_approvals(
        self, shop_id: str, status: ApprovalStatus | None = None
    ) -> list[ApprovalRecord]:
        items = [
            a.model_copy(deep=True)
            for (sid, _), a in self.approvals.items()
            if sid == shop_id and (status is None or a.status == status)
        ]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items

    async def next_invoice_number(self, shop_id: str) -> str:
        async with self._lock:
            shop = self.shops[shop_id]
            num = shop.next_invoice_seq
            shop.next_invoice_seq += 1
            return f"{shop.invoice_prefix}-{num:04d}"

    async def save_invoice(self, invoice: InvoiceRecord) -> InvoiceRecord:
        self.invoices[(invoice.shop_id, invoice.invoice_id)] = invoice.model_copy(deep=True)
        return invoice

    async def get_invoice_by_entry(self, shop_id: str, entry_id: str) -> InvoiceRecord | None:
        for (sid, _), inv in self.invoices.items():
            if sid == shop_id and inv.entry_id == entry_id:
                return inv.model_copy(deep=True)
        return None

    async def get_invoice(self, shop_id: str, invoice_id: str) -> InvoiceRecord | None:
        inv = self.invoices.get((shop_id, invoice_id))
        return inv.model_copy(deep=True) if inv else None

    async def find_invoice_by_whatsapp_message_id(
        self, message_id: str
    ) -> InvoiceRecord | None:
        if not message_id:
            return None
        for inv in self.invoices.values():
            if inv.whatsapp_message_id == message_id:
                return inv.model_copy(deep=True)
        return None

    async def save_po_draft(self, po: PurchaseOrderDraft) -> PurchaseOrderDraft:
        self.po_drafts[(po.shop_id, po.po_id)] = po.model_copy(deep=True)
        return po

    async def list_po_drafts(self, shop_id: str) -> list[PurchaseOrderDraft]:
        items = [
            p.model_copy(deep=True)
            for (sid, _), p in self.po_drafts.items()
            if sid == shop_id
        ]
        items.sort(key=lambda p: p.created_at, reverse=True)
        return items

    async def append_session_event(self, event: SessionEvent) -> SessionEvent:
        self.session_events.append(event.model_copy(deep=True))
        return event

    async def list_session_events(self, shop_id: str, session_id: str) -> list[SessionEvent]:
        evts = [
            e.model_copy(deep=True)
            for e in self.session_events
            if e.shop_id == shop_id and e.session_id == session_id
        ]
        evts.sort(key=lambda e: e.created_at)
        return evts

    async def append_audit_log(self, entry: AuditLogEntry) -> AuditLogEntry:
        self.audit_logs.append(entry.model_copy(deep=True))
        return entry

    async def list_audit_logs(self, shop_id: str, limit: int = 50) -> list[AuditLogEntry]:
        logs = [a.model_copy(deep=True) for a in self.audit_logs if a.shop_id == shop_id]
        logs.sort(key=lambda a: a.created_at, reverse=True)
        return logs[:limit]

    async def is_nonce_consumed(self, nonce: str) -> bool:
        return nonce in self.consumed_nonces

    async def get_consumed_nonces(self) -> set[str]:
        return set(self.consumed_nonces)
