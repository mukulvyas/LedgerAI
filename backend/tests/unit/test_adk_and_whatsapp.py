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
)
from ledgerai.config import Settings
from ledgerai.gateway.live_session import FakeLiveTransport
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


def test_whatsapp_webhook_hmac_approval_and_staff_rejection(tmp_path: Path) -> None:
    app_secret = "wa-test-secret-key"
    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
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
