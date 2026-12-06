"""FastAPI Voice Gateway + REST API application entrypoint."""
import asyncio
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ledgerai.api.deps import AppContainer
from ledgerai.api.routes import router as api_router
from ledgerai.api.webhooks import webhook_router
from ledgerai.auth.firebase import verify_bearer_token
from ledgerai.config import APP_NAME, REPO_ROOT, TAGLINE, Settings, get_settings
from ledgerai.domain.models import new_id
from ledgerai.gateway.live_session import (
    GeminiLiveTransport,
    LiveModelTransport,
    VoiceSessionCoordinator,
)
from ledgerai.gateway.local_voice import LocalVoicePipelineTransport
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.integrations.whatsapp import MessagingProvider, WhatsAppCloudProvider
from ledgerai.observability.logging import configure_observability, get_logger
from ledgerai.repositories.base import LedgerRepository
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.repositories.sqlite import SqliteLedgerRepository
from ledgerai.services.tool_runtime import LedgerToolRuntime
from mcp_server.server import create_mcp_server
from scripts.seed_demo import seed_demo_data

logger = get_logger("ledgerai.main")


def _default_repo(settings: Settings) -> LedgerRepository:
    if settings.repo_backend == "sqlite":
        return SqliteLedgerRepository(settings.sqlite_db_path)
    if settings.repo_backend == "firestore":
        from ledgerai.repositories.firestore import FirestoreLedgerRepository

        return FirestoreLedgerRepository(project_id=settings.google_cloud_project or None)
    return InMemoryLedgerRepository()


def _default_messaging(settings: Settings) -> MessagingProvider:
    if settings.messaging_provider == "whatsapp_cloud":
        return WhatsAppCloudProvider(settings)
    return MockMessagingProvider()


