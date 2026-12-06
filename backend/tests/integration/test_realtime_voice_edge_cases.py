"""End-to-end WebSocket tests for real-time voice corrections, post-save amendments, price overrides, and cancellations."""
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ledgerai.config import Settings
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.main import create_app
from ledgerai.repositories.memory import InMemoryLedgerRepository


def _app(*, undo_window_seconds: int = 30) -> TestClient:
    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="realtime-voice-test-confirm",
        approval_signing_secret="realtime-voice-test-approval",
        repo_backend="memory",
        messaging_provider="mock",
        auth_mode="mock",
        undo_window_seconds=undo_window_seconds,
    )
    app = create_app(settings=settings, repo=repo, messaging=messaging, seed_on_startup=True)
    return TestClient(app)


def _send_and_collect(ws: Any, text: str, max_events: int = 25) -> list[dict[str, Any]]:
    ws.send_json({"type": "text", "text": text})
    events: list[dict[str, Any]] = []
    for _ in range(max_events):
        raw = ws.receive()
        if "bytes" in raw and raw["bytes"] is not None:
            continue
        if "text" in raw and raw["text"] is not None:
            ev = json.loads(raw["text"])
            events.append(ev)
            ev_type = ev.get("type")
            if ev_type in {"turn_complete", "proposal_cancelled", "disambiguation", "waiting_approval"}:
                break
    return events


def _drain_until_idle(ws: Any, count: int = 2) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for _ in range(count):
        raw = ws.receive()
        if "text" in raw and raw["text"] is not None:
            events.append(json.loads(raw["text"]))
    return events


def test_presave_realtime_qty_price_add_remove_type_and_cancel() -> None:
    with _app() as client:
        staff_hdr = {"Authorization": "Bearer mock:user_staff_raju"}
        before_entries = client.get("/api/ledger", headers=staff_hdr).json()["entries"]

        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            _drain_until_idle(ws, 2)  # session_ready + initial greeting

            # 1. Start draft: 5L oil on credit for Murugan
            evs1 = _send_and_collect(ws, "5 litre oil on credit for Murugan")
            prop1 = next(e["proposal"] for e in evs1 if e.get("type") == "proposal")
            assert prop1["party_name"] == "Murugan"
            assert "5 litre" in prop1["readback_text"]

            # 2. Change qty without repeating item name: "no, make it 10 litre"
            evs2 = _send_and_collect(ws, "no, make it 10 litre")
            prop2 = next(e["proposal"] for e in evs2 if e.get("type") == "proposal")
            assert "10 litre" in prop2["readback_text"]
            assert prop2["total_paise"] == prop1["total_paise"] * 2

            # 3. Override unit price mid-flow: "rate 140 per litre" (10 * ₹140 = ₹1,400 + GST)
            evs3 = _send_and_collect(ws, "rate 140 per litre")
            prop3 = next(e["proposal"] for e in evs3 if e.get("type") == "proposal")
            assert prop3["total_paise"] != prop2["total_paise"]
            assert prop3["subtotal_paise"] == 140_000

            # 4. Add another item: "also add 5 kg sugar"
            evs4 = _send_and_collect(ws, "also add 5 kg sugar")
            prop4 = next(e["proposal"] for e in evs4 if e.get("type") == "proposal")
            assert "Sugar" in prop4["readback_text"]
            assert "Oil" in prop4["readback_text"]

            # 5. Remove sugar: "remove sugar"
            evs5 = _send_and_collect(ws, "remove sugar")
            prop5 = next(e["proposal"] for e in evs5 if e.get("type") == "proposal")
            assert "Sugar" not in prop5["readback_text"]
            assert "10 litre" in prop5["readback_text"]

            # 6. Switch to cash: "make it cash"
            evs6 = _send_and_collect(ws, "make it cash")
            prop6 = next(e["proposal"] for e in evs6 if e.get("type") == "proposal")
            assert prop6["txn_type"] == "cash_sale"

            # 7. Cancel before saving: nothing committed!
            evs7 = _send_and_collect(ws, "cancel")
            assert any(e.get("type") == "proposal_cancelled" for e in evs7)

        after_entries = client.get("/api/ledger", headers=staff_hdr).json()["entries"]
        assert len(after_entries) == len(before_entries)


