"""WebSocket + REST integration tests for the Voice Gateway and Guardrails."""
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from ledgerai.config import Settings
from ledgerai.gateway.audio import generate_tone_pcm
from ledgerai.gateway.live_session import FakeLiveTransport, LiveServerEvent, LiveToolCall
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.main import create_app
from ledgerai.repositories.memory import InMemoryLedgerRepository


def _make_test_app(tmp_path: Path) -> tuple[Any, FakeLiveTransport, InMemoryLedgerRepository]:
    repo = InMemoryLedgerRepository()
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="ws-test-confirm-secret",
        approval_signing_secret="ws-test-approval-secret",
        whatsapp_verify_token="test-verify-tok",
        whatsapp_app_secret="",
        repo_backend="memory",
        messaging_provider="mock",
        auth_mode="mock",
    )
    transport = FakeLiveTransport()
    app = create_app(
        settings=settings,
        repo=repo,
        messaging=messaging,
        transport_factory=lambda: transport,
        seed_on_startup=True,
    )
    return app, transport, repo


def test_websocket_barge_in_confirmation_gate_and_commit(tmp_path: Path) -> None:
    app, transport, _repo = _make_test_app(tmp_path)

    with TestClient(app) as client:
        # Health & REST endpoints + SPA fallback
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/does-not-exist").status_code == 404
        spa_root = client.get("/")
        assert spa_root.status_code in {200, 404}  # 200 when frontend/dist is built
        me = client.get("/api/me", headers={"Authorization": "Bearer mock:user_staff_raju"}).json()
        assert me["brand"]["app_name"] == "LedgerAI"
        assert me["brand"]["tagline"] == "Speak. It's recorded."

        with client.websocket_connect("/ws/voice?token=mock:user_staff_raju&language=en") as ws:
            ready = ws.receive_json()
            assert ready["type"] == "session_ready"

            # Send binary PCM16 audio chunk
            ws.send_bytes(generate_tone_pcm(duration_ms=100))

            # Model calls propose_transaction for Lakshmi (0 outstanding, ₹12,000 limit) -> ALLOWED
            transport.queue.put_nowait(
                LiveServerEvent(
                    kind="tool_call",
                    tool_calls=[
                        LiveToolCall(
                            call_id="t1",
                            name="propose_transaction",
                            args={
                                "party_id": "party_lakshmi",
                                "lines": [{"sku": "RICE_SONA_MASOORI", "qty": 10}],
                                "type": "credit_sale",
                            },
                        )
                    ],
                )
            )
            # Receive proposal + timeline
            prop_ev = ws.receive_json()
            assert prop_ev["type"] == "proposal"
            proposal_id = prop_ev["proposal"]["proposal_id"]
            tl_ev = ws.receive_json()
            assert tl_ev["type"] == "timeline"

            # Model tries to commit WITHOUT user confirmation -> ConfirmationGate MUST block it!
            transport.queue.put_nowait(
                LiveServerEvent(
                    kind="tool_call",
                    tool_calls=[
                        LiveToolCall(
                            call_id="t_illegal",
                            name="commit_transaction",
                            args={"proposal_id": proposal_id},
                        )
                    ],
                )
            )
            # Server sends audio + interrupted flush
            transport.queue.put_nowait(LiveServerEvent(kind="audio", audio_pcm=b"\x01\x02" * 40))
            transport.queue.put_nowait(LiveServerEvent(kind="interrupted"))

            lat_ev = ws.receive_json()
            assert lat_ev["type"] == "latency"
            audio_bytes = ws.receive_bytes()
            assert audio_bytes == b"\x01\x02" * 40
            intr_ev = ws.receive_json()
            assert intr_ev["type"] == "interrupted"

            # Confirm that tool_response for t_illegal was blocked by confirmation_gate
            blocked = [r for r in transport.tool_responses if r["id"] == "t_illegal"]
            assert blocked and blocked[0]["response"]["blocked_by"] == "confirmation_gate"

            # Now user taps "Yes, save it" via UI confirm button
            ws.send_json({"type": "ui_confirm", "proposal_id": proposal_id})
            committed_ev = ws.receive_json()
            assert committed_ev["type"] == "committed"
            assert committed_ev["data"]["party_id"] == "party_lakshmi"
            assert committed_ev["data"]["total_paise"] == 58_000


def test_owner_approval_api_enforces_owner_role(tmp_path: Path) -> None:
    app, _transport, _repo = _make_test_app(tmp_path)

    with TestClient(app) as client:
        # Staff CANNOT call owner approval decision endpoint
        resp = client.post(
            "/api/approvals/apr_fake/decide",
            headers={"Authorization": "Bearer mock:user_staff_raju"},
            json={"approve": True},
        )
        assert resp.status_code == 403

        # WhatsApp webhook GET challenge verification
        ok_chal = client.get(
            "/api/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=test-verify-tok&hub.challenge=12345"
        )
        assert ok_chal.status_code == 200
        assert ok_chal.text == "12345"
