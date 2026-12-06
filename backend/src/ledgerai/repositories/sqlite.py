"""SQLite persistence implementation of LedgerRepository for local durable dev."""
import asyncio
import sqlite3
from pathlib import Path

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


class SqliteLedgerRepository(LedgerRepository):
    """Durable SQLite-backed implementation of LedgerRepository."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = str(db_path)
        self._lock = asyncio.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS shops (
                    shop_id TEXT PRIMARY KEY,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    shop_id TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS parties (
                    shop_id TEXT NOT NULL,
                    party_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, party_id)
                );
                CREATE TABLE IF NOT EXISTS items (
                    shop_id TEXT NOT NULL,
                    sku TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, sku)
                );
                CREATE TABLE IF NOT EXISTS suppliers (
                    shop_id TEXT NOT NULL,
                    supplier_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, supplier_id)
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    shop_id TEXT NOT NULL,
                    proposal_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, proposal_id)
                );
                CREATE TABLE IF NOT EXISTS ledger_entries (
                    shop_id TEXT NOT NULL,
                    entry_id TEXT NOT NULL,
                    party_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, entry_id)
                );
                CREATE TABLE IF NOT EXISTS stock_movements (
                    movement_id TEXT PRIMARY KEY,
                    shop_id TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    shop_id TEXT NOT NULL,
                    approval_id TEXT NOT NULL,
                    proposal_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, approval_id)
                );
                CREATE TABLE IF NOT EXISTS invoices (
                    shop_id TEXT NOT NULL,
                    invoice_id TEXT NOT NULL,
                    entry_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, invoice_id)
                );
                CREATE TABLE IF NOT EXISTS po_drafts (
                    shop_id TEXT NOT NULL,
                    po_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL,
                    PRIMARY KEY (shop_id, po_id)
                );
                CREATE TABLE IF NOT EXISTS session_events (
                    event_id TEXT PRIMARY KEY,
                    shop_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_logs (
                    audit_id TEXT PRIMARY KEY,
                    shop_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS consumed_nonces (
                    nonce TEXT PRIMARY KEY
                );
                """
            )

    async def get_shop(self, shop_id: str) -> Shop | None:
        with self._connect() as conn:
            row = conn.execute("SELECT data FROM shops WHERE shop_id = ?", (shop_id,)).fetchone()
            return Shop.model_validate_json(row["data"]) if row else None

    async def upsert_shop(self, shop: Shop) -> Shop:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO shops (shop_id, data) VALUES (?, ?)",
                (shop.shop_id, shop.model_dump_json()),
            )
        return shop

    async def get_shop_by_invite_code(self, invite_code: str) -> Shop | None:
        code = invite_code.strip().replace("-", "").upper()
        if not code:
            return None
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM shops").fetchall()
            for r in rows:
                s = Shop.model_validate_json(r["data"])
                if s.invite_code.strip().replace("-", "").upper() == code:
                    return s
        return None

    async def get_user(self, user_id: str) -> User | None:
        with self._connect() as conn:
            row = conn.execute("SELECT data FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return User.model_validate_json(row["data"]) if row else None

    async def get_user_by_phone(self, shop_id: str, phone: str) -> User | None:
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM users WHERE shop_id = ?", (shop_id,)).fetchall()
            for r in rows:
                u = User.model_validate_json(r["data"])
                if phones_match(u.phone, phone):
                    return u
        return None

    async def find_user_by_phone(self, phone: str) -> User | None:
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM users").fetchall()
            for r in rows:
                u = User.model_validate_json(r["data"])
                if phones_match(u.phone, phone):
                    return u
        return None

    async def find_user_by_email(self, email: str) -> User | None:
        target = email.strip().lower()
        if not target:
            return None
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM users").fetchall()
            for r in rows:
                u = User.model_validate_json(r["data"])
                if u.email.strip().lower() == target:
                    return u
        return None

    async def list_shop_users(self, shop_id: str) -> list[User]:
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM users WHERE shop_id = ?", (shop_id,)).fetchall()
            users = [User.model_validate_json(r["data"]) for r in rows]
        users.sort(key=lambda u: (0 if u.role.value == "owner" else 1, u.name.lower()))
        return users

    async def upsert_user(self, user: User) -> User:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO users (user_id, shop_id, phone, data) VALUES (?, ?, ?, ?)",
                (user.user_id, user.shop_id, user.phone, user.model_dump_json()),
            )
        return user

    async def list_parties(self, shop_id: str) -> list[Party]:
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM parties WHERE shop_id = ?", (shop_id,)).fetchall()
            return [Party.model_validate_json(r["data"]) for r in rows]

    async def get_party(self, shop_id: str, party_id: str) -> Party | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM parties WHERE shop_id = ? AND party_id = ?",
                (shop_id, party_id),
            ).fetchone()
            return Party.model_validate_json(row["data"]) if row else None

    async def upsert_party(self, party: Party) -> Party:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO parties (shop_id, party_id, data) VALUES (?, ?, ?)",
                (party.shop_id, party.party_id, party.model_dump_json()),
            )
        return party

    async def list_items(self, shop_id: str) -> list[Item]:
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM items WHERE shop_id = ?", (shop_id,)).fetchall()
            return [Item.model_validate_json(r["data"]) for r in rows]

    async def get_item(self, shop_id: str, sku: str) -> Item | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM items WHERE shop_id = ? AND sku = ?", (shop_id, sku)
            ).fetchone()
            return Item.model_validate_json(row["data"]) if row else None

    async def upsert_item(self, item: Item) -> Item:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO items (shop_id, sku, data) VALUES (?, ?, ?)",
                (item.shop_id, item.sku, item.model_dump_json()),
            )
        return item

    async def list_suppliers(self, shop_id: str) -> list[Supplier]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM suppliers WHERE shop_id = ?", (shop_id,)
            ).fetchall()
            return [Supplier.model_validate_json(r["data"]) for r in rows]

    async def get_supplier(self, shop_id: str, supplier_id: str) -> Supplier | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM suppliers WHERE shop_id = ? AND supplier_id = ?",
                (shop_id, supplier_id),
            ).fetchone()
            return Supplier.model_validate_json(row["data"]) if row else None

    async def upsert_supplier(self, supplier: Supplier) -> Supplier:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO suppliers (shop_id, supplier_id, data) VALUES (?, ?, ?)",
                (supplier.shop_id, supplier.supplier_id, supplier.model_dump_json()),
            )
        return supplier

    async def save_proposal(self, proposal: Proposal) -> Proposal:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO proposals (shop_id, proposal_id, data) VALUES (?, ?, ?)",
                (proposal.shop_id, proposal.proposal_id, proposal.model_dump_json()),
            )
        return proposal

    async def get_proposal(self, shop_id: str, proposal_id: str) -> Proposal | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM proposals WHERE shop_id = ? AND proposal_id = ?",
                (shop_id, proposal_id),
            ).fetchone()
            return Proposal.model_validate_json(row["data"]) if row else None

    async def list_ledger_entries(
        self, shop_id: str, party_id: str | None = None, limit: int = 50
    ) -> list[LedgerEntry]:
        with self._connect() as conn:
            if party_id is None:
                rows = conn.execute(
                    "SELECT data FROM ledger_entries WHERE shop_id = ? ORDER BY created_at DESC LIMIT ?",
                    (shop_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT data FROM ledger_entries WHERE shop_id = ? AND party_id = ? ORDER BY created_at DESC LIMIT ?",
                    (shop_id, party_id, limit),
                ).fetchall()
            return [LedgerEntry.model_validate_json(r["data"]) for r in rows]

    async def get_ledger_entry(self, shop_id: str, entry_id: str) -> LedgerEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM ledger_entries WHERE shop_id = ? AND entry_id = ?",
                (shop_id, entry_id),
            ).fetchone()
            return LedgerEntry.model_validate_json(row["data"]) if row else None

    async def get_ledger_by_idempotency(
        self, shop_id: str, idempotency_key: str
    ) -> LedgerEntry | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM ledger_entries WHERE shop_id = ? AND idempotency_key = ?",
                (shop_id, idempotency_key),
            ).fetchone()
            return LedgerEntry.model_validate_json(row["data"]) if row else None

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

            with self._connect() as conn:
                if conn.execute(
                    "SELECT 1 FROM consumed_nonces WHERE nonce = ?", (confirm_nonce,)
                ).fetchone():
                    raise PermissionError("confirm_token nonce already consumed")

                conn.execute("INSERT INTO consumed_nonces (nonce) VALUES (?)", (confirm_nonce,))
                conn.execute(
                    "INSERT INTO ledger_entries (shop_id, entry_id, party_id, idempotency_key, created_at, data) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        entry.shop_id,
                        entry.entry_id,
                        entry.party_id,
                        entry.idempotency_key,
                        entry.created_at.isoformat(),
                        entry.model_dump_json(),
                    ),
                )

                p_row = conn.execute(
                    "SELECT data FROM parties WHERE shop_id = ? AND party_id = ?",
                    (proposal.shop_id, proposal.party_id),
                ).fetchone()
                party = Party.model_validate_json(p_row["data"])
                party.outstanding_paise = new_party_outstanding_paise
                conn.execute(
                    "UPDATE parties SET data = ? WHERE shop_id = ? AND party_id = ?",
                    (party.model_dump_json(), proposal.shop_id, proposal.party_id),
                )

                for mov in stock_movements:
                    conn.execute(
                        "INSERT INTO stock_movements (movement_id, shop_id, data) VALUES (?, ?, ?)",
                        (mov.movement_id, mov.shop_id, mov.model_dump_json()),
                    )
                    i_row = conn.execute(
                        "SELECT data FROM items WHERE shop_id = ? AND sku = ?",
                        (proposal.shop_id, mov.sku),
                    ).fetchone()
                    item = Item.model_validate_json(i_row["data"])
                    item.stock_qty = mov.stock_after_qty
                    conn.execute(
                        "UPDATE items SET data = ? WHERE shop_id = ? AND sku = ?",
                        (item.model_dump_json(), proposal.shop_id, mov.sku),
                    )

                prop_row = conn.execute(
                    "SELECT data FROM proposals WHERE shop_id = ? AND proposal_id = ?",
                    (proposal.shop_id, proposal.proposal_id),
                ).fetchone()
                stored_prop = Proposal.model_validate_json(prop_row["data"])
                stored_prop.committed = True
                conn.execute(
                    "UPDATE proposals SET data = ? WHERE shop_id = ? AND proposal_id = ?",
                    (stored_prop.model_dump_json(), proposal.shop_id, proposal.proposal_id),
                )

                if approval_id:
                    apr_row = conn.execute(
                        "SELECT data FROM approvals WHERE shop_id = ? AND approval_id = ?",
                        (proposal.shop_id, approval_id),
                    ).fetchone()
                    apr = ApprovalRecord.model_validate_json(apr_row["data"])
                    apr.consumed = True
                    conn.execute(
                        "UPDATE approvals SET data = ? WHERE shop_id = ? AND approval_id = ?",
                        (apr.model_dump_json(), proposal.shop_id, approval_id),
                    )

                conn.execute(
                    "INSERT INTO audit_logs (audit_id, shop_id, created_at, data) VALUES (?, ?, ?, ?)",
                    (audit.audit_id, audit.shop_id, audit.created_at.isoformat(), audit.model_dump_json()),
                )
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
            with self._connect() as conn:
                orig_row = conn.execute(
                    "SELECT data FROM ledger_entries WHERE shop_id = ? AND entry_id = ?",
                    (reversal_entry.shop_id, original_entry_id),
                ).fetchone()
                orig = LedgerEntry.model_validate_json(orig_row["data"])
                if orig.reversed_by_entry_id is not None:
                    existing = await self.get_ledger_entry(
                        reversal_entry.shop_id, orig.reversed_by_entry_id
                    )
                    if existing:
                        return existing
                    raise ValueError("Entry already reversed")

                orig.reversed_by_entry_id = reversal_entry.entry_id
                conn.execute(
                    "UPDATE ledger_entries SET data = ? WHERE shop_id = ? AND entry_id = ?",
                    (orig.model_dump_json(), reversal_entry.shop_id, original_entry_id),
                )
                conn.execute(
                    "INSERT INTO ledger_entries (shop_id, entry_id, party_id, idempotency_key, created_at, data) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        reversal_entry.shop_id,
                        reversal_entry.entry_id,
                        reversal_entry.party_id,
                        reversal_entry.idempotency_key,
                        reversal_entry.created_at.isoformat(),
                        reversal_entry.model_dump_json(),
                    ),
                )
                p_row = conn.execute(
                    "SELECT data FROM parties WHERE shop_id = ? AND party_id = ?",
                    (reversal_entry.shop_id, reversal_entry.party_id),
                ).fetchone()
                party = Party.model_validate_json(p_row["data"])
                party.outstanding_paise = new_party_outstanding_paise
                conn.execute(
                    "UPDATE parties SET data = ? WHERE shop_id = ? AND party_id = ?",
                    (party.model_dump_json(), reversal_entry.shop_id, reversal_entry.party_id),
                )

                for mov in stock_movements:
                    conn.execute(
                        "INSERT INTO stock_movements (movement_id, shop_id, data) VALUES (?, ?, ?)",
                        (mov.movement_id, mov.shop_id, mov.model_dump_json()),
                    )
                    i_row = conn.execute(
                        "SELECT data FROM items WHERE shop_id = ? AND sku = ?",
                        (reversal_entry.shop_id, mov.sku),
                    ).fetchone()
                    item = Item.model_validate_json(i_row["data"])
                    item.stock_qty = mov.stock_after_qty
                    conn.execute(
                        "UPDATE items SET data = ? WHERE shop_id = ? AND sku = ?",
                        (item.model_dump_json(), reversal_entry.shop_id, mov.sku),
                    )

                conn.execute(
                    "INSERT INTO audit_logs (audit_id, shop_id, created_at, data) VALUES (?, ?, ?, ?)",
                    (audit.audit_id, audit.shop_id, audit.created_at.isoformat(), audit.model_dump_json()),
                )
            return reversal_entry

    async def save_approval(self, approval: ApprovalRecord) -> ApprovalRecord:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO approvals (shop_id, approval_id, proposal_id, status, created_at, data) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    approval.shop_id,
                    approval.approval_id,
                    approval.proposal_id,
                    approval.status.value,
                    approval.created_at.isoformat(),
                    approval.model_dump_json(),
                ),
            )
        return approval

    async def get_approval(self, shop_id: str, approval_id: str) -> ApprovalRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM approvals WHERE shop_id = ? AND approval_id = ?",
                (shop_id, approval_id),
            ).fetchone()
            return ApprovalRecord.model_validate_json(row["data"]) if row else None

    async def find_approval_by_id(self, approval_id: str) -> ApprovalRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM approvals WHERE approval_id = ? LIMIT 1",
                (approval_id,),
            ).fetchone()
            return ApprovalRecord.model_validate_json(row["data"]) if row else None

    async def get_approval_by_proposal(
        self, shop_id: str, proposal_id: str
    ) -> ApprovalRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM approvals WHERE shop_id = ? AND proposal_id = ? ORDER BY created_at DESC LIMIT 1",
                (shop_id, proposal_id),
            ).fetchone()
            return ApprovalRecord.model_validate_json(row["data"]) if row else None

    async def list_approvals(
        self, shop_id: str, status: ApprovalStatus | None = None
    ) -> list[ApprovalRecord]:
        with self._connect() as conn:
            if status is None:
                rows = conn.execute(
                    "SELECT data FROM approvals WHERE shop_id = ? ORDER BY created_at DESC",
                    (shop_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT data FROM approvals WHERE shop_id = ? AND status = ? ORDER BY created_at DESC",
                    (shop_id, status.value),
                ).fetchall()
            return [ApprovalRecord.model_validate_json(r["data"]) for r in rows]

    async def next_invoice_number(self, shop_id: str) -> str:
        async with self._lock:
            shop = await self.get_shop(shop_id)
            assert shop is not None
            num = shop.next_invoice_seq
            shop.next_invoice_seq += 1
            await self.upsert_shop(shop)
            return f"{shop.invoice_prefix}-{num:04d}"

    async def save_invoice(self, invoice: InvoiceRecord) -> InvoiceRecord:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO invoices (shop_id, invoice_id, entry_id, data) VALUES (?, ?, ?, ?)",
                (invoice.shop_id, invoice.invoice_id, invoice.entry_id, invoice.model_dump_json()),
            )
        return invoice

    async def get_invoice_by_entry(self, shop_id: str, entry_id: str) -> InvoiceRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM invoices WHERE shop_id = ? AND entry_id = ?",
                (shop_id, entry_id),
            ).fetchone()
            return InvoiceRecord.model_validate_json(row["data"]) if row else None

    async def get_invoice(self, shop_id: str, invoice_id: str) -> InvoiceRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT data FROM invoices WHERE shop_id = ? AND invoice_id = ?",
                (shop_id, invoice_id),
            ).fetchone()
            return InvoiceRecord.model_validate_json(row["data"]) if row else None

    async def find_invoice_by_whatsapp_message_id(
        self, message_id: str
    ) -> InvoiceRecord | None:
        if not message_id:
            return None
        with self._connect() as conn:
            rows = conn.execute("SELECT data FROM invoices").fetchall()
            for r in rows:
                inv = InvoiceRecord.model_validate_json(r["data"])
                if inv.whatsapp_message_id == message_id:
                    return inv
        return None

    async def save_po_draft(self, po: PurchaseOrderDraft) -> PurchaseOrderDraft:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO po_drafts (shop_id, po_id, created_at, data) VALUES (?, ?, ?, ?)",
                (po.shop_id, po.po_id, po.created_at.isoformat(), po.model_dump_json()),
            )
        return po

    async def list_po_drafts(self, shop_id: str) -> list[PurchaseOrderDraft]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM po_drafts WHERE shop_id = ? ORDER BY created_at DESC",
                (shop_id,),
            ).fetchall()
            return [PurchaseOrderDraft.model_validate_json(r["data"]) for r in rows]

    async def append_session_event(self, event: SessionEvent) -> SessionEvent:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO session_events (event_id, shop_id, session_id, created_at, data) VALUES (?, ?, ?, ?, ?)",
                (
                    event.event_id,
                    event.shop_id,
                    event.session_id,
                    event.created_at.isoformat(),
                    event.model_dump_json(),
                ),
            )
        return event

    async def list_session_events(self, shop_id: str, session_id: str) -> list[SessionEvent]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM session_events WHERE shop_id = ? AND session_id = ? ORDER BY created_at ASC",
                (shop_id, session_id),
            ).fetchall()
            return [SessionEvent.model_validate_json(r["data"]) for r in rows]

    async def append_audit_log(self, entry: AuditLogEntry) -> AuditLogEntry:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO audit_logs (audit_id, shop_id, created_at, data) VALUES (?, ?, ?, ?)",
                (entry.audit_id, entry.shop_id, entry.created_at.isoformat(), entry.model_dump_json()),
            )
        return entry

    async def list_audit_logs(self, shop_id: str, limit: int = 50) -> list[AuditLogEntry]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT data FROM audit_logs WHERE shop_id = ? ORDER BY created_at DESC LIMIT ?",
                (shop_id, limit),
            ).fetchall()
            return [AuditLogEntry.model_validate_json(r["data"]) for r in rows]

    async def is_nonce_consumed(self, nonce: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM consumed_nonces WHERE nonce = ?", (nonce,)).fetchone()
            return row is not None

    async def get_consumed_nonces(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT nonce FROM consumed_nonces").fetchall()
            return {str(r["nonce"]) for r in rows}
