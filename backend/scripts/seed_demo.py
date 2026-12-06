"""Seed demo shop ('Sri Lakshmi Traders'), customers, items, and supplier."""
import asyncio
from datetime import timedelta
from decimal import Decimal

from ledgerai.config import get_settings
from ledgerai.domain.approvals import create_approval_request
from ledgerai.domain.models import (
    Item,
    LedgerEntry,
    Party,
    ProposalLine,
    ProposalLineInput,
    PurchaseOrderDraft,
    Role,
    Shop,
    Supplier,
    TransactionType,
    User,
    utc_now,
)
from ledgerai.domain.policy_engine import evaluate_proposal
from ledgerai.repositories.base import LedgerRepository
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.repositories.sqlite import SqliteLedgerRepository

DEMO_SHOP_ID = "shop_sri_lakshmi"
DEMO_OWNER_ID = "user_owner_suresh"
DEMO_STAFF_ID = "user_staff_raju"


async def seed_demo_data(repo: LedgerRepository) -> dict[str, str]:
    """Populate `repo` with realistic Indian wholesale/kirana demo data (English-first)."""
    shop = Shop(
        shop_id=DEMO_SHOP_ID,
        name="Sri Lakshmi Traders",
        address="Shop #14, Grain Mandi Road, Bengaluru",
        state_code="29",
        gstin="29AAACS1234F1Z5",
        owner_user_id=DEMO_OWNER_ID,
        owner_phone="+919876543210",
        default_language="en",
        invoice_prefix="INV",
        next_invoice_seq=4090,
        invite_code="SLT482",
    )
    await repo.upsert_shop(shop)

    owner = User(
        user_id=DEMO_OWNER_ID,
        shop_id=DEMO_SHOP_ID,
        name="Suresh",
        phone="+919876543210",
        role=Role.OWNER,
        language="en",
        email="owner@srilakshmitraders.example",
    )
    staff = User(
        user_id=DEMO_STAFF_ID,
        shop_id=DEMO_SHOP_ID,
        name="Raju",
        phone="+919876500001",
        role=Role.STAFF,
        language="en",
        email="staff@srilakshmitraders.example",
    )
    await repo.upsert_user(owner)
    await repo.upsert_user(staff)

    supplier = Supplier(
        supplier_id="sup_balaji",
        shop_id=DEMO_SHOP_ID,
        name="Sri Balaji Mills",
        phone="+919880011223",
        language="en",
    )
    await repo.upsert_supplier(supplier)

    parties = [
        Party(
            party_id="party_ramesh_naidu",
            shop_id=DEMO_SHOP_ID,
            name="Ramesh Naidu",
            aliases=["रमेश नायडू", "ரமேஷ் நாயுடு", "రమేష్ నాయుడు", "ರಮೇಶ್ ನಾಯ್ಡು", "রমেশ নাইডু", "Naidu", "Ramesh bhai"],
            phone="+919845082190",
            address="Market Road, Lane 3",
            state_code="29",
            language="en",
            credit_limit_paise=500_000,   # ₹5,000
            outstanding_paise=430_000,    # ₹4,300
            on_time_score_pct=88,
            last_payment_paise=200_000,
        ),
        Party(
            party_id="party_ramesh_traders",
            shop_id=DEMO_SHOP_ID,
            name="Ramesh Traders",
            aliases=["रमेश ट्रेडर्स", "ரமேஷ் டிரேடர்ஸ்", "రమేష్ ట్రేడర్స్", "ರಮೇಶ್ ಟ್ರೇಡರ್ಸ್", "রমেশ ট্রেডার্স", "Ramesh wholesale"],
            phone="+919845011122",
            address="APMC Yard, Block B",
            state_code="29",
            language="hi",
            credit_limit_paise=2_500_000,
            outstanding_paise=800_000,
            on_time_score_pct=92,
            last_payment_paise=500_000,
        ),
        Party(
            party_id="party_murugan",
            shop_id=DEMO_SHOP_ID,
            name="Murugan",
            aliases=["Murugan Stores", "முருகன்", "मुरुगन", "మురుగన్", "ಮುರುಗನ್", "मुरुगन स्टोअर्स", "মুরুগান"],
            phone="+919840033445",
            address="Gandhi Bazaar",
            state_code="33",
            language="ta",
            credit_limit_paise=1_000_000,
            outstanding_paise=250_000,
            on_time_score_pct=95,
        ),
        Party(
            party_id="party_suresh_k",
            shop_id=DEMO_SHOP_ID,
            name="Suresh",
            aliases=["Suresh Kirana", "सुरेश", "சுரேஷ்", "సురేష్", "ಸುರೇಶ್", "সুরেশ"],
            phone="+919845055667",
            address="Station Road",
            state_code="29",
            language="en",
            credit_limit_paise=800_000,
            outstanding_paise=150_000,
            on_time_score_pct=90,
        ),
        Party(
            party_id="party_lakshmi",
            shop_id=DEMO_SHOP_ID,
            name="Lakshmi",
            aliases=["Lakshmi Provision", "லக்ஷ்மி", "लक्ष्मी", "లక్ష్మి", "ಲಕ್ಷ್ಮಿ", "लक्ष्मी प्रोव्हिजन", "লক্ষ্মী"],
            phone="+919845077889",
            address="Temple Street",
            state_code="29",
            language="te",
            credit_limit_paise=1_200_000,
            outstanding_paise=0,
            on_time_score_pct=98,
        ),
    ]
    for p in parties:
        await repo.upsert_party(p)

    items = [
        Item(
            sku="RICE_SONA_MASOORI",
            shop_id=DEMO_SHOP_ID,
            name="Sona Masoori Rice",
            aliases=[
                "sona masoori",
                "sona masuri",
                "rice",
                "chawal",
                "arisi",
                "चावल",
                "सोना मसूरी",
                "அரிசி",
                "సోనా మసూరి బియ్యం",
                "బియ్యం",
                "ಸೋನಾ ಮಸೂರಿ ಅಕ್ಕಿ",
                "ಅಕ್ಕಿ",
                "तांदूळ",
                "চাল",
            ],
            unit="kg",
            price_paise=5800,  # ₹58/kg
            gst_rate_bps=0,
            hsn="1006",
            stock_qty=Decimal("100"),
            reorder_level=Decimal("25"),
            reorder_qty=Decimal("100"),
            supplier_id="sup_balaji",
        ),
        Item(
            sku="OIL_SUNFLOWER",
            shop_id=DEMO_SHOP_ID,
            name="Sunflower Oil",
            aliases=[
                "oil",
                "tel",
                "ennai",
                "तेल",
                "refined oil",
                "sunflower",
                "எண்ணெய்",
                "నూనె",
                "ಎಣ್ಣೆ",
                "तेल",
                "তেল",
            ],
            unit="litre",
            price_paise=18000,  # ₹180/litre
            gst_rate_bps=0,
            hsn="1512",
            stock_qty=Decimal("25"),
            reorder_level=Decimal("10"),
            reorder_qty=Decimal("40"),
            supplier_id="sup_balaji",
        ),
        Item(
            sku="SUGAR_M30",
            shop_id=DEMO_SHOP_ID,
            name="Sugar (M30)",
            aliases=["sugar", "cheeni", "चीनी", "sakkarai", "சர்க்கரை", "చక్కెర", "ಸಕ್ಕರೆ", "साखर", "চিনি"],
            unit="kg",
            price_paise=4400,  # ₹44/kg
            gst_rate_bps=500,
            hsn="1701",
            stock_qty=Decimal("12"),
            reorder_level=Decimal("25"),
            reorder_qty=Decimal("50"),
            supplier_id="sup_balaji",
        ),
        Item(
            sku="ATTA_WHEAT",
            shop_id=DEMO_SHOP_ID,
            name="Whole Wheat Atta",
            aliases=["atta", "wheat", "gehu", "आटा", "गेहूं", "கோதுமை மாவு", "గోధుమ పిండి", "ಗೋಧಿ ಹಿಟ್ಟು", "गव्हाचे पीठ", "আটা"],
            unit="kg",
            price_paise=4200,
            gst_rate_bps=0,
            hsn="1101",
            stock_qty=Decimal("80"),
            reorder_level=Decimal("20"),
            reorder_qty=Decimal("60"),
            supplier_id="sup_balaji",
        ),
        Item(
            sku="DAL_TOOR",
            shop_id=DEMO_SHOP_ID,
            name="Toor Dal",
            aliases=["toor dal", "dal", "arhar", "दाल", "तुअर दाल", "துவரம் பருப்பு", "కందిపప్పు", "ತೊಗರಿ ಬೇಳೆ", "तूर डाळ", "মসুর ডাল"],
            unit="kg",
            price_paise=13500,
            gst_rate_bps=0,
            hsn="0713",
            stock_qty=Decimal("40"),
            reorder_level=Decimal("15"),
            reorder_qty=Decimal("40"),
            supplier_id="sup_balaji",
        ),
        Item(
            sku="GHEE_COW",
            shop_id=DEMO_SHOP_ID,
            name="Pure Cow Ghee",
            aliases=["ghee", "desi ghee", "घी", "நெய்", "నెయ్యి", "ತುಪ್ಪ", "तूप", "ঘি"],
            unit="litre",
            price_paise=56000,
            gst_rate_bps=1200,
            hsn="0405",
            stock_qty=Decimal("15"),
            reorder_level=Decimal("5"),
            reorder_qty=Decimal("15"),
            supplier_id="sup_balaji",
        ),
    ]
    for it in items:
        await repo.upsert_item(it)

    # Seed initial recent ledger entries so Today's entries & KPIs are populated immediately
    # (Ramesh Naidu stays at ₹4,300 due / ₹5,000 limit so the primary demo still triggers over-limit)
    now = utc_now()
    seed_entries = [
        LedgerEntry(
            entry_id="led_seed_1",
            shop_id=DEMO_SHOP_ID,
            party_id="party_ramesh_traders",
            party_name="Ramesh Traders",
            txn_type=TransactionType.CREDIT_SALE,
            lines=[
                ProposalLine(
                    sku="OIL_SUNFLOWER",
                    item_name="Sunflower Oil",
                    qty=Decimal("10"),
                    unit="litre",
                    unit_price_paise=18000,
                    line_total_paise=180000,
                )
            ],
            subtotal_paise=180000,
            total_paise=180000,
            balance_delta_paise=180000,
            balance_after_paise=800000,
            idempotency_key="seed:1",
            created_by_user_id=DEMO_STAFF_ID,
            session_id="sess_seed_1",
            created_at=now - timedelta(hours=2),
        ),
        LedgerEntry(
            entry_id="led_seed_2",
            shop_id=DEMO_SHOP_ID,
            party_id="party_murugan",
            party_name="Murugan",
            txn_type=TransactionType.CREDIT_SALE,
            lines=[
                ProposalLine(
                    sku="RICE_SONA_MASOORI",
                    item_name="Sona Masoori Rice",
                    qty=Decimal("10"),
                    unit="kg",
                    unit_price_paise=5800,
                    line_total_paise=58000,
                )
            ],
            subtotal_paise=58000,
            total_paise=58000,
            balance_delta_paise=58000,
            balance_after_paise=250000,
            idempotency_key="seed:2",
            created_by_user_id=DEMO_STAFF_ID,
            session_id="sess_seed_2",
            created_at=now - timedelta(hours=1),
        ),
        LedgerEntry(
            entry_id="led_seed_3",
            shop_id=DEMO_SHOP_ID,
            party_id="party_ramesh_naidu",
            party_name="Ramesh Naidu",
            txn_type=TransactionType.PAYMENT_RECEIVED,
            lines=[],
            subtotal_paise=200000,
            total_paise=200000,
            balance_delta_paise=-200000,
            balance_after_paise=430000,
            idempotency_key="seed:3",
            created_by_user_id=DEMO_STAFF_ID,
            session_id="sess_seed_3",
            created_at=now - timedelta(minutes=35),
        ),
    ]
    for e in seed_entries:
        existing_e = await repo.get_ledger_entry(DEMO_SHOP_ID, e.entry_id)
        if existing_e is None:
            if hasattr(repo, "ledger_entries"):
                repo.ledger_entries[(DEMO_SHOP_ID, e.entry_id)] = e  # type: ignore[attr-defined]

    # Seed 1 pending owner approval for Suresh Kirana (₹7,000 + ₹1,500 = ₹8,500 > ₹8,000 limit)
    suresh_party = await repo.get_party(DEMO_SHOP_ID, "party_suresh_k")
    items_map = {it.sku: it for it in items}
    if suresh_party is not None and not await repo.list_approvals(DEMO_SHOP_ID):
        prop = evaluate_proposal(
            shop=shop,
            party=suresh_party,
            txn_type=TransactionType.CREDIT_SALE,
            line_inputs=[ProposalLineInput(sku="GHEE_COW", qty=Decimal("12"))],
            items_by_sku=items_map,
            recent_entries=[],
            session_id="sess_seed_apr",
            created_by_user_id=DEMO_STAFF_ID,
            language="en",
        )
        await repo.save_proposal(prop)
        apr = create_approval_request(proposal=prop, reason=prop.policy_reason)
        await repo.save_approval(apr)

    # Seed 1 pending Stock Purchase Order approval for low-stock Sunflower Cooking Oil
    if not await repo.list_po_drafts(DEMO_SHOP_ID):
        po_seed = PurchaseOrderDraft(
            po_id="po_seed_oil_1",
            shop_id=DEMO_SHOP_ID,
            sku="OIL_SUNFLOWER",
            item_name="Fortune Sunflower Oil (1L)",
            qty=Decimal("40"),
            unit="litre",
            supplier_id="sup_balaji",
            supplier_name="Sri Balaji Mills",
            message_text="Stock below reorder level (8L left). Order 40L from Sri Balaji Mills.",
            language="en",
            status="draft_pending_owner_approval",
        )
        await repo.save_po_draft(po_seed)

    return {
        "shop_id": DEMO_SHOP_ID,
        "owner_id": DEMO_OWNER_ID,
        "staff_id": DEMO_STAFF_ID,
        "parties": str(len(parties)),
        "items": str(len(items)),
    }


async def _main() -> None:
    settings = get_settings()
    repo: LedgerRepository
    if settings.repo_backend == "sqlite":
        repo = SqliteLedgerRepository(settings.sqlite_db_path)
    else:
        repo = InMemoryLedgerRepository()
    summary = await seed_demo_data(repo)
    print("Seeded demo shop:", summary)


if __name__ == "__main__":
    asyncio.run(_main())
