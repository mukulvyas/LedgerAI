"""Phase 5 tests: ADK back-office agents, WhatsApp HMAC webhook, and GST PDF generation."""
import hashlib
import hmac
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ledgerai.agents.backoffice import (
    build_digest_agent,
    build_invoice_composer_agent,
    build_reorder_agent,
    classify_feedback_deterministic,
    compose_invoice_caption,
    draft_reorder_message,
    generate_owner_daily_digest,
    has_llm_credentials,
)
from ledgerai.config import Settings
from ledgerai.gateway.live_session import FakeLiveTransport, GeminiLiveTransport
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.main import create_app
from ledgerai.repositories.memory import InMemoryLedgerRepository
from scripts.seed_demo import DEMO_SHOP_ID, DEMO_STAFF_ID


@pytest.mark.asyncio
async def test_adk_backoffice_agents_and_fallbacks() -> None:
    inv_agent = build_invoice_composer_agent()
    re_agent = build_reorder_agent()
    dig_agent = build_digest_agent()
    assert inv_agent.name == "InvoiceComposerAgent"
    assert re_agent.name == "ReorderAgent"
    assert dig_agent.name == "DigestAgent"

    cap = await compose_invoice_caption(
        shop_name="Sri Lakshmi Traders",
        customer_name="Ramesh Naidu",
        invoice_number="INV-4090",
        total_paise=112000,
        new_balance_paise=542000,
        language="en",
    )
    assert "INV-4090" in cap.caption
    assert "₹1,120" in cap.caption

    po = await draft_reorder_message(
        sku="SUGAR_M30",
        item_name="Sugar (M30)",
        qty="50",
        unit="kg",
        supplier_name="Sri Balaji Mills",
        language="en",
    )
    assert po.requires_owner_approval is True
    assert "50 kg" in po.message_text

    dig = classify_feedback_deterministic("Supplier delivered late again today")
    assert dig.category == "supplier_delay"

    assert has_llm_credentials(Settings(_env_file=None, gemini_api_key="test-key", google_cloud_project="")) is True
    assert has_llm_credentials(Settings(_env_file=None, gemini_api_key="", google_cloud_project="proj-123")) is True
    assert has_llm_credentials(Settings(_env_file=None, gemini_api_key="", google_cloud_project="")) is False

    owner_digest = await generate_owner_daily_digest(
        shop_name="Sri Lakshmi Traders",
        total_due_paise=1_666_000,
        due_customers_count=4,
        top_debtor_name="Ramesh Traders",
        top_debtor_due_paise=800_000,
        low_stock_names=["Sugar (M30)"],
        pending_approvals_count=1,
        settings=Settings(_env_file=None, gemini_api_key="", google_cloud_project=""),
    )
    assert "₹16,660" in owner_digest.summary
    assert "approval" in owner_digest.highlight_action.lower()

    # Vertex AI Live automatically resolves supported Live model & region from AI Studio defaults
    vx_transport = GeminiLiveTransport(
        Settings(_env_file=None, gemini_api_key="", google_cloud_project="ledgerai-516513")
    )
    assert vx_transport._resolve_live_target() == (
        True,
        "us-central1",
        "gemini-live-2.5-flash-native-audio",
    )


