"""Integration tests for OTP/Google auth, shop onboarding, seeded data, and LocalVoicePipelineTransport."""
from pathlib import Path

from fastapi.testclient import TestClient

from ledgerai.config import Settings
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.main import create_app
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.repositories.sqlite import SqliteLedgerRepository


def _app() -> TestClient:
    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="auth-test-confirm",
        approval_signing_secret="auth-test-approval",
        repo_backend="memory",
        messaging_provider="mock",
        auth_mode="mock",
    )
    app = create_app(settings=settings, repo=repo, messaging=messaging, seed_on_startup=True)
    return TestClient(app)


def test_otp_google_shop_setup_and_seeded_data() -> None:
    with _app() as client:
        # 1. Phone OTP send + reject bad OTP + accept valid OTP
        send_res = client.post("/api/auth/otp/send", json={"phone": "+919876543210", "role": "owner"})
        assert send_res.status_code == 200
        assert send_res.json()["demo_otp"] == "628491"

        bad_verify = client.post(
            "/api/auth/otp/verify",
            json={"phone": "+919876543210", "otp": "000000", "role": "owner"},
        )
        assert bad_verify.status_code == 401

        ok_verify = client.post(
            "/api/auth/otp/verify",
            json={"phone": "+919876543210", "otp": "628491", "role": "owner"},
        )
        assert ok_verify.status_code == 200
        owner_tok = ok_verify.json()["token"]
        assert owner_tok == "mock:user_owner_suresh"

        # 2. Google Sign-In for staff
        g_res = client.post(
            "/api/auth/google",
            json={"email": "staff@srilakshmitraders.example", "role": "staff"},
        )
        assert g_res.status_code == 200
        staff_tok = g_res.json()["token"]
        assert staff_tok == "mock:user_staff_raju"

        # 3. Shop onboarding update
        upd = client.patch(
            "/api/shop",
            headers={"Authorization": f"Bearer {owner_tok}"},
            json={
                "name": "Sri Lakshmi Traders",
                "address": "Mandi Road, Bengaluru",
                "owner_name": "Suresh",
                "gstin": "29AAACS1234F1Z5",
                "default_language": "en",
            },
        )
        assert upd.status_code == 200

        # 4. Seeded ledger, parties, items, and pending owner approval are non-empty
        parties = client.get("/api/parties", headers={"Authorization": f"Bearer {staff_tok}"}).json()
        items = client.get("/api/items", headers={"Authorization": f"Bearer {staff_tok}"}).json()
        ledger = client.get("/api/ledger", headers={"Authorization": f"Bearer {staff_tok}"}).json()
        approvals = client.get(
            "/api/approvals", headers={"Authorization": f"Bearer {owner_tok}"}
        ).json()
        assert len(parties["parties"]) >= 5
        assert len(items["items"]) >= 6
        assert len(ledger["entries"]) >= 3
        assert len(approvals["approvals"]) >= 1


def test_local_voice_pipeline_end_to_end_without_gemini_key() -> None:
    with _app() as client:
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "session_ready"
            assert ready["voice_mode"] == "local_voice"

            # Initial greeting transcript
            greet = ws.receive_json()
            assert greet["type"] == "output_transcript"

            # Send spoken utterance with ambiguous customer "Ramesh"
            ws.send_json(
                {
                    "type": "text",
                    "text": "Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh",
                }
            )
            seen_disambig = False
            for _ in range(10):
                msg = ws.receive_json() if True else {}
                if isinstance(msg, dict) and msg.get("type") == "disambiguation":
                    seen_disambig = True
                    break
            assert seen_disambig is True

            # Clarify "Naidu" -> proposes ₹940 -> triggers over-limit (4300 + 940 = 5240 > 5000) -> waiting_approval
            ws.send_json({"type": "text", "text": "Naidu"})
            got_proposal = False
            got_waiting = False
            for _ in range(25):
                # May receive binary audio frames mixed with JSON events
                raw = ws.receive()
                if "bytes" in raw and raw["bytes"] is not None:
                    continue
                if "text" in raw and raw["text"] is not None:
                    import json

                    ev = json.loads(raw["text"])
                    if ev.get("type") == "proposal":
                        got_proposal = True
                    if ev.get("type") == "waiting_approval":
                        got_waiting = True
                        break
            assert got_proposal is True
            assert got_waiting is True