def test_postsave_hinglish_amendment_and_cancel_edge_cases() -> None:
    with _app() as client:
        staff_hdr = {"Authorization": "Bearer mock:user_staff_raju"}
        items_before = {
            i["sku"]: float(i["stock_qty"])
            for i in client.get("/api/items", headers=staff_hdr).json()["items"]
        }
        oil_start = items_before["OIL_SUNFLOWER"]
        parties_before = {
            p["party_id"]: p["outstanding_paise"]
            for p in client.get("/api/parties", headers=staff_hdr).json()["parties"]
        }
        murugan_start = parties_before["party_murugan"]

        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            _drain_until_idle(ws, 2)

            # 1. Create and commit mistaken 5L entry for Murugan
            evs1 = _send_and_collect(ws, "5 litre oil on credit for Murugan")
            prop1 = next(e["proposal"] for e in evs1 if e.get("type") == "proposal")
            five_l_total = prop1["total_paise"]

            evs_yes = _send_and_collect(ws, "yes")
            comm1 = next(e["data"] for e in evs_yes if e.get("type") == "committed")
            first_entry_id = comm1["entry_id"]

            # Verify 5L committed cleanly
            items_mid = {
                i["sku"]: float(i["stock_qty"])
                for i in client.get("/api/items", headers=staff_hdr).json()["items"]
            }
            assert items_mid["OIL_SUNFLOWER"] == oil_start - 5.0

            # 2. User realizes mistake AFTER saving and says Hinglish correction
            evs_fix = _send_and_collect(
                ws, "ye bande ka 10 litre oil hona tha par 5 hai make it 10"
            )
            prop_fix = next(e["proposal"] for e in evs_fix if e.get("type") == "proposal")
            assert prop_fix["replaces_entry_id"] == first_entry_id
            assert "10 litre" in prop_fix["readback_text"]
            assert prop_fix["total_paise"] == five_l_total * 2

            # Confirm amendment -> atomically reverses 5L and saves 10L
            evs_fix_yes = _send_and_collect(ws, "haan")
            comm2 = next(e["data"] for e in evs_fix_yes if e.get("type") == "committed")
            assert comm2["total_paise"] == five_l_total * 2
            assert comm2["balance_after_paise"] == murugan_start + (five_l_total * 2)

            ledger_after = client.get("/api/ledger", headers=staff_hdr).json()["entries"]
            orig_row = next(e for e in ledger_after if e["entry_id"] == first_entry_id)
            assert orig_row["reversed_by_entry_id"] is not None

            items_after_fix = {
                i["sku"]: float(i["stock_qty"])
                for i in client.get("/api/items", headers=staff_hdr).json()["items"]
            }
            # Net stock must be oil_start - 10, NOT oil_start - 15!
            assert items_after_fix["OIL_SUNFLOWER"] == oil_start - 10.0

            # 3. Cancel named customer's entry by voice: "Murugan ki entry cancel karo"
            evs_cancel = _send_and_collect(ws, "Murugan ki entry cancel karo")
            assert any(e.get("type") == "reversed" for e in evs_cancel)

            items_after_cancel = {
                i["sku"]: float(i["stock_qty"])
                for i in client.get("/api/items", headers=staff_hdr).json()["items"]
            }
            assert items_after_cancel["OIL_SUNFLOWER"] == oil_start

            # 4. Cancelling again on Murugan hits his older seeded entry (past 30s staff window) -> speaks clear Owner hint
            evs_old_cancel = _send_and_collect(ws, "Murugan ki entry cancel karo")
            outs_old = " ".join(
                e["text"] for e in evs_old_cancel if e.get("type") == "output_transcript"
            ).lower()
            assert "owner" in outs_old

            # 5. For Lakshmi (clean slate with no older entries): save -> cancel -> double cancel says already cancelled
            _send_and_collect(ws, "5 litre oil on credit for Lakshmi")
            _send_and_collect(ws, "yes")
            evs_lak_cancel = _send_and_collect(ws, "Lakshmi ki entry cancel karo")
            assert any(e.get("type") == "reversed" for e in evs_lak_cancel)
            evs_dup_cancel = _send_and_collect(ws, "Lakshmi ki entry cancel karo")
            outs = " ".join(
                e["text"] for e in evs_dup_cancel if e.get("type") == "output_transcript"
            ).lower()
            assert "already cancelled" in outs


