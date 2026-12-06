"""Abstract repository interface for LedgerAI persistence (In-memory, SQLite, Firestore)."""
from abc import ABC, abstractmethod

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
)


class LedgerRepository(ABC):
    """Unified async repository interface for all LedgerAI domain entities."""

    @abstractmethod
    async def get_shop(self, shop_id: str) -> Shop | None: ...

    @abstractmethod
    async def upsert_shop(self, shop: Shop) -> Shop: ...

    @abstractmethod
    async def get_shop_by_invite_code(self, invite_code: str) -> Shop | None: ...

    @abstractmethod
    async def get_user(self, user_id: str) -> User | None: ...

    @abstractmethod
    async def get_user_by_phone(self, shop_id: str, phone: str) -> User | None: ...

    @abstractmethod
    async def find_user_by_phone(self, phone: str) -> User | None: ...

    @abstractmethod
    async def find_user_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def list_shop_users(self, shop_id: str) -> list[User]: ...

    @abstractmethod
    async def upsert_user(self, user: User) -> User: ...

    @abstractmethod
    async def list_parties(self, shop_id: str) -> list[Party]: ...

    @abstractmethod
    async def get_party(self, shop_id: str, party_id: str) -> Party | None: ...

    @abstractmethod
    async def upsert_party(self, party: Party) -> Party: ...

    @abstractmethod
    async def list_items(self, shop_id: str) -> list[Item]: ...

    @abstractmethod
    async def get_item(self, shop_id: str, sku: str) -> Item | None: ...

    @abstractmethod
    async def upsert_item(self, item: Item) -> Item: ...

    @abstractmethod
    async def list_suppliers(self, shop_id: str) -> list[Supplier]: ...

    @abstractmethod
    async def get_supplier(self, shop_id: str, supplier_id: str) -> Supplier | None: ...

    @abstractmethod
    async def upsert_supplier(self, supplier: Supplier) -> Supplier: ...

    @abstractmethod
    async def save_proposal(self, proposal: Proposal) -> Proposal: ...

    @abstractmethod
    async def get_proposal(self, shop_id: str, proposal_id: str) -> Proposal | None: ...

    @abstractmethod
    async def list_ledger_entries(
        self, shop_id: str, party_id: str | None = None, limit: int = 50
    ) -> list[LedgerEntry]: ...

    @abstractmethod
    async def get_ledger_entry(self, shop_id: str, entry_id: str) -> LedgerEntry | None: ...

    @abstractmethod
    async def get_ledger_by_idempotency(
        self, shop_id: str, idempotency_key: str
    ) -> LedgerEntry | None: ...

    @abstractmethod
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
    ) -> LedgerEntry: ...

    @abstractmethod
    async def reverse_entry_atomic(
        self,
        *,
        original_entry_id: str,
        reversal_entry: LedgerEntry,
        stock_movements: list[StockMovement],
        new_party_outstanding_paise: int,
        audit: AuditLogEntry,
    ) -> LedgerEntry: ...

    @abstractmethod
    async def save_approval(self, approval: ApprovalRecord) -> ApprovalRecord: ...

    @abstractmethod
    async def get_approval(self, shop_id: str, approval_id: str) -> ApprovalRecord | None: ...

    @abstractmethod
    async def find_approval_by_id(self, approval_id: str) -> ApprovalRecord | None: ...

    @abstractmethod
    async def get_approval_by_proposal(
        self, shop_id: str, proposal_id: str
    ) -> ApprovalRecord | None: ...

    @abstractmethod
    async def list_approvals(
        self, shop_id: str, status: ApprovalStatus | None = None
    ) -> list[ApprovalRecord]: ...

    @abstractmethod
    async def next_invoice_number(self, shop_id: str) -> str: ...

    @abstractmethod
    async def save_invoice(self, invoice: InvoiceRecord) -> InvoiceRecord: ...

    @abstractmethod
    async def get_invoice_by_entry(self, shop_id: str, entry_id: str) -> InvoiceRecord | None: ...

    @abstractmethod
    async def get_invoice(self, shop_id: str, invoice_id: str) -> InvoiceRecord | None: ...

    @abstractmethod
    async def find_invoice_by_whatsapp_message_id(
        self, message_id: str
    ) -> InvoiceRecord | None: ...

    @abstractmethod
    async def save_po_draft(self, po: PurchaseOrderDraft) -> PurchaseOrderDraft: ...

    @abstractmethod
    async def list_po_drafts(self, shop_id: str) -> list[PurchaseOrderDraft]: ...

    @abstractmethod
    async def append_session_event(self, event: SessionEvent) -> SessionEvent: ...

    @abstractmethod
    async def list_session_events(self, shop_id: str, session_id: str) -> list[SessionEvent]: ...

    @abstractmethod
    async def append_audit_log(self, entry: AuditLogEntry) -> AuditLogEntry: ...

    @abstractmethod
    async def list_audit_logs(self, shop_id: str, limit: int = 50) -> list[AuditLogEntry]: ...

    @abstractmethod
    async def is_nonce_consumed(self, nonce: str) -> bool: ...

    @abstractmethod
    async def get_consumed_nonces(self) -> set[str]: ...
