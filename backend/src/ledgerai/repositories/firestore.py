"""Google Cloud Firestore async repository implementation of LedgerRepository."""
from typing import Any

from google.cloud import firestore  # type: ignore[attr-defined]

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


class FirestoreLedgerRepository(LedgerRepository):
    """Production Firestore implementation where every document is scoped by `shop_id`."""

    def __init__(self, project_id: str | None = None) -> None:
        self._db: Any = firestore.AsyncClient(project=project_id)

    def _shop_col(self, shop_id: str, sub: str) -> Any:
        return self._db.collection("shops").document(shop_id).collection(sub)

    async def get_shop(self, shop_id: str) -> Shop | None:
        snap = await self._db.collection("shops").document(shop_id).get()
        return Shop.model_validate(snap.to_dict()) if snap.exists else None

    async def upsert_shop(self, shop: Shop) -> Shop:
        await self._db.collection("shops").document(shop.shop_id).set(shop.model_dump(mode="json"))
        return shop

    async def get_shop_by_invite_code(self, invite_code: str) -> Shop | None:
        code = invite_code.strip().replace("-", "").upper()
        if not code:
            return None
        async for doc in self._db.collection("shops").stream():
            s = Shop.model_validate(doc.to_dict())
            if s.invite_code.strip().replace("-", "").upper() == code:
                return s
        return None

    async def get_user(self, user_id: str) -> User | None:
        snap = await self._db.collection("users").document(user_id).get()
        return User.model_validate(snap.to_dict()) if snap.exists else None

    async def get_user_by_phone(self, shop_id: str, phone: str) -> User | None:
        docs = self._db.collection("users").where("shop_id", "==", shop_id).stream()
        async for doc in docs:
            u = User.model_validate(doc.to_dict())
            if phones_match(u.phone, phone):
                return u
        return None

    async def find_user_by_phone(self, phone: str) -> User | None:
        async for doc in self._db.collection("users").stream():
            u = User.model_validate(doc.to_dict())
            if phones_match(u.phone, phone):
                return u
        return None

    async def find_user_by_email(self, email: str) -> User | None:
        target = email.strip().lower()
        if not target:
            return None
        async for doc in self._db.collection("users").stream():
            u = User.model_validate(doc.to_dict())
            if u.email.strip().lower() == target:
                return u
        return None

    async def list_shop_users(self, shop_id: str) -> list[User]:
        docs = self._db.collection("users").where("shop_id", "==", shop_id).stream()
        users = [User.model_validate(doc.to_dict()) async for doc in docs]
        users.sort(key=lambda u: (0 if u.role.value == "owner" else 1, u.name.lower()))
        return users

    async def upsert_user(self, user: User) -> User:
        await self._db.collection("users").document(user.user_id).set(user.model_dump(mode="json"))
        return user

    async def list_parties(self, shop_id: str) -> list[Party]:
        return [Party.model_validate(d.to_dict()) async for d in self._shop_col(shop_id, "parties").stream()]

    async def get_party(self, shop_id: str, party_id: str) -> Party | None:
        snap = await self._shop_col(shop_id, "parties").document(party_id).get()
        return Party.model_validate(snap.to_dict()) if snap.exists else None

    async def upsert_party(self, party: Party) -> Party:
        await self._shop_col(party.shop_id, "parties").document(party.party_id).set(
            party.model_dump(mode="json")
        )
        return party

    async def list_items(self, shop_id: str) -> list[Item]:
        return [Item.model_validate(d.to_dict()) async for d in self._shop_col(shop_id, "items").stream()]

    async def get_item(self, shop_id: str, sku: str) -> Item | None:
        snap = await self._shop_col(shop_id, "items").document(sku).get()
        return Item.model_validate(snap.to_dict()) if snap.exists else None

    async def upsert_item(self, item: Item) -> Item:
        await self._shop_col(item.shop_id, "items").document(item.sku).set(
            item.model_dump(mode="json")
        )
        return item

    async def list_suppliers(self, shop_id: str) -> list[Supplier]:
        return [
            Supplier.model_validate(d.to_dict())
            async for d in self._shop_col(shop_id, "suppliers").stream()
        ]

    async def get_supplier(self, shop_id: str, supplier_id: str) -> Supplier | None:
        snap = await self._shop_col(shop_id, "suppliers").document(supplier_id).get()
        return Supplier.model_validate(snap.to_dict()) if snap.exists else None

    async def upsert_supplier(self, supplier: Supplier) -> Supplier:
        await self._shop_col(supplier.shop_id, "suppliers").document(supplier.supplier_id).set(
            supplier.model_dump(mode="json")
        )
        return supplier

    async def save_proposal(self, proposal: Proposal) -> Proposal:
        await self._shop_col(proposal.shop_id, "proposals").document(proposal.proposal_id).set(
            proposal.model_dump(mode="json")
        )
        return proposal

    async def get_proposal(self, shop_id: str, proposal_id: str) -> Proposal | None:
        snap = await self._shop_col(shop_id, "proposals").document(proposal_id).get()
        return Proposal.model_validate(snap.to_dict()) if snap.exists else None

    async def list_ledger_entries(
        self, shop_id: str, party_id: str | None = None, limit: int = 50
    ) -> list[LedgerEntry]:
        q: Any = self._shop_col(shop_id, "ledger_entries")
        if party_id is not None:
            q = q.where("party_id", "==", party_id)
        q = q.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
        return [LedgerEntry.model_validate(d.to_dict()) async for d in q.stream()]

    async def get_ledger_entry(self, shop_id: str, entry_id: str) -> LedgerEntry | None:
        snap = await self._shop_col(shop_id, "ledger_entries").document(entry_id).get()
        return LedgerEntry.model_validate(snap.to_dict()) if snap.exists else None

    async def get_ledger_by_idempotency(
        self, shop_id: str, idempotency_key: str
    ) -> LedgerEntry | None:
        q = (
            self._shop_col(shop_id, "ledger_entries")
            .where("idempotency_key", "==", idempotency_key)
            .limit(1)
        )
        async for d in q.stream():
            return LedgerEntry.model_validate(d.to_dict())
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
        existing = await self.get_ledger_by_idempotency(proposal.shop_id, entry.idempotency_key)
        if existing is not None:
            return existing

        tx = self._db.transaction()

        @firestore.async_transactional
        async def _run(transaction: Any) -> LedgerEntry:
            nonce_ref = self._db.collection("consumed_nonces").document(confirm_nonce)
            nonce_snap = await nonce_ref.get(transaction=transaction)
            if nonce_snap.exists:
                raise PermissionError("confirm_token nonce already consumed")

            transaction.set(nonce_ref, {"nonce": confirm_nonce})
            transaction.set(
                self._shop_col(entry.shop_id, "ledger_entries").document(entry.entry_id),
                entry.model_dump(mode="json"),
            )
            transaction.update(
                self._shop_col(proposal.shop_id, "parties").document(proposal.party_id),
                {"outstanding_paise": new_party_outstanding_paise},
            )
            for mov in stock_movements:
                transaction.set(
                    self._shop_col(mov.shop_id, "stock_movements").document(mov.movement_id),
                    mov.model_dump(mode="json"),
                )
                transaction.update(
                    self._shop_col(proposal.shop_id, "items").document(mov.sku),
                    {"stock_qty": str(mov.stock_after_qty)},
                )
            transaction.update(
                self._shop_col(proposal.shop_id, "proposals").document(proposal.proposal_id),
                {"committed": True},
            )
            if approval_id:
                transaction.update(
                    self._shop_col(proposal.shop_id, "approvals").document(approval_id),
                    {"consumed": True},
                )
            transaction.set(
                self._shop_col(audit.shop_id, "audit_log").document(audit.audit_id),
                audit.model_dump(mode="json"),
            )
            return entry

        return await _run(tx)  # type: ignore[no-any-return]

    async def reverse_entry_atomic(
        self,
        *,
        original_entry_id: str,
        reversal_entry: LedgerEntry,
        stock_movements: list[StockMovement],
        new_party_outstanding_paise: int,
        audit: AuditLogEntry,
    ) -> LedgerEntry:
        tx = self._db.transaction()

        @firestore.async_transactional
        async def _run(transaction: Any) -> LedgerEntry:
            orig_ref = self._shop_col(reversal_entry.shop_id, "ledger_entries").document(
                original_entry_id
            )
            orig_snap = await orig_ref.get(transaction=transaction)
            orig = LedgerEntry.model_validate(orig_snap.to_dict())
            if orig.reversed_by_entry_id is not None:
                raise ValueError("Entry already reversed")

            transaction.update(orig_ref, {"reversed_by_entry_id": reversal_entry.entry_id})
            transaction.set(
                self._shop_col(reversal_entry.shop_id, "ledger_entries").document(
                    reversal_entry.entry_id
                ),
                reversal_entry.model_dump(mode="json"),
            )
            transaction.update(
                self._shop_col(reversal_entry.shop_id, "parties").document(reversal_entry.party_id),
                {"outstanding_paise": new_party_outstanding_paise},
            )
            for mov in stock_movements:
                transaction.set(
                    self._shop_col(mov.shop_id, "stock_movements").document(mov.movement_id),
                    mov.model_dump(mode="json"),
                )
                transaction.update(
                    self._shop_col(reversal_entry.shop_id, "items").document(mov.sku),
                    {"stock_qty": str(mov.stock_after_qty)},
                )
            transaction.set(
                self._shop_col(audit.shop_id, "audit_log").document(audit.audit_id),
                audit.model_dump(mode="json"),
            )
            return reversal_entry

        return await _run(tx)  # type: ignore[no-any-return]

    async def save_approval(self, approval: ApprovalRecord) -> ApprovalRecord:
        await self._shop_col(approval.shop_id, "approvals").document(approval.approval_id).set(
            approval.model_dump(mode="json")
        )
        return approval

    async def get_approval(self, shop_id: str, approval_id: str) -> ApprovalRecord | None:
        snap = await self._shop_col(shop_id, "approvals").document(approval_id).get()
        return ApprovalRecord.model_validate(snap.to_dict()) if snap.exists else None

    async def find_approval_by_id(self, approval_id: str) -> ApprovalRecord | None:
        q = self._db.collection_group("approvals").where("approval_id", "==", approval_id).limit(1)
        async for d in q.stream():
            return ApprovalRecord.model_validate(d.to_dict())
        return None

    async def get_approval_by_proposal(
        self, shop_id: str, proposal_id: str
    ) -> ApprovalRecord | None:
        q = (
            self._shop_col(shop_id, "approvals")
            .where("proposal_id", "==", proposal_id)
            .limit(1)
        )
        async for d in q.stream():
            return ApprovalRecord.model_validate(d.to_dict())
        return None

    async def list_approvals(
        self, shop_id: str, status: ApprovalStatus | None = None
    ) -> list[ApprovalRecord]:
        q: Any = self._shop_col(shop_id, "approvals")
        if status is not None:
            q = q.where("status", "==", status.value)
        return [ApprovalRecord.model_validate(d.to_dict()) async for d in q.stream()]

    async def next_invoice_number(self, shop_id: str) -> str:
        shop_ref = self._db.collection("shops").document(shop_id)
        tx = self._db.transaction()

        @firestore.async_transactional
        async def _inc(transaction: Any) -> str:
            snap = await shop_ref.get(transaction=transaction)
            shop = Shop.model_validate(snap.to_dict())
            num = shop.next_invoice_seq
            transaction.update(shop_ref, {"next_invoice_seq": num + 1})
            return f"{shop.invoice_prefix}-{num:04d}"

        return await _inc(tx)  # type: ignore[no-any-return]

    async def save_invoice(self, invoice: InvoiceRecord) -> InvoiceRecord:
        await self._shop_col(invoice.shop_id, "invoices").document(invoice.invoice_id).set(
            invoice.model_dump(mode="json")
        )
        return invoice

    async def get_invoice_by_entry(self, shop_id: str, entry_id: str) -> InvoiceRecord | None:
        q = self._shop_col(shop_id, "invoices").where("entry_id", "==", entry_id).limit(1)
        async for d in q.stream():
            return InvoiceRecord.model_validate(d.to_dict())
        return None

    async def get_invoice(self, shop_id: str, invoice_id: str) -> InvoiceRecord | None:
        snap = await self._shop_col(shop_id, "invoices").document(invoice_id).get()
        return InvoiceRecord.model_validate(snap.to_dict()) if snap.exists else None

    async def find_invoice_by_whatsapp_message_id(
        self, message_id: str
    ) -> InvoiceRecord | None:
        if not message_id:
            return None
        q = (
            self._db.collection_group("invoices")
            .where("whatsapp_message_id", "==", message_id)
            .limit(1)
        )
        async for d in q.stream():
            return InvoiceRecord.model_validate(d.to_dict())
        return None

    async def save_po_draft(self, po: PurchaseOrderDraft) -> PurchaseOrderDraft:
        await self._shop_col(po.shop_id, "purchase_orders").document(po.po_id).set(
            po.model_dump(mode="json")
        )
        return po

    async def list_po_drafts(self, shop_id: str) -> list[PurchaseOrderDraft]:
        return [
            PurchaseOrderDraft.model_validate(d.to_dict())
            async for d in self._shop_col(shop_id, "purchase_orders").stream()
        ]

    async def append_session_event(self, event: SessionEvent) -> SessionEvent:
        await self._shop_col(event.shop_id, "session_events").document(event.event_id).set(
            event.model_dump(mode="json")
        )
        return event

    async def list_session_events(self, shop_id: str, session_id: str) -> list[SessionEvent]:
        q = (
            self._shop_col(shop_id, "session_events")
            .where("session_id", "==", session_id)
            .order_by("created_at")
        )
        return [SessionEvent.model_validate(d.to_dict()) async for d in q.stream()]

    async def append_audit_log(self, entry: AuditLogEntry) -> AuditLogEntry:
        await self._shop_col(entry.shop_id, "audit_log").document(entry.audit_id).set(
            entry.model_dump(mode="json")
        )
        return entry

    async def list_audit_logs(self, shop_id: str, limit: int = 50) -> list[AuditLogEntry]:
        q = (
            self._shop_col(shop_id, "audit_log")
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
        )
        return [AuditLogEntry.model_validate(d.to_dict()) async for d in q.stream()]

    async def is_nonce_consumed(self, nonce: str) -> bool:
        snap = await self._db.collection("consumed_nonces").document(nonce).get()
        return bool(snap.exists)

    async def get_consumed_nonces(self) -> set[str]:
        return {d.id async for d in self._db.collection("consumed_nonces").stream()}