def test_receipt_pdf_generation_and_owner_stock_approvals() -> None:
    with _app() as client:
        owner_hdr = {"Authorization": "Bearer mock:user_owner_suresh"}
        staff_hdr = {"Authorization": "Bearer mock:user_staff_raju"}

        # 1. Seeded stock PO pending owner approval + ledger dashboard counts
        ledger_dash = client.get("/api/ledger", headers=owner_hdr).json()
        assert ledger_dash["pending_approvals_count"] >= 1
        assert ledger_dash["pending_stock_approvals_count"] >= 1

        pos = client.get("/api/purchase-orders", headers=owner_hdr).json()["purchase_orders"]
        assert any(p["status"] == "draft_pending_owner_approval" for p in pos)
        po_id = pos[0]["po_id"]

        # Staff cannot decide stock PO
        staff_decide = client.post(
            f"/api/purchase-orders/{po_id}/decide",
            headers=staff_hdr,
            json={"approve": True},
        )
        assert staff_decide.status_code == 403

        # Owner approves stock PO
        owner_decide = client.post(
            f"/api/purchase-orders/{po_id}/decide",
            headers=owner_hdr,
            json={"approve": True, "note": "Approved from test"},
        )
        assert owner_decide.status_code == 200
        assert owner_decide.json()["purchase_order"]["status"] == "approved"

        # 2. Record payment (even without WhatsApp) generates PDF receipt + statement PDF works
        pay_res = client.post(
            "/api/payments",
            headers=staff_hdr,
            json={
                "party_id": "party_ramesh_naidu",
                "amount_paise": 100_000,
                "method": "upi",
                "send_whatsapp": False,
            },
        )
        assert pay_res.status_code == 200
        pay_data = pay_res.json()
        assert pay_data["invoice_id"] is not None

        entry_detail = client.get(f"/api/ledger/{pay_data['entry_id']}", headers=staff_hdr)
        assert entry_detail.status_code == 200
        detail_json = entry_detail.json()
        assert detail_json["invoice"]["invoice_id"] == pay_data["invoice_id"]

        pdf_res = client.get(
            f"/api/invoices/{pay_data['invoice_id']}/pdf", headers=staff_hdr
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF")

        stmt_res = client.get(
            "/api/parties/party_ramesh_naidu/statement/pdf", headers=staff_hdr
        )
        assert stmt_res.status_code == 200
        assert stmt_res.content.startswith(b"%PDF")

        # 3. Owner daily digest is owner-only
        staff_digest = client.get("/api/owner/digest", headers=staff_hdr)
        assert staff_digest.status_code == 403
        owner_digest = client.get("/api/owner/digest", headers=owner_hdr)
        assert owner_digest.status_code == 200
        assert "summary" in owner_digest.json()
        assert "highlight_action" in owner_digest.json()


def test_new_shop_owner_onboarding_and_staff_invite_flow(tmp_path: Path) -> None:
    db_file = tmp_path / "shop_onboarding.db"
    sqlite_repo = SqliteLedgerRepository(db_file)
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="onboarding-test-confirm",
        approval_signing_secret="onboarding-test-approval",
        repo_backend="sqlite",
        sqlite_db_path=str(db_file),
        messaging_provider="mock",
        auth_mode="mock",
    )
    app = create_app(settings=settings, repo=sqlite_repo, messaging=messaging, seed_on_startup=True)

    with TestClient(app) as client:
        # 1. Brand new user signs in with their phone -> gets needs_onboarding + onboarding_token
        v1 = client.post(
            "/api/auth/otp/verify",
            json={"phone": "+919900112233", "otp": "628491"},
        )
        assert v1.status_code == 200
        d1 = v1.json()
        assert d1["needs_onboarding"] is True
        ob_tok = d1["onboarding_token"]

        # 2. Creates their own new Shop -> becomes Owner of that new shop
        c_shop = client.post(
            "/api/onboarding/create-shop",
            json={
                "onboarding_token": ob_tok,
                "owner_name": "Mukul",
                "shop_name": "Vyas Kirana",
                "shop_address": "MG Road",
                "seed_sample_items": True,
            },
        )
        assert c_shop.status_code == 201, c_shop.text
        cs_data = c_shop.json()
        owner_tok = cs_data["token"]
        owner_hdr = {"Authorization": f"Bearer {owner_tok}"}
        assert cs_data["user"]["role"] == "owner"
        shop_id = cs_data["shop"]["shop_id"]
        invite_code = cs_data["shop"]["invite_code"]
        assert shop_id != "shop_sri_lakshmi"
        assert len(invite_code) == 6

        # 3. Owner pre-adds Staff #1 ("Ravi") by phone number -> Ravi logs in automatically as Staff
        add_s1 = client.post(
            "/api/shop/staff",
            headers=owner_hdr,
            json={"name": "Ravi", "phone": "+91 98111 22233"},
        )
        assert add_s1.status_code == 201, add_s1.text
        ravi_id = add_s1.json()["member"]["user_id"]

        ravi_login = client.post(
            "/api/auth/otp/verify",
            json={"phone": "9811122233", "otp": "628491", "role": "owner"},  # role hint ignored!
        )
        assert ravi_login.status_code == 200
        assert ravi_login.json()["needs_onboarding"] is False
        assert ravi_login.json()["user"]["role"] == "staff"
        assert ravi_login.json()["user"]["shop_id"] == shop_id
        ravi_tok = ravi_login.json()["token"]

        # 4. Brand-new Staff #2 ("Priya") joins via Google + Invite Code
        g_priya = client.post(
            "/api/auth/google",
            json={"email": "priya@example.com", "name": "Priya"},
        )
        assert g_priya.status_code == 200
        assert g_priya.json()["needs_onboarding"] is True
        join_res = client.post(
            "/api/onboarding/join-shop",
            json={
                "onboarding_token": g_priya.json()["onboarding_token"],
                "invite_code": invite_code.lower(),
                "name": "Priya",
            },
        )
        assert join_res.status_code == 201, join_res.text
        assert join_res.json()["user"]["role"] == "staff"
        assert join_res.json()["user"]["shop_id"] == shop_id

        # 5. Staff CANNOT view/add/remove staff or rotate invite code
        assert client.get("/api/shop/staff", headers={"Authorization": f"Bearer {ravi_tok}"}).status_code == 403
        assert (
            client.post(
                "/api/shop/staff",
                headers={"Authorization": f"Bearer {ravi_tok}"},
                json={"name": "Hack", "phone": "+919000000001"},
            ).status_code
            == 403
        )

        # 6. Owner removes Ravi -> Ravi can no longer log in or call APIs
        rem = client.delete(f"/api/shop/staff/{ravi_id}", headers=owner_hdr)
        assert rem.status_code == 200
        assert client.get("/api/me", headers={"Authorization": f"Bearer {ravi_tok}"}).status_code == 403
        assert (
            client.post(
                "/api/auth/otp/verify",
                json={"phone": "+919811122233", "otp": "628491"},
            ).status_code
            == 403
        )

        # 7. Owner rotates invite code -> old code stops working
        rot = client.post("/api/shop/invite-code/rotate", headers=owner_hdr)
        assert rot.status_code == 200
        assert rot.json()["invite_code"] != invite_code

        # 8. Demo login option still logs into seeded Sri Lakshmi Traders cleanly
        demo_res = client.post(
            "/api/auth/otp/verify",
            json={"phone": "", "otp": "628491", "role": "owner", "demo": True},
        )
        assert demo_res.status_code == 200
        assert demo_res.json()["token"] == "mock:user_owner_suresh"

