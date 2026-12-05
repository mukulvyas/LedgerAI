"""Core REST API routes for LedgerAI PWA."""
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ledgerai.api.deps import AppContainer, get_container, get_current_actor
from ledgerai.auth.firebase import AuthenticatedActor, require_owner
from ledgerai.config import APP_NAME, SUPPORTED_LANGUAGES, TAGLINE
from ledgerai.domain.models import ApprovalStatus, Item, Party, Role, TransactionType, new_id
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.guardrails.tokens import issue_confirm_token
from ledgerai.integrations.invoice_pdf import generate_party_statement_pdf

router = APIRouter(prefix="/api", tags=["ledgerai"])


class LanguageUpdateRequest(BaseModel):
    language: str


class OtpSendRequest(BaseModel):
    phone: str
    role: str = "staff"


class OtpVerifyRequest(BaseModel):
    phone: str
    otp: str
    role: str = "staff"


class GoogleAuthRequest(BaseModel):
    email: str = ""
    name: str = ""
    role: str = "owner"


class UpdateShopRequest(BaseModel):
    name: str
    address: str = ""
    gstin: str = ""
    owner_name: str = ""
    default_language: str = "en"


class CreatePartyRequest(BaseModel):
    name: str
    phone: str = ""
    address: str = ""
    credit_limit_paise: int = 500_000
    language: str = "en"


class CreateItemRequest(BaseModel):
    sku: str
    name: str
    unit: str = "kg"
    price_paise: int
    stock_qty: Decimal = Decimal("0")
    reorder_level: Decimal = Decimal("10")
    gst_rate_bps: int = 0
    hsn: str = ""


class PaymentRequest(BaseModel):
    party_id: str
    amount_paise: int = Field(gt=0)
    method: str = "cash"
    send_whatsapp: bool = True
    session_id: str = "ui_payment"


class ReverseRequest(BaseModel):
    reason: str = "User clicked Undo"
    session_id: str = "ui_undo"


class ApprovalDecisionRequest(BaseModel):
    approve: bool
    note: str = ""
    session_id: str = "default"


class DraftPoRequest(BaseModel):
    sku: str
    qty: Decimal = Field(gt=0)
    session_id: str = "ui_stock"


class UpdateItemRequest(BaseModel):
    stock_qty: Decimal | None = None
    price_paise: int | None = None
    reorder_level: Decimal | None = None


class StatementShareRequest(BaseModel):
    language: str = "en"
    include_voice_summary: bool = True
    note: str = ""


