"""Core REST API routes for LedgerAI PWA."""
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ledgerai.agents.backoffice import generate_owner_daily_digest
from ledgerai.api.deps import AppContainer, get_container, get_current_actor
from ledgerai.auth.firebase import (
    AuthenticatedActor,
    decode_firebase_id_token,
    require_owner,
    resolve_firebase_user,
)
from ledgerai.config import APP_NAME, SUPPORTED_LANGUAGES, TAGLINE
from ledgerai.domain.models import (
    ApprovalStatus,
    Item,
    Party,
    PolicyStatus,
    ProposalLineInput,
    Role,
    Shop,
    TransactionType,
    User,
    generate_invite_code,
    new_id,
    normalize_phone,
)
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.guardrails.tokens import (
    TokenValidationError,
    issue_confirm_token,
    issue_onboarding_token,
    verify_onboarding_token,
)
from ledgerai.integrations.invoice_pdf import generate_party_statement_pdf

router = APIRouter(prefix="/api", tags=["ledgerai"])


class LanguageUpdateRequest(BaseModel):
    language: str


class OtpSendRequest(BaseModel):
    phone: str
    role: str = "staff"


class OtpVerifyRequest(BaseModel):
    phone: str = ""
    otp: str
    role: str = "staff"
    demo: bool = False


class GoogleAuthRequest(BaseModel):
    email: str = ""
    name: str = ""
    role: str = "owner"
    demo: bool = False


class FirebaseSessionRequest(BaseModel):
    id_token: str


class CreateShopOnboardingRequest(BaseModel):
    onboarding_token: str
    owner_name: str
    owner_phone: str = ""
    shop_name: str
    shop_address: str = ""
    gstin: str = ""
    language: str = "en"
    seed_sample_items: bool = True


class JoinShopOnboardingRequest(BaseModel):
    onboarding_token: str
    invite_code: str
    name: str
    phone: str = ""
    language: str = "en"


class AddStaffRequest(BaseModel):
    name: str
    phone: str = ""
    email: str = ""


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


class ManualEntryLineRequest(BaseModel):
    sku: str
    qty: Decimal = Field(gt=0)
    unit: str | None = None
    override_price_paise: int | None = Field(default=None, gt=0)


class ManualLedgerEntryRequest(BaseModel):
    party_id: str | None = None
    new_party_name: str = ""
    new_party_phone: str = ""
    whatsapp_phone: str = ""
    txn_type: str = "credit_sale"
    lines: list[ManualEntryLineRequest] = Field(default_factory=list)
    payment_amount_paise: int | None = Field(default=None, gt=0)
    send_whatsapp: bool = False
    replaces_entry_id: str | None = None
    session_id: str = "ui_manual"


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