def test_staff_expired_undo_window_blocks_postsave_amend_and_payment_correction_works() -> None:
    with _app(undo_window_seconds=0) as client:
        # 1. Payment correction before save works in offline mode
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            _drain_until_idle(ws, 2)
            evs1 = _send_and_collect(ws, "Ramesh Naidu paid 1000")
            prop1 = next(e["proposal"] for e in evs1 if e.get("type") == "proposal")
            assert prop1["total_paise"] == 100_000

            evs2 = _send_and_collect(ws, "no, make it 1500")
            prop2 = next(e["proposal"] for e in evs2 if e.get("type") == "proposal")
            assert prop2["total_paise"] == 150_000
            assert prop2["txn_type"] == "payment_received"

            _send_and_collect(ws, "yes")

            # Now Staff undo window is 0s -> trying to update saved entry tells staff to ask Owner
            evs3 = _send_and_collect(ws, "make it 2000")
            assert not any(e.get("type") == "proposal" for e in evs3)
            msg = " ".join(e["text"] for e in evs3 if e.get("type") == "output_transcript").lower()
            assert "owner" in msg


@pytest.mark.parametrize(
    ("lang", "create_utterance", "presave_fix", "yes_word", "postsave_cancel"),
    [
        (
            "hi",
            "लक्ष्मी को ५ लीटर तेल उधार लिख दो",
            "नहीं 10 लीटर तेल बदलो",
            "हाँ",
            "लक्ष्मी वापस लो",
        ),
        (
            "ta",
            "லக்ஷ்மி ௫ லிட்டர் எண்ணெய் கடன் எழுது",
            "இல்லை 10 லிட்டர் எண்ணெய் மாத்து",
            "சரி",
            "லக்ஷ்மி ரத்து",
        ),
        (
            "te",
            "లక్ష్మి ౫ లీటర్ నూనె అప్పు రాయి",
            "కాదు 10 లీటర్ నూనె మార్చు",
            "అవును",
            "లక్ష్మి రద్దు",
        ),
        (
            "kn",
            "ಲಕ್ಷ್ಮಿ ೫ ಲೀಟರ್ ಎಣ್ಣೆ ಉದ್ರಿ ಬರೆ",
            "ಅಲ್ಲ 10 ಲೀಟರ್ ಎಣ್ಣೆ ಬದಲಿಸು",
            "ಹೌದು",
            "ಲಕ್ಷ್ಮಿ ರದ್ದು",
        ),
        (
            "mr",
            "लक्ष्मी साठी ५ लिटर तेल उधार लिहा",
            "नाही 10 लिटर तेल बदला",
            "होय",
            "लक्ष्मी रद्द",
        ),
        (
            "bn",
            "লক্ষ্মী ৫ লিটার তেল বাকি লিখে দাও",
            "না 10 লিটার তেল বদলাও",
            "হ্যাঁ",
            "লক্ষ্মী বাতিল",
        ),
    ],
)
def test_all_seven_languages_native_digits_correction_yes_and_cancel(
    lang: str,
    create_utterance: str,
    presave_fix: str,
    yes_word: str,
    postsave_cancel: str,
) -> None:
    with _app() as client:
        with client.websocket_connect(f"/ws/voice?token=mock:user_staff_raju&language={lang}") as ws:
            _drain_until_idle(ws, 2)

            # 1. Create 5L Oil credit entry in native script & digits
            evs1 = _send_and_collect(ws, create_utterance)
            prop1 = next(e["proposal"] for e in evs1 if e.get("type") == "proposal")
            assert prop1["party_name"] == "Lakshmi"
            assert prop1["total_paise"] == 90_000  # 5 * ₹180

            # 2. Pre-save correction to 10L in native language
            evs2 = _send_and_collect(ws, presave_fix)
            prop2 = next(e["proposal"] for e in evs2 if e.get("type") == "proposal")
            assert prop2["total_paise"] == 180_000  # 10 * ₹180

            # 3. Confirm in native language
            evs3 = _send_and_collect(ws, yes_word)
            comm = next(e["data"] for e in evs3 if e.get("type") == "committed")
            assert comm["total_paise"] == 180_000

            # 4. Cancel saved entry in native language
            evs4 = _send_and_collect(ws, postsave_cancel)
            assert any(e.get("type") == "reversed" for e in evs4)