def create_app(
    *,
    settings: Settings | None = None,
    repo: LedgerRepository | None = None,
    messaging: MessagingProvider | None = None,
    transport_factory: Callable[[], LiveModelTransport] | None = None,
    seed_on_startup: bool = True,
) -> FastAPI:
    """Build and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_observability(cfg.app_name)

    chosen_repo = repo or _default_repo(cfg)
    chosen_msg = messaging or _default_messaging(cfg)
    runtime = LedgerToolRuntime(repo=chosen_repo, messaging=chosen_msg, settings=cfg)
    mcp_srv = create_mcp_server(runtime)
    has_live_creds = bool(cfg.gemini_api_key or cfg.google_cloud_project)
    factory = transport_factory or (
        (lambda: GeminiLiveTransport(cfg))
        if has_live_creds
        else (
            lambda: LocalVoicePipelineTransport(
                runtime=runtime, shop_id="shop_sri_lakshmi", actor_user_id="user_staff_raju"
            )
        )
    )

    container = AppContainer(
        settings=cfg,
        repo=chosen_repo,
        messaging=chosen_msg,
        runtime=runtime,
        mcp_server=mcp_srv,
        transport_factory=factory,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> Any:
        if seed_on_startup:
            existing = await chosen_repo.get_shop("shop_sri_lakshmi")
            if existing is None:
                await seed_demo_data(chosen_repo)
                logger.info("seeded_demo_shop", shop_id="shop_sri_lakshmi")
        yield

    app = FastAPI(title=APP_NAME, description=TAGLINE, version="0.1.0", lifespan=lifespan)
    app.state.container = container

    origins = [o.strip() for o in cfg.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    app.include_router(webhook_router)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "app_name": APP_NAME, "tagline": TAGLINE}

    @app.websocket("/ws/voice")
    async def voice_ws(websocket: WebSocket) -> None:
        await websocket.accept()
        qp = websocket.query_params
        token = qp.get("token", "")
        if not token and cfg.auth_mode == "mock":
            token = "mock:user_staff_raju"  # noqa: S105

        try:
            actor = await verify_bearer_token(token=token, repo=chosen_repo, settings=cfg)
        except Exception as exc:
            await websocket.send_json({"type": "error", "message": f"Unauthorized: {exc}"})
            await websocket.close(code=4401)
            return

        session_id = qp.get("session_id") or new_id("sess")
        language = qp.get("language") or actor.language or "en"
        send_lock = asyncio.Lock()

        async def send_to_client(ev: dict[str, Any]) -> None:
            async with send_lock:
                if ev.get("type") == "audio" and isinstance(ev.get("pcm"), (bytes, bytearray)):
                    await websocket.send_bytes(bytes(ev["pcm"]))
                else:
                    await websocket.send_json(ev)

        transport = (
            container.transport_factory()
            if (transport_factory is not None or cfg.gemini_api_key or cfg.google_cloud_project)
            else LocalVoicePipelineTransport(
                runtime=container.runtime,
                shop_id=actor.shop_id,
                actor_user_id=actor.user_id,
                language=language,
            )
        )
        voice_mode = (
            "gemini_live" if isinstance(transport, GeminiLiveTransport) else "local_voice"
        )
        coordinator = VoiceSessionCoordinator(
            transport=transport,
            mcp_server=container.mcp_server,
            runtime=container.runtime,
            shop_id=actor.shop_id,
            actor_user_id=actor.user_id,
            session_id=session_id,
            language=language,
            settings=cfg,
            on_client_event=send_to_client,
        )

        shop_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        container.session_listeners.setdefault(actor.shop_id, []).append(shop_queue)

        async def forward_shop_events() -> None:
            while True:
                ev = await shop_queue.get()
                await send_to_client(ev)
                if ev.get("type") == "owner_decision":
                    status_val = ev.get("approval", {}).get("status", "")
                    if status_val == "approved":
                        await coordinator.transport.send_text(
                            "System notification: The owner approved the credit-limit entry. "
                            "It has been saved and the invoice is sent. Tell the shopkeeper briefly."
                        )
                    elif status_val == "rejected":
                        await coordinator.transport.send_text(
                            "System notification: The owner rejected the credit-limit entry. "
                            "Tell the shopkeeper briefly."
                        )

        shop_task: asyncio.Task[None] | None = None
        try:
            await coordinator.start()
            shop_task = asyncio.create_task(forward_shop_events())
            await send_to_client(
                {
                    "type": "session_ready",
                    "session_id": session_id,
                    "shop_id": actor.shop_id,
                    "language": language,
                    "voice_mode": voice_mode,
                }
            )
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("bytes") is not None:
                    await coordinator.handle_client_audio(message["bytes"])
                elif message.get("text") is not None:
                    data = json.loads(message["text"])
                    msg_type = data.get("type")
                    if msg_type == "ping":
                        await send_to_client({"type": "pong"})
                    elif msg_type == "text":
                        await coordinator.handle_client_text(str(data.get("text", "")))
                    elif msg_type == "ui_confirm":
                        await coordinator.handle_ui_confirm(data.get("proposal_id"))
                    elif msg_type == "ui_cancel":
                        await coordinator.handle_ui_cancel()
                    elif msg_type == "select_party":
                        pname = str(data.get("party_name", data.get("party_id", "")))
                        await coordinator.handle_client_text(f"I mean {pname}")
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.exception("voice_ws_error", error=str(exc))
            try:
                await send_to_client({"type": "error", "message": str(exc)})
            except Exception as send_exc:
                logger.debug("voice_ws_send_error_failed", error=str(send_exc))
        finally:
            if shop_task is not None:
                shop_task.cancel()
            listeners = container.session_listeners.get(actor.shop_id, [])
            if shop_queue in listeners:
                listeners.remove(shop_queue)
            await coordinator.stop()

    dist_dir = (REPO_ROOT / "frontend" / "dist").resolve()
    index_html = dist_dir / "index.html"
    if index_html.is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith(("api/", "ws/")) or full_path in {"api", "ws", "healthz"}:
                raise HTTPException(status_code=404, detail="Not found")
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if candidate.is_file() and candidate.is_relative_to(dist_dir):
                    return FileResponse(candidate)
            return FileResponse(index_html)

    return app


app = create_app()