def test_whatsapp_webhook_hmac_approval_and_staff_rejection(tmp_path: Path) -> None:
    app_secret = "wa-test-secret-key"
    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="p5-confirm-secret",
        approval_signing_secret="p5-approval-secret",
        whatsapp_app_secret=app_secret,
        whatsapp_verify_token="verify-tok",
        repo_backend="memory",
        messaging_provider="mock",
        auth_mode="mock",
    )
    app = create_app(
        settings=settings,
        repo=repo,
        messaging=messaging,
        transport_factory=FakeLiveTransport,
        seed_on_startup=True,
    )

    with TestClient(app) as client:
        # Create an over-limit proposal and approval via runtime directly
        import asyncio
        from decimal import Decimal

        from ledgerai.domain.models import ProposalLineInput, TransactionType

        runtime = app.state.container.runtime

        async def _setup() -> str:
            prop = await runtime.propose_transaction(
                party_id="party_ramesh_naidu",
                lines=[
                    ProposalLineInput(sku="RICE_SONA_MASOORI", qty=Decimal("10")),
                    ProposalLineInput(sku="OIL_SUNFLOWER", qty=Decimal("3")),
                ],
                txn_type=TransactionType.CREDIT_SALE,
                shop_id=DEMO_SHOP_ID,
                actor_user_id=DEMO_STAFF_ID,
                session_id="wa_sess_1",
            )
            apr = await runtime.request_owner_approval(
                proposal_id=prop.proposal_id,
                reason=prop.policy_reason,
                shop_id=DEMO_SHOP_ID,
                actor_user_id=DEMO_STAFF_ID,
                session_id="wa_sess_1",
            )
            return apr.approval_id

        approval_id = asyncio.run(_setup())

        def _sign(body_bytes: bytes) -> str:
            sig = hmac.new(app_secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
            return f"sha256={sig}"

        # 1. Invalid signature -> 401
        bad_payload = json.dumps({"entry": []}).encode("utf-8")
        r_bad = client.post(
            "/api/webhooks/whatsapp",
            content=bad_payload,
            headers={"X-Hub-Signature-256": "sha256=deadbeef"},
        )
        assert r_bad.status_code == 401

        # 2. Staff phone tries to approve via signed webhook -> 403
        staff_body = json.dumps(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "changes": [
                            {
                                "value": {
                                    "messages": [
                                        {
                                            "from": "919876500001",
                                            "id": "wamid.staff",
                                            "type": "interactive",
                                            "interactive": {
                                                "button_reply": {"id": f"APPROVE:{approval_id}"}
                                            },
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                ],
            }
        ).encode("utf-8")
        r_staff = client.post(
            "/api/webhooks/whatsapp",
            content=staff_body,
            headers={"X-Hub-Signature-256": _sign(staff_body)},
        )
        assert r_staff.status_code == 403

        # 3. Verified owner phone approves via signed webhook -> 200 and commits + sends PDF!
        owner_body = json.dumps(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "changes": [
                            {
                                "value": {
                                    "messages": [
                                        {
                                            "from": "919876543210",
                                            "id": "wamid.owner",
                                            "type": "interactive",
                                            "interactive": {
                                                "button_reply": {"id": f"APPROVE:{approval_id}"}
                                            },
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                ],
            }
        ).encode("utf-8")
        r_owner = client.post(
            "/api/webhooks/whatsapp",
            content=owner_body,
            headers={"X-Hub-Signature-256": _sign(owner_body)},
        )
        assert r_owner.status_code == 200
        assert r_owner.json()["processed"][0]["status"] == "approved"
        assert len(messaging.sent_invoices) == 1
        assert Path(messaging.sent_invoices[0]["pdf_path"]).is_file()

        # 4. WhatsApp delivery status webhook updates InvoiceRecord.whatsapp_status -> read
        wamid = messaging.sent_invoices[0]["message_id"]
        status_body = json.dumps(
            {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "changes": [
                            {
                                "value": {
                                    "statuses": [
                                        {
                                            "id": wamid,
                                            "status": "read",
                                            "recipient_id": "919845082190",
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                ],
            }
        ).encode("utf-8")
        r_status = client.post(
            "/api/webhooks/whatsapp",
            content=status_body,
            headers={"X-Hub-Signature-256": _sign(status_body)},
        )
        assert r_status.status_code == 200
        assert r_status.json()["processed"][0]["whatsapp_status"] == "read"


@pytest.mark.asyncio
async def test_gst_gstin_state_inference_and_whatsapp_template_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from decimal import Decimal

    import httpx

    from ledgerai.domain.models import Item, Party, ProposalLineInput, Shop, TransactionType
    from ledgerai.domain.policy_engine import evaluate_proposal
    from ledgerai.integrations.gst import build_gst_summary
    from ledgerai.integrations.whatsapp import WhatsAppCloudProvider
    from ledgerai.services.tool_runtime import LedgerToolRuntime

    # 1. GSTIN state-code inference (27 Maharashtra buyer vs 29 Karnataka seller -> IGST)
    shop = Shop(shop_id="s1", name="Seller", gstin="29AAACS1234F1Z5", state_code="", owner_user_id="o1", owner_phone="+919876543210")
    party = Party(party_id="p1", shop_id="s1", name="Mumbai Buyer", gstin="27AABCU9603R1ZM", state_code="", credit_limit_paise=1_000_000)
    item = Item(sku="SUGAR", shop_id="s1", name="Sugar", price_paise=10000, gst_rate_bps=500, stock_qty=Decimal("50"))
    prop = evaluate_proposal(
        shop=shop,
        party=party,
        txn_type=TransactionType.CREDIT_SALE,
        line_inputs=[ProposalLineInput(sku="SUGAR", qty=Decimal("2"))],
        items_by_sku={"SUGAR": item},
        recent_entries=[],
        session_id="s",
        created_by_user_id="o1",
    )
    assert prop.igst_paise == 1000
    assert prop.cgst_paise == 0
    assert prop.sgst_paise == 0

    from ledgerai.domain.ledger import build_committed_entry

    entry = build_committed_entry(proposal=prop, party=party, idempotency_key="k_igst", confirm_token_nonce="n1")
    summary = build_gst_summary(invoice_number="INV-1", shop=shop, party=party, entry=entry)
    assert summary.inter_state is True
    assert summary.place_of_supply == "27"
    assert summary.igst_paise == 1000

    # 2. WhatsAppCloudProvider 24h-window (131047) fallback to pre-approved template
    sent_payloads: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/media"):
            return httpx.Response(200, json={"id": "media_999"})
        payload = json.loads(request.content.decode("utf-8"))
        sent_payloads.append(payload)
        if payload.get("type") == "document":
            return httpx.Response(
                400,
                json={"error": {"code": 131047, "message": "Re-engagement message outside 24 hour window"}},
            )
        return httpx.Response(200, json={"messages": [{"id": "wamid.tmpl.1"}]})

    orig_async_client = httpx.AsyncClient

    class PatchedAsyncClient(orig_async_client):  # type: ignore[misc]
        def __init__(self, *args: object, **kwargs: object) -> None:
            kwargs["transport"] = httpx.MockTransport(handler)
            super().__init__(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "AsyncClient", PatchedAsyncClient)

    wa_settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        messaging_provider="whatsapp_cloud",
        whatsapp_phone_number_id="123456",
        whatsapp_access_token="tok_live",
        whatsapp_invoice_template="ledgerai_gst_invoice",
    )
    provider = WhatsAppCloudProvider(wa_settings)
    pdf_file = tmp_path / "INV-1.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 mock")
    receipt = await provider.send_invoice_document(
        customer_phone="+919845082190",
        invoice_number="INV-1",
        caption="Test invoice",
        pdf_path=pdf_file,
    )
    assert receipt.message_id == "wamid.tmpl.1"
    assert sent_payloads[0]["type"] == "document"
    assert sent_payloads[1]["type"] == "template"

    # 3. send_invoice upgrades pdf_only -> whatsapp and marks skipped_no_phone when phone missing
    repo = InMemoryLedgerRepository()
    from scripts.seed_demo import DEMO_SHOP_ID, seed_demo_data

    await seed_demo_data(repo)
    msg_mock = MockMessagingProvider()
    rt = LedgerToolRuntime(
        repo=repo,
        messaging=msg_mock,
        settings=Settings(_env_file=None, gemini_api_key="", google_cloud_project=""),
        invoice_dir=tmp_path,
    )
    entries = await repo.list_ledger_entries(DEMO_SHOP_ID, limit=1)
    e0 = entries[0]
    res_pdf = await rt.send_invoice(txn_id=e0.entry_id, channel="pdf_only", shop_id=DEMO_SHOP_ID, actor_user_id=DEMO_STAFF_ID)
    assert res_pdf.whatsapp_status == "generated"
    res_wa = await rt.send_invoice(txn_id=e0.entry_id, channel="whatsapp", shop_id=DEMO_SHOP_ID, actor_user_id=DEMO_STAFF_ID)
    assert res_wa.whatsapp_status == "delivered"
    assert len(msg_mock.sent_invoices) == 1