def test_new_customer_without_phone_change_2kg_to_1kg_and_delete() -> None:
    with _app() as client:
        staff_hdr = {"Authorization": "Bearer mock:user_staff_raju"}
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            _drain_until_idle(ws, 2)

            # 1. Speak a new customer with NO phone number -> auto-creates customer and proposes 2 kg sugar
            evs1 = _send_and_collect(ws, "add 2 kg sugar for Deepak Stores")
            prop1 = next(e["proposal"] for e in evs1 if e.get("type") == "proposal")
            assert prop1["party_name"] == "Deepak Stores"
            assert prop1["total_paise"] == 9_240  # 2 * ₹44 + 5% GST

            # 2. Save entry
            evs2 = _send_and_collect(ws, "yes")
            comm1 = next(e["data"] for e in evs2 if e.get("type") == "committed")
            assert comm1["balance_after_paise"] == 9_240

            # 3. Change saved "2 kg to 1 kg" by voice -> replacement proposal + confirm
            evs3 = _send_and_collect(ws, "change the 2 kg to 1 kg")
            prop2 = next(e["proposal"] for e in evs3 if e.get("type") == "proposal")
            assert prop2["replaces_entry_id"] == comm1["entry_id"]
            assert prop2["total_paise"] == 4_620  # 1 * ₹44 + 5% GST
            assert prop2["projected_outstanding_paise"] == 4_620

            evs4 = _send_and_collect(ws, "yes")
            comm2 = next(e["data"] for e in evs4 if e.get("type") == "committed")
            assert comm2["balance_after_paise"] == 4_620

            # 4. Delete saved entry by voice -> reversed & balance back to 0
            evs5 = _send_and_collect(ws, "delete entry")
            rev = next(e["data"] for e in evs5 if e.get("type") == "reversed")
            assert rev["balance_after_paise"] == 0

            parties = client.get("/api/parties", headers=staff_hdr).json()["parties"]
            deepak = next(p for p in parties if p["name"] == "Deepak Stores")
            assert deepak["phone"] == ""
            assert deepak["outstanding_paise"] == 0


def test_manual_entry_api_optional_whatsapp_and_owner_approval() -> None:
    with _app() as client:
        staff_hdr = {"Authorization": "Bearer mock:user_staff_raju"}

        # 1. Manual entry creating a new customer with NO phone/WhatsApp -> commits cleanly
        res1 = client.post(
            "/api/ledger/manual",
            headers=staff_hdr,
            json={
                "new_party_name": "Meena Stores",
                "whatsapp_phone": "",
                "txn_type": "credit_sale",
                "lines": [{"sku": "SUGAR_M30", "qty": 2}],
                "send_whatsapp": False,
            },
        )
        assert res1.status_code == 201, res1.text
        d1 = res1.json()
        assert d1["status"] == "committed"
        assert d1["entry"]["balance_after_paise"] == 9_240
        meena_id = d1["party_id"]

        # 2. Second manual entry adding an optional WhatsApp number updates phone & sends WhatsApp invoice
        res2 = client.post(
            "/api/ledger/manual",
            headers=staff_hdr,
            json={
                "party_id": meena_id,
                "whatsapp_phone": "+919988776655",
                "txn_type": "cash_sale",
                "lines": [{"sku": "SUGAR_M30", "qty": 1}],
                "send_whatsapp": True,
            },
        )
        assert res2.status_code == 201, res2.text
        d2 = res2.json()
        assert d2["status"] == "committed"
        assert d2["entry"]["whatsapp_status"] == "delivered"

        # 3. Credit limit breach on manual entry still enforces G4 owner approval
        res3 = client.post(
            "/api/ledger/manual",
            headers=staff_hdr,
            json={
                "party_id": meena_id,
                "txn_type": "credit_sale",
                "lines": [{"sku": "RICE_SONA_1KG", "qty": 90}],
                "send_whatsapp": False,
            },
        )
        assert res3.status_code == 201, res3.text
        d3 = res3.json()
        assert d3["status"] == "needs_owner_approval"
        assert d3["proposal"]["party_id"] == meena_id

        # 4. Staff CANNOT edit shop profile (owner-only guard)
        r_shop = client.patch(
            "/api/shop",
            headers=staff_hdr,
            json={"name": "Hacked Shop", "address": "", "gstin": "", "default_language": "en"},
        )
        assert r_shop.status_code == 403

        # 5. Direct GST invoice WhatsApp send endpoint works end-to-end
        inv_send = client.post(
            f"/api/invoices/{d2['entry']['entry_id']}/send",
            headers=staff_hdr,
            json={"force_resend": True},
        )
        assert inv_send.status_code == 200
        assert inv_send.json()["result"]["whatsapp_status"] == "delivered"