@router.get("/me")
async def get_me(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    shop = await container.repo.get_shop(actor.shop_id)
    return {
        "brand": {"app_name": APP_NAME, "tagline": TAGLINE},
        "user": {
            "user_id": actor.user_id,
            "name": actor.name,
            "role": actor.role.value,
            "language": actor.language,
            "shop_id": actor.shop_id,
        },
        "shop": shop.model_dump(mode="json") if shop else None,
        "supported_languages": list(SUPPORTED_LANGUAGES),
    }


@router.patch("/me/language")
async def update_language(
    body: LanguageUpdateRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    user = await container.repo.get_user(actor.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.language = body.language
    await container.repo.upsert_user(user)
    return {"user_id": user.user_id, "language": user.language}


@router.post("/auth/otp/send")
async def send_login_otp(
    body: OtpSendRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    digits = "".join(ch for ch in body.phone if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit mobile number")
    return {
        "sent": True,
        "phone": body.phone,
        "demo_otp": "628491" if container.settings.auth_mode == "mock" else None,
        "message": "OTP sent to your mobile number.",
    }


@router.post("/auth/otp/verify")
async def verify_login_otp(
    body: OtpVerifyRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    if container.settings.auth_mode != "mock":
        raise HTTPException(
            status_code=400, detail="Use Firebase Phone Auth client SDK in firebase mode"
        )
    if body.otp.strip() != "628491":
        raise HTTPException(status_code=401, detail="Invalid OTP code. Use 628491 for demo.")
    uid = "user_owner_suresh" if body.role == "owner" else "user_staff_raju"
    user = await container.repo.get_user(uid)
    if user is None:
        raise HTTPException(status_code=404, detail="Demo user not seeded")
    return {"token": f"mock:{uid}", "user": user.model_dump(mode="json")}


@router.post("/auth/google")
async def google_login(
    body: GoogleAuthRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    if container.settings.auth_mode != "mock":
        raise HTTPException(
            status_code=400, detail="Use Firebase Google Auth popup in firebase mode"
        )
    uid = "user_owner_suresh" if body.role == "owner" else "user_staff_raju"
    user = await container.repo.get_user(uid)
    if user is None:
        raise HTTPException(status_code=404, detail="Demo user not seeded")
    return {"token": f"mock:{uid}", "user": user.model_dump(mode="json")}


@router.patch("/shop")
async def update_shop_profile(
    body: UpdateShopRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    shop = await container.repo.get_shop(actor.shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop not found")
    shop.name = body.name.strip() or shop.name
    shop.address = body.address.strip()
    shop.gstin = body.gstin.strip().upper()
    shop.default_language = body.default_language
    await container.repo.upsert_shop(shop)
    if body.owner_name.strip():
        owner = await container.repo.get_user(shop.owner_user_id)
        if owner is not None:
            owner.name = body.owner_name.strip()
            await container.repo.upsert_user(owner)
    return {"shop": shop.model_dump(mode="json")}


@router.get("/parties")
async def list_parties(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    parties = await container.repo.list_parties(actor.shop_id)
    parties.sort(key=lambda p: (-p.outstanding_paise, p.name))
    total_outstanding = sum(max(0, p.outstanding_paise) for p in parties)
    return {
        "parties": [p.model_dump(mode="json") for p in parties],
        "total_outstanding_paise": total_outstanding,
        "total_outstanding_display": paise_to_rupees_str(total_outstanding),
    }


@router.post("/parties", status_code=status.HTTP_201_CREATED)
async def create_party(
    body: CreatePartyRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    party = Party(
        party_id=new_id("party"),
        shop_id=actor.shop_id,
        name=body.name.strip(),
        phone=body.phone.strip(),
        address=body.address.strip(),
        credit_limit_paise=body.credit_limit_paise,
        language=body.language,
    )
    await container.repo.upsert_party(party)
    return {"party": party.model_dump(mode="json")}


@router.get("/parties/{party_id}")
async def get_party_detail(
    party_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    party = await container.repo.get_party(actor.shop_id, party_id)
    if party is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    entries = await container.repo.list_ledger_entries(actor.shop_id, party_id=party_id, limit=50)
    return {
        "party": party.model_dump(mode="json"),
        "entries": [e.model_dump(mode="json") for e in entries],
    }


@router.get("/items")
async def list_items(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    items = await container.repo.list_items(actor.shop_id)
    items.sort(key=lambda i: i.name)
    low_stock = [i.sku for i in items if i.stock_qty <= i.reorder_level and i.stock_qty > 0]
    out_of_stock = [i.sku for i in items if i.stock_qty <= 0]
    pos = await container.repo.list_po_drafts(actor.shop_id)
    return {
        "items": [i.model_dump(mode="json") for i in items],
        "low_stock_count": len(low_stock),
        "out_of_stock_count": len(out_of_stock),
        "po_drafts": [p.model_dump(mode="json") for p in pos],
    }


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(
    body: CreateItemRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    item = Item(
        sku=body.sku.strip().upper(),
        shop_id=actor.shop_id,
        name=body.name.strip(),
        unit=body.unit,
        price_paise=body.price_paise,
        stock_qty=body.stock_qty,
        reorder_level=body.reorder_level,
        gst_rate_bps=body.gst_rate_bps,
        hsn=body.hsn,
    )
    await container.repo.upsert_item(item)
    return {"item": item.model_dump(mode="json")}


@router.patch("/items/{sku}")
async def update_item(
    sku: str,
    body: UpdateItemRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    item = await container.repo.get_item(actor.shop_id, sku)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    if body.stock_qty is not None:
        item.stock_qty = body.stock_qty
    if body.price_paise is not None:
        item.price_paise = body.price_paise
    if body.reorder_level is not None:
        item.reorder_level = body.reorder_level
    await container.repo.upsert_item(item)
    return {"item": item.model_dump(mode="json")}


@router.get("/purchase-orders")
async def list_purchase_orders(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    pos = await container.repo.list_po_drafts(actor.shop_id)
    return {"purchase_orders": [p.model_dump(mode="json") for p in pos]}


@router.post("/purchase-orders")
async def create_purchase_order(
    body: DraftPoRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    res = await container.runtime.draft_purchase_order(
        sku=body.sku,
        qty=body.qty,
        shop_id=actor.shop_id,
        actor_user_id=actor.user_id,
        session_id=body.session_id,
    )
    return res.model_dump(mode="json")


@router.post("/purchase-orders/{po_id}/decide")
async def decide_purchase_order_endpoint(
    po_id: str,
    body: ApprovalDecisionRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    try:
        updated = await container.runtime.decide_purchase_order(
            shop_id=actor.shop_id,
            po_id=po_id,
            actor_user_id=actor.user_id,
            approve=body.approve,
            note=body.note,
            session_id=body.session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    await container.broadcast_shop_event(
        actor.shop_id,
        {"type": "po_decision", "purchase_order": updated.model_dump(mode="json")},
    )
    return {"purchase_order": updated.model_dump(mode="json")}


@router.get("/ledger")
async def get_ledger_dashboard(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    entries = await container.repo.list_ledger_entries(actor.shop_id, limit=50)
    items = await container.repo.list_items(actor.shop_id)
    pending_approvals = await container.repo.list_approvals(
        actor.shop_id, status=ApprovalStatus.PENDING
    )
    po_drafts = await container.repo.list_po_drafts(actor.shop_id)
    pending_stock = [p for p in po_drafts if p.status == "draft_pending_owner_approval"]
    todays_credit = sum(
        e.total_paise
        for e in entries
        if e.txn_type == TransactionType.CREDIT_SALE and e.reversed_by_entry_id is None
    )
    low_stock_count = sum(1 for i in items if i.stock_qty <= i.reorder_level)
    return {
        "entries": [e.model_dump(mode="json") for e in entries],
        "todays_credit_paise": todays_credit,
        "todays_credit_display": paise_to_rupees_str(todays_credit),
        "low_stock_count": low_stock_count,
        "pending_approvals_count": len(pending_approvals),
        "pending_stock_approvals_count": len(pending_stock),
    }


@router.get("/ledger/{entry_id}")
async def get_ledger_entry_detail(
    entry_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    entry = await container.repo.get_ledger_entry(actor.shop_id, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    party = await container.repo.get_party(actor.shop_id, entry.party_id)
    inv = await container.repo.get_invoice_by_entry(actor.shop_id, entry.entry_id)
    if inv is None and entry.txn_type != TransactionType.REVERSAL:
        res = await container.runtime.send_invoice(
            txn_id=entry.entry_id,
            channel="pdf_only",
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id=entry.session_id,
        )
        inv = await container.repo.get_invoice(actor.shop_id, res.invoice_id)
    return {
        "entry": entry.model_dump(mode="json"),
        "party": party.model_dump(mode="json") if party else None,
        "invoice": inv.model_dump(mode="json") if inv else None,
    }


@router.get("/parties/{party_id}/statement/pdf")
async def download_party_statement_pdf(
    party_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> FileResponse:
    shop = await container.repo.get_shop(actor.shop_id)
    party = await container.repo.get_party(actor.shop_id, party_id)
    if shop is None or party is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    entries = await container.repo.list_ledger_entries(actor.shop_id, party_id=party_id, limit=50)
    out_path = container.runtime.invoice_dir / actor.shop_id / f"statement_{party_id}.pdf"
    generate_party_statement_pdf(output_path=out_path, shop=shop, party=party, entries=entries)
    return FileResponse(
        path=out_path,
        media_type="application/pdf",
        filename=f"{party.name.replace(' ', '_')}_Statement.pdf",
    )


@router.post("/parties/{party_id}/statement")
async def share_party_statement(
    party_id: str,
    body: StatementShareRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    shop = await container.repo.get_shop(actor.shop_id)
    party = await container.repo.get_party(actor.shop_id, party_id)
    if shop is None or party is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    entries = await container.repo.list_ledger_entries(actor.shop_id, party_id=party_id, limit=50)
    out_path = container.runtime.invoice_dir / actor.shop_id / f"statement_{party_id}.pdf"
    generate_party_statement_pdf(output_path=out_path, shop=shop, party=party, entries=entries)
    caption = body.note or (
        f"{shop.name}: Statement for {party.name}. Credit due: {paise_to_rupees_str(party.outstanding_paise)}."
    )
    receipt = await container.messaging.send_invoice_document(
        customer_phone=party.phone or "+919845082190",
        invoice_number=f"STMT-{party_id[-4:].upper()}",
        caption=caption,
        pdf_path=out_path,
    )
    return {"status": receipt.status, "message_id": receipt.message_id, "language": body.language}


@router.post("/payments")
async def record_payment(
    body: PaymentRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    prop = await container.runtime.propose_transaction(
        party_id=body.party_id,
        lines=[],
        txn_type=TransactionType.PAYMENT_RECEIVED,
        shop_id=actor.shop_id,
        actor_user_id=actor.user_id,
        session_id=body.session_id,
        language=actor.language,
        payment_amount_paise=body.amount_paise,
        allow_duplicate_override=True,
    )
    token, _ = issue_confirm_token(
        secret=container.settings.confirm_token_secret,
        shop_id=actor.shop_id,
        proposal_id=prop.proposal_id,
        payload_hash=prop.payload_hash,
        session_id=body.session_id,
        ttl_seconds=container.settings.confirm_token_ttl_seconds,
    )
    committed = await container.runtime.commit_transaction(
        proposal_id=prop.proposal_id,
        confirm_token=token,
        shop_id=actor.shop_id,
        actor_user_id=actor.user_id,
        session_id=body.session_id,
        auto_send_invoice=body.send_whatsapp,
    )
    return committed.model_dump(mode="json")


@router.post("/ledger/{entry_id}/reverse")
async def reverse_ledger_entry(
    entry_id: str,
    body: ReverseRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    try:
        res = await container.runtime.reverse_transaction(
            txn_id=entry_id,
            reason=body.reason,
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id=body.session_id,
        )
        return res.model_dump(mode="json")
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/approvals")
async def list_approvals(
    status_filter: ApprovalStatus | None = None,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    approvals = await container.repo.list_approvals(actor.shop_id, status=status_filter)
    return {"approvals": [a.model_dump(mode="json") for a in approvals]}


@router.post("/approvals/{approval_id}/decide")
async def decide_approval_endpoint(
    approval_id: str,
    body: ApprovalDecisionRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    try:
        updated = await container.runtime.process_owner_approval_decision(
            shop_id=actor.shop_id,
            approval_id=approval_id,
            actor_user_id=actor.user_id,
            approve=body.approve,
            via="in_app",
            note=body.note,
            session_id=body.session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    commit_result: dict[str, Any] | None = None
    if body.approve:
        proposal = await container.repo.get_proposal(actor.shop_id, updated.proposal_id)
        if proposal is not None and not proposal.committed:
            token, _ = issue_confirm_token(
                secret=container.settings.confirm_token_secret,
                shop_id=actor.shop_id,
                proposal_id=proposal.proposal_id,
                payload_hash=proposal.payload_hash,
                session_id=proposal.session_id,
                ttl_seconds=container.settings.confirm_token_ttl_seconds,
            )
            res = await container.runtime.commit_transaction(
                proposal_id=proposal.proposal_id,
                confirm_token=token,
                shop_id=actor.shop_id,
                actor_user_id=actor.user_id,
                session_id=proposal.session_id,
            )
            commit_result = res.model_dump(mode="json")

    await container.broadcast_shop_event(
        actor.shop_id,
        {
            "type": "owner_decision",
            "approval": updated.model_dump(mode="json"),
            "committed": commit_result,
        },
    )
    return {
        "approval": updated.model_dump(mode="json"),
        "committed": commit_result,
    }


@router.get("/invoices/{entry_id}")
async def get_invoice_for_entry(
    entry_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    inv = await container.repo.get_invoice_by_entry(actor.shop_id, entry_id)
    if inv is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return {"invoice": inv.model_dump(mode="json")}


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice_pdf(
    invoice_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> FileResponse:
    inv = await container.repo.get_invoice(actor.shop_id, invoice_id)
    if inv is None or not Path(inv.pdf_path).is_file():
        raise HTTPException(status_code=404, detail="Invoice PDF not found")
    return FileResponse(
        path=inv.pdf_path,
        media_type="application/pdf",
        filename=f"{inv.invoice_number}.pdf",
    )


@router.get("/sessions/{session_id}/timeline")
async def get_session_timeline(
    session_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    events = await container.runtime.get_workflow_timeline(
        session_id=session_id,
        shop_id=actor.shop_id,
        actor_user_id=actor.user_id,
    )
    return {"events": [e.model_dump(mode="json") for e in events]}


@router.get("/users/switch-options")
async def get_demo_users(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Return owner and staff identities in current shop for demo role switching."""
    shop = await container.repo.get_shop(actor.shop_id)
    if shop is None:
        return {"users": []}
    owner = await container.repo.get_user(shop.owner_user_id)
    users = [u.model_dump(mode="json") for u in [owner] if u is not None]
    staff = await container.repo.get_user("user_staff_raju")
    if staff is not None and staff.shop_id == actor.shop_id:
        users.append(staff.model_dump(mode="json"))
    return {"users": users, "active_role": actor.role.value, "has_owner": owner is not None, "role_enum": Role.OWNER.value}