class InvoiceSendRequest(BaseModel):
    phone: str = ""
    language: str = ""
    caption: str = ""
    force_resend: bool = True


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

    if body.demo:
        uid = "user_owner_suresh" if body.role == "owner" else "user_staff_raju"
        user = await container.repo.get_user(uid)
        if user is None:
            raise HTTPException(status_code=404, detail="Demo user not seeded")
        return {
            "needs_onboarding": False,
            "token": f"mock:{uid}",
            "user": user.model_dump(mode="json"),
        }

    norm_phone = normalize_phone(body.phone)
    digits = "".join(ch for ch in norm_phone if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit mobile number")

    existing = await container.repo.find_user_by_phone(norm_phone)
    if existing is not None:
        if not existing.is_active:
            raise HTTPException(
                status_code=403,
                detail="Your access was removed by the shop owner.",
            )
        return {
            "needs_onboarding": False,
            "token": f"mock:{existing.user_id}",
            "user": existing.model_dump(mode="json"),
        }

    ob_tok = issue_onboarding_token(
        secret=container.settings.confirm_token_secret,
        phone=norm_phone,
    )
    return {
        "needs_onboarding": True,
        "onboarding_token": ob_tok,
        "identity": {"phone": norm_phone, "email": "", "name": ""},
    }


@router.post("/auth/google")
async def google_login(
    body: GoogleAuthRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    if container.settings.auth_mode != "mock":
        raise HTTPException(
            status_code=400, detail="Use Firebase Google Auth popup in firebase mode"
        )
    if body.demo:
        uid = "user_owner_suresh" if body.role == "owner" else "user_staff_raju"
        user = await container.repo.get_user(uid)
        if user is None:
            raise HTTPException(status_code=404, detail="Demo user not seeded")
        return {
            "needs_onboarding": False,
            "token": f"mock:{uid}",
            "user": user.model_dump(mode="json"),
        }

    clean_email = body.email.strip().lower()
    if not clean_email or "@" not in clean_email:
        raise HTTPException(status_code=400, detail="Enter a valid email address")

    existing = await container.repo.find_user_by_email(clean_email)
    if existing is not None:
        if not existing.is_active:
            raise HTTPException(
                status_code=403,
                detail="Your access was removed by the shop owner.",
            )
        return {
            "needs_onboarding": False,
            "token": f"mock:{existing.user_id}",
            "user": existing.model_dump(mode="json"),
        }

    inferred_name = body.name.strip() or clean_email.split("@", 1)[0].replace(".", " ").title()
    ob_tok = issue_onboarding_token(
        secret=container.settings.confirm_token_secret,
        email=clean_email,
        name=inferred_name,
    )
    return {
        "needs_onboarding": True,
        "onboarding_token": ob_tok,
        "identity": {"phone": "", "email": clean_email, "name": inferred_name},
    }


@router.post("/auth/firebase/session")
async def firebase_session_login(
    body: FirebaseSessionRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Exchange a Firebase ID token for either an active user or a signed onboarding token."""
    if container.settings.auth_mode != "firebase":
        raise HTTPException(status_code=400, detail="Firebase session endpoint requires AUTH_MODE=firebase")
    decoded = decode_firebase_id_token(body.id_token, container.settings)
    user = await resolve_firebase_user(decoded=decoded, repo=container.repo)
    if user is not None:
        if not user.is_active:
            raise HTTPException(
                status_code=403,
                detail="Your access was removed by the shop owner.",
            )
        return {"needs_onboarding": False, "user": user.model_dump(mode="json")}

    ob_tok = issue_onboarding_token(
        secret=container.settings.confirm_token_secret,
        uid=str(decoded.get("uid", "")),
        phone=normalize_phone(str(decoded.get("phone_number", ""))),
        email=str(decoded.get("email", "")).strip().lower(),
        name=str(decoded.get("name", "")).strip(),
    )
    return {
        "needs_onboarding": True,
        "onboarding_token": ob_tok,
        "identity": {
            "phone": normalize_phone(str(decoded.get("phone_number", ""))),
            "email": str(decoded.get("email", "")).strip().lower(),
            "name": str(decoded.get("name", "")).strip(),
        },
    }


@router.post("/onboarding/create-shop", status_code=status.HTTP_201_CREATED)
async def onboarding_create_shop(
    body: CreateShopOnboardingRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Create a brand-new shop and make the verified user its Shop Owner."""
    try:
        claims = verify_onboarding_token(
            token=body.onboarding_token,
            secret=container.settings.confirm_token_secret,
        )
    except TokenValidationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    owner_name = body.owner_name.strip() or claims.name
    shop_name = body.shop_name.strip()
    if not owner_name or not shop_name:
        raise HTTPException(status_code=400, detail="Owner name and shop name are required.")

    phone = normalize_phone(body.owner_phone) or claims.phone
    if phone:
        existing_phone = await container.repo.find_user_by_phone(phone)
        if existing_phone is not None:
            raise HTTPException(status_code=409, detail="This mobile number is already registered.")
    if claims.email:
        existing_email = await container.repo.find_user_by_email(claims.email)
        if existing_email is not None:
            raise HTTPException(status_code=409, detail="This email is already registered.")

    shop_id = new_id("shop")
    owner_id = claims.uid or new_id("usr")
    shop = Shop(
        shop_id=shop_id,
        name=shop_name,
        address=body.shop_address.strip(),
        gstin=body.gstin.strip().upper(),
        owner_user_id=owner_id,
        owner_phone=phone,
        default_language=body.language or "en",
        invite_code=generate_invite_code(),
    )
    owner = User(
        user_id=owner_id,
        shop_id=shop_id,
        name=owner_name,
        phone=phone,
        email=claims.email,
        role=Role.OWNER,
        language=body.language or "en",
        is_active=True,
    )
    await container.repo.upsert_shop(shop)
    await container.repo.upsert_user(owner)

    if body.seed_sample_items:
        starter_items = [
            Item(
                sku="RICE_SONA_1KG",
                shop_id=shop_id,
                name="Sona Masoori Rice",
                aliases=["chawal", "rice", "arisi", "bhat"],
                unit="kg",
                price_paise=6_200,
                stock_qty=Decimal("100"),
                reorder_level=Decimal("20"),
                reorder_qty=Decimal("50"),
                hsn="1006",
            ),
            Item(
                sku="DAL_TOOR",
                shop_id=shop_id,
                name="Toor Dal",
                aliases=["dal", "toor", "tuvar", "pappu"],
                unit="kg",
                price_paise=13_500,
                stock_qty=Decimal("45"),
                reorder_level=Decimal("10"),
                reorder_qty=Decimal("25"),
                hsn="0713",
            ),
            Item(
                sku="SUGAR_M30",
                shop_id=shop_id,
                name="Sugar (M30)",
                aliases=["chini", "sugar", "sakkar", "sakkare"],
                unit="kg",
                price_paise=4_400,
                stock_qty=Decimal("50"),
                reorder_level=Decimal("15"),
                reorder_qty=Decimal("40"),
                gst_rate_bps=500,
                hsn="1701",
            ),
            Item(
                sku="OIL_SUNFLOWER",
                shop_id=shop_id,
                name="Sunflower Oil",
                aliases=["oil", "tel", "ennai", "yenne"],
                unit="litre",
                price_paise=18_000,
                stock_qty=Decimal("30"),
                reorder_level=Decimal("8"),
                reorder_qty=Decimal("20"),
                hsn="1512",
            ),
        ]
        for item in starter_items:
            await container.repo.upsert_item(item)

    return {
        "token": f"mock:{owner.user_id}" if container.settings.auth_mode == "mock" else "",
        "user": owner.model_dump(mode="json"),
        "shop": shop.model_dump(mode="json"),
    }


@router.post("/onboarding/join-shop", status_code=status.HTTP_201_CREATED)
async def onboarding_join_shop(
    body: JoinShopOnboardingRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Join an existing shop as Counter Staff using the Owner's invite code."""
    try:
        claims = verify_onboarding_token(
            token=body.onboarding_token,
            secret=container.settings.confirm_token_secret,
        )
    except TokenValidationError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    staff_name = body.name.strip() or claims.name
    if not staff_name:
        raise HTTPException(status_code=400, detail="Enter your name.")

    shop = await container.repo.get_shop_by_invite_code(body.invite_code)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop invite code not found. Check with your shop owner.")

    phone = normalize_phone(body.phone) or claims.phone
    if phone:
        existing_phone = await container.repo.find_user_by_phone(phone)
        if existing_phone is not None and existing_phone.shop_id != shop.shop_id and existing_phone.is_active:
            raise HTTPException(status_code=409, detail="This mobile number is already registered with another shop.")
    if claims.email:
        existing_email = await container.repo.find_user_by_email(claims.email)
        if existing_email is not None and existing_email.shop_id != shop.shop_id and existing_email.is_active:
            raise HTTPException(status_code=409, detail="This email is already registered with another shop.")

    staff = User(
        user_id=claims.uid or new_id("usr"),
        shop_id=shop.shop_id,
        name=staff_name,
        phone=phone,
        email=claims.email,
        role=Role.STAFF,
        language=body.language or shop.default_language,
        is_active=True,
    )
    await container.repo.upsert_user(staff)
    return {
        "token": f"mock:{staff.user_id}" if container.settings.auth_mode == "mock" else "",
        "user": staff.model_dump(mode="json"),
        "shop": shop.model_dump(mode="json"),
    }


@router.get("/shop/staff")
async def list_shop_staff(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    shop = await container.repo.get_shop(actor.shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop not found")
    users = await container.repo.list_shop_users(actor.shop_id)
    active_users = [u for u in users if u.is_active]
    return {
        "invite_code": shop.invite_code,
        "members": [u.model_dump(mode="json") for u in active_users],
    }


@router.post("/shop/staff", status_code=status.HTTP_201_CREATED)
async def add_shop_staff(
    body: AddStaffRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    name = body.name.strip()
    phone = normalize_phone(body.phone)
    email = body.email.strip().lower()
    if not name:
        raise HTTPException(status_code=400, detail="Staff member name is required.")
    if not phone and not email:
        raise HTTPException(status_code=400, detail="Enter either a mobile number or email for this staff member.")

    reactivate_user: User | None = None
    if phone:
        found = await container.repo.find_user_by_phone(phone)
        if found is not None:
            if found.shop_id != actor.shop_id and found.is_active:
                raise HTTPException(status_code=409, detail="This mobile number belongs to another shop.")
            if found.shop_id == actor.shop_id:
                reactivate_user = found
    if email:
        found_email = await container.repo.find_user_by_email(email)
        if found_email is not None:
            if found_email.shop_id != actor.shop_id and found_email.is_active:
                raise HTTPException(status_code=409, detail="This email belongs to another shop.")
            if found_email.shop_id == actor.shop_id:
                reactivate_user = found_email

    if reactivate_user is not None:
        if reactivate_user.role == Role.OWNER:
            raise HTTPException(status_code=400, detail="This contact belongs to the shop owner.")
        reactivate_user.name = name
        if phone:
            reactivate_user.phone = phone
        if email:
            reactivate_user.email = email
        reactivate_user.is_active = True
        await container.repo.upsert_user(reactivate_user)
        return {"member": reactivate_user.model_dump(mode="json")}

    staff = User(
        user_id=new_id("usr"),
        shop_id=actor.shop_id,
        name=name,
        phone=phone,
        email=email,
        role=Role.STAFF,
        language=actor.language or "en",
        is_active=True,
    )
    await container.repo.upsert_user(staff)
    return {"member": staff.model_dump(mode="json")}


@router.delete("/shop/staff/{user_id}")
async def remove_shop_staff(
    user_id: str,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    if user_id == actor.user_id:
        raise HTTPException(status_code=400, detail="Cannot remove yourself as shop owner.")
    member = await container.repo.get_user(user_id)
    if member is None or member.shop_id != actor.shop_id:
        raise HTTPException(status_code=404, detail="Staff member not found")
    if member.role == Role.OWNER:
        raise HTTPException(status_code=400, detail="Cannot remove another shop owner.")
    member.is_active = False
    await container.repo.upsert_user(member)
    return {"removed": True, "user_id": user_id}


@router.post("/shop/invite-code/rotate")
async def rotate_shop_invite_code(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    shop = await container.repo.get_shop(actor.shop_id)
    if shop is None:
        raise HTTPException(status_code=404, detail="Shop not found")
    shop.invite_code = generate_invite_code()
    await container.repo.upsert_shop(shop)
    return {"invite_code": shop.invite_code}


@router.patch("/shop")
async def update_shop_profile(
    body: UpdateShopRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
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


@router.post("/ledger/manual", status_code=status.HTTP_201_CREATED)
async def create_manual_ledger_entry(
    body: ManualLedgerEntryRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Create a manual sale, credit (udhaar), or payment entry with optional WhatsApp number."""
    target_party_id = (body.party_id or "").strip()
    optional_phone = (body.whatsapp_phone or body.new_party_phone or "").strip()

    if target_party_id:
        party = await container.repo.get_party(actor.shop_id, target_party_id)
        if party is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found")
        if optional_phone and optional_phone != party.phone:
            party.phone = optional_phone
            await container.repo.upsert_party(party)
        target_phone = party.phone
    elif body.new_party_name.strip():
        created = await container.runtime.create_party(
            name=body.new_party_name,
            phone=optional_phone,
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            language=actor.language,
            session_id=body.session_id,
        )
        target_party_id = created.party_id
        target_phone = created.phone
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Choose a customer or enter a new customer name.",
        )

    try:
        txn_type = TransactionType(body.txn_type.strip().lower())
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transaction type '{body.txn_type}'",
        ) from exc

    if txn_type == TransactionType.PAYMENT_RECEIVED:
        if not body.payment_amount_paise or body.payment_amount_paise <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Enter a payment amount greater than zero.",
            )
    elif not body.lines:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add at least one item.",
        )

    line_inputs = [
        ProposalLineInput(
            sku=ln.sku,
            qty=ln.qty,
            unit=ln.unit,
            override_price_paise=ln.override_price_paise,
        )
        for ln in body.lines
    ]

    try:
        prop = await container.runtime.propose_transaction(
            party_id=target_party_id,
            lines=line_inputs,
            txn_type=txn_type,
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id=body.session_id,
            language=actor.language,
            payment_amount_paise=body.payment_amount_paise,
            allow_duplicate_override=True,
            replaces_entry_id=body.replaces_entry_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if prop.policy_status in {
        PolicyStatus.BLOCKED_OUT_OF_STOCK.value,
        PolicyStatus.BLOCKED_DUPLICATE.value,
        PolicyStatus.INVALID.value,
    }:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=prop.policy_reason)

    if prop.requires_owner_approval:
        approval = await container.runtime.request_owner_approval(
            proposal_id=prop.proposal_id,
            reason=prop.policy_reason,
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id=body.session_id,
        )
        return {
            "status": "needs_owner_approval",
            "proposal": prop.model_dump(mode="json"),
            "approval": approval.model_dump(mode="json"),
        }

    confirm_tok, _ = issue_confirm_token(
        secret=container.settings.confirm_token_secret,
        shop_id=actor.shop_id,
        proposal_id=prop.proposal_id,
        payload_hash=prop.payload_hash,
        session_id=body.session_id,
        ttl_seconds=container.settings.confirm_token_ttl_seconds,
    )
    committed = await container.runtime.commit_transaction(
        proposal_id=prop.proposal_id,
        confirm_token=confirm_tok,
        shop_id=actor.shop_id,
        actor_user_id=actor.user_id,
        session_id=body.session_id,
        auto_send_invoice=bool(body.send_whatsapp and target_phone),
    )
    return {
        "status": "committed",
        "entry": committed.model_dump(mode="json"),
        "party_id": target_party_id,
    }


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


@router.get("/owner/digest")
async def get_owner_daily_digest(
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    require_owner(actor)
    shop = await container.repo.get_shop(actor.shop_id)
    parties = await container.repo.list_parties(actor.shop_id)
    items = await container.repo.list_items(actor.shop_id)
    approvals = await container.repo.list_approvals(actor.shop_id)
    po_drafts = await container.repo.list_po_drafts(actor.shop_id)

    due_parties = sorted(
        [p for p in parties if p.outstanding_paise > 0],
        key=lambda p: -p.outstanding_paise,
    )
    total_due = sum(p.outstanding_paise for p in due_parties)
    low_names = [i.name for i in items if i.stock_qty <= i.reorder_level]
    pending_total = sum(1 for a in approvals if a.status == ApprovalStatus.PENDING) + sum(
        1 for p in po_drafts if p.status == "draft_pending_owner_approval"
    )
    digest = await generate_owner_daily_digest(
        shop_name=shop.name if shop else APP_NAME,
        total_due_paise=total_due,
        due_customers_count=len(due_parties),
        top_debtor_name=due_parties[0].name if due_parties else None,
        top_debtor_due_paise=due_parties[0].outstanding_paise if due_parties else 0,
        low_stock_names=low_names,
        pending_approvals_count=pending_total,
        language=actor.language,
        settings=container.settings,
    )
    return digest.model_dump(mode="json")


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


@router.post("/invoices/{entry_id}/send")
async def send_invoice_for_entry(
    entry_id: str,
    body: InvoiceSendRequest,
    actor: AuthenticatedActor = Depends(get_current_actor),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Generate/upgrade and send a transaction's GST invoice PDF via WhatsApp."""
    try:
        res = await container.runtime.send_invoice(
            txn_id=entry_id,
            channel="whatsapp",
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id="ui_invoice_send",
            caption_override=body.caption.strip() or None,
            force_resend=body.force_resend,
            phone_override=body.phone.strip() or None,
            language_override=body.language.strip() or None,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"WhatsApp invoice delivery failed: {exc}") from exc
    inv = await container.repo.get_invoice(actor.shop_id, res.invoice_id)
    return {
        "result": res.model_dump(mode="json"),
        "invoice": inv.model_dump(mode="json") if inv else None,
    }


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