def test_strict_credit_breach_live_race_and_ui_confirm_guard() -> None:
    import asyncio
    from decimal import Decimal

    from ledgerai.domain.models import ProposalLineInput, TransactionType
    from ledgerai.guardrails.tokens import issue_confirm_token

    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="race-test-confirm",
        approval_signing_secret="race-test-approval",
        repo_backend="memory",
        messaging_provider="mock",
        auth_mode="mock",
    )
    app = create_app(settings=settings, repo=repo, messaging=messaging, seed_on_startup=True)

    with TestClient(app) as client:
        rt = app.state.container.runtime

        async def _check_race() -> None:
            # Murugan has ₹2,500 outstanding, ₹10,000 limit. Propose ₹4,640 (ALLOWED) and ₹6,272 (ALLOWED).
            p1 = await rt.propose_transaction(
                party_id="party_murugan",
                lines=[ProposalLineInput(sku="RICE_SONA_MASOORI", qty=Decimal("80"))],
                txn_type=TransactionType.CREDIT_SALE,
                shop_id="shop_sri_lakshmi",
                actor_user_id="user_staff_raju",
                session_id="race_1",
                allow_duplicate_override=True,
            )
            p2 = await rt.propose_transaction(
                party_id="party_murugan",
                lines=[ProposalLineInput(sku="GHEE_COW", qty=Decimal("10"))],
                txn_type=TransactionType.CREDIT_SALE,
                shop_id="shop_sri_lakshmi",
                actor_user_id="user_staff_raju",
                session_id="race_2",
                allow_duplicate_override=True,
            )
            assert p1.can_commit_with_user_yes is True
            assert p2.can_commit_with_user_yes is True

            t2, _ = issue_confirm_token(
                secret=settings.confirm_token_secret,
                shop_id="shop_sri_lakshmi",
                proposal_id=p2.proposal_id,
                payload_hash=p2.payload_hash,
                session_id="race_2",
            )
            await rt.commit_transaction(
                proposal_id=p2.proposal_id,
                confirm_token=t2,
                shop_id="shop_sri_lakshmi",
                actor_user_id="user_staff_raju",
                session_id="race_2",
            )

            # Now committing p1 would push Murugan to ₹13,412 > ₹10,000 limit -> MUST fail!
            t1, _ = issue_confirm_token(
                secret=settings.confirm_token_secret,
                shop_id="shop_sri_lakshmi",
                proposal_id=p1.proposal_id,
                payload_hash=p1.payload_hash,
                session_id="race_1",
            )
            with pytest.raises(PermissionError, match="Owner approval"):
                await rt.commit_transaction(
                    proposal_id=p1.proposal_id,
                    confirm_token=t1,
                    shop_id="shop_sri_lakshmi",
                    actor_user_id="user_staff_raju",
                    session_id="race_1",
                )

        asyncio.run(_check_race())

        # Staff tapping ui_confirm on an over-limit proposal via WebSocket routes to waiting_approval, NOT commit!
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            _drain_until_idle(ws, 2)
            evs = _send_and_collect(ws, "10 kg rice and 3 litre oil on credit for Ramesh Naidu")
            prop = next(e["proposal"] for e in evs if e.get("type") == "proposal")
            assert prop["requires_owner_approval"] is True
            ws.send_json({"type": "ui_confirm", "proposal_id": prop["proposal_id"]})
            res_ev = ws.receive_json()
            assert res_ev["type"] == "waiting_approval"


def test_noisy_mandi_audio_vad_and_short_indic_items() -> None:
    from ledgerai.gateway.audio import (
        estimate_snr_db,
        generate_tone_pcm,
        is_speech_above_noise_floor,
    )

    speech_pcm = generate_tone_pcm(freq_hz=220.0, duration_ms=200, sample_rate=16000, amplitude=7500)
    assert is_speech_above_noise_floor(speech_pcm, noise_floor_rms=800.0) is True
    assert estimate_snr_db(speech_pcm, noise_floor_rms=800.0) > 10.0

    # Bengali 2-char item ("ঘি") + "রমেশ নাইডু" + Tanglish ("arisi")
    with _app() as client:
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=bn") as ws:
            _drain_until_idle(ws, 2)
            evs_bn = _send_and_collect(ws, "রমেশ নাইডু 2 লিটার ঘি বাকি লেখো।")
            prop_bn = next(e["proposal"] for e in evs_bn if e.get("type") == "proposal")
            assert prop_bn["party_name"] == "Ramesh Naidu"
            assert prop_bn["requires_owner_approval"] is True
        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=ta") as ws:
            _drain_until_idle(ws, 2)
            evs_ta = _send_and_collect(ws, "Murugan ku 10 kilo arisi kadan ezhudhu.")
            prop_ta = next(e["proposal"] for e in evs_ta if e.get("type") == "proposal")
            assert prop_ta["party_name"] == "Murugan"
            assert prop_ta["total_paise"] == 58_000



