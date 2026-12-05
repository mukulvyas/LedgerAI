"""Headless Voice Gateway verification script completing the Section 1 example flow."""
import asyncio
from pathlib import Path
from typing import Any

from ledgerai.config import Settings, get_settings
from ledgerai.gateway.audio import generate_tone_pcm
from ledgerai.gateway.live_session import (
    FakeLiveTransport,
    LiveServerEvent,
    LiveToolCall,
    VoiceSessionCoordinator,
)
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.services.tool_runtime import LedgerToolRuntime
from mcp_server.server import create_mcp_server
from scripts.seed_demo import DEMO_OWNER_ID, DEMO_SHOP_ID, DEMO_STAFF_ID, seed_demo_data


async def run_headless_demo() -> dict[str, Any]:
    """Run the primary English example flow (with barge-in correction + owner approval) headlessly."""
    settings = get_settings() if Path(".env").exists() else Settings(repo_backend="memory")
    repo = InMemoryLedgerRepository()
    await seed_demo_data(repo)
    messaging = MockMessagingProvider()
    runtime = LedgerToolRuntime(repo=repo, messaging=messaging, settings=settings)
    mcp_server = create_mcp_server(runtime)

    transport = FakeLiveTransport()
    captured_events: list[dict[str, Any]] = []

    async def capture(ev: dict[str, Any]) -> None:
        captured_events.append(ev)

    coordinator = VoiceSessionCoordinator(
        transport=transport,
        mcp_server=mcp_server,
        runtime=runtime,
        shop_id=DEMO_SHOP_ID,
        actor_user_id=DEMO_STAFF_ID,
        session_id="headless_demo_1",
        language="en",
        settings=settings,
        on_client_event=capture,
    )
    await coordinator.start()

    # 1. Shopkeeper streams audio: "Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh."
    await coordinator.handle_client_audio(generate_tone_pcm(duration_ms=120))
    await transport.emit(
        LiveServerEvent(
            kind="input_transcript",
            text="Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh.",
        )
    )
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[LiveToolCall(call_id="c1", name="resolve_party", args={"query": "Ramesh"})],
        )
    )
    await asyncio.sleep(0.05)
    await transport.emit(
        LiveServerEvent(
            kind="output_transcript",
            text="I found two Rameshes: Ramesh Naidu and Ramesh Traders. Which one?",
        )
    )
    await transport.emit(LiveServerEvent(kind="audio", audio_pcm=generate_tone_pcm(duration_ms=80)))

    # 2. User clarifies "Naidu"
    await coordinator.handle_client_audio(generate_tone_pcm(duration_ms=80))
    await transport.emit(LiveServerEvent(kind="input_transcript", text="Naidu."))
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[
                LiveToolCall(call_id="c2", name="resolve_party", args={"query": "Naidu"}),
                LiveToolCall(
                    call_id="c3",
                    name="resolve_items",
                    args={
                        "query_items": [
                            {"query": "sona masoori rice", "qty": 10, "unit": "kilos"},
                            {"query": "oil", "qty": 2, "unit": "litres"},
                        ]
                    },
                ),
            ],
        )
    )
    await asyncio.sleep(0.05)
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[
                LiveToolCall(
                    call_id="c4",
                    name="propose_transaction",
                    args={
                        "party_id": "party_ramesh_naidu",
                        "lines": [
                            {"sku": "RICE_SONA_MASOORI", "qty": 10},
                            {"sku": "OIL_SUNFLOWER", "qty": 2},
                        ],
                        "type": "credit_sale",
                    },
                )
            ],
        )
    )
    await asyncio.sleep(0.05)
    await transport.emit(
        LiveServerEvent(
            kind="output_transcript",
            text="Ramesh Naidu, 10 kg Sona Masoori Rice, 2 litre Sunflower Oil, 940 rupees on credit. Shall I save it?",
        )
    )
    await transport.emit(LiveServerEvent(kind="audio", audio_pcm=generate_tone_pcm(duration_ms=80)))

    # 3. User interrupts mid-speech: "No, make it 3 litres of oil."
    await transport.emit(LiveServerEvent(kind="interrupted"))
    await coordinator.handle_client_audio(generate_tone_pcm(duration_ms=100))
    await transport.emit(
        LiveServerEvent(kind="input_transcript", text="No, make it 3 litres of oil.")
    )
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[
                LiveToolCall(
                    call_id="c5",
                    name="propose_transaction",
                    args={
                        "party_id": "party_ramesh_naidu",
                        "lines": [
                            {"sku": "RICE_SONA_MASOORI", "qty": 10},
                            {"sku": "OIL_SUNFLOWER", "qty": 3},
                        ],
                        "type": "credit_sale",
                    },
                )
            ],
        )
    )
    await asyncio.sleep(0.05)
    prop_id = coordinator.active_proposal["proposal_id"]  # type: ignore[index]

    # Over-limit -> request owner approval
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[
                LiveToolCall(
                    call_id="c6",
                    name="request_owner_approval",
                    args={
                        "proposal_id": prop_id,
                        "reason": "Credit limit exceeded by ₹420",
                    },
                )
            ],
        )
    )
    await asyncio.sleep(0.05)
    approval_ev = [e for e in captured_events if e["type"] == "waiting_approval"][-1]
    approval_id = approval_ev["approval"]["approval_id"]

    # 4. Owner approves on WhatsApp -> confirmation + commit
    await runtime.process_owner_approval_decision(
        shop_id=DEMO_SHOP_ID,
        approval_id=approval_id,
        actor_user_id=DEMO_OWNER_ID,
        approve=True,
        via="whatsapp_webhook",
        session_id="headless_demo_1",
    )
    await transport.emit(LiveServerEvent(kind="input_transcript", text="Yes, save it."))
    await transport.emit(
        LiveServerEvent(
            kind="tool_call",
            tool_calls=[
                LiveToolCall(
                    call_id="c7",
                    name="commit_transaction",
                    args={"proposal_id": prop_id},
                )
            ],
        )
    )
    await asyncio.sleep(0.05)
    await transport.emit(LiveServerEvent(kind="turn_complete"))
    await asyncio.sleep(0.05)
    await coordinator.stop()

    committed = [e for e in captured_events if e["type"] == "committed"]
    interrupted = [e for e in captured_events if e["type"] == "interrupted"]
    assert len(interrupted) >= 1, "Expected barge-in interrupted event"
    assert len(committed) == 1, "Expected committed entry"
    return {
        "committed": committed[0]["data"],
        "events_count": len(captured_events),
        "interrupted": True,
    }


if __name__ == "__main__":
    result = asyncio.run(run_headless_demo())
    print("Headless Voice Session OK:", result)
