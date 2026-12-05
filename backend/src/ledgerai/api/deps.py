"""FastAPI dependency helpers and application state container."""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from fastapi import Depends, Header, HTTPException, Request, WebSocket, status
from mcp.server.mcpserver import MCPServer

from ledgerai.auth.firebase import AuthenticatedActor, verify_bearer_token
from ledgerai.config import Settings
from ledgerai.gateway.live_session import LiveModelTransport
from ledgerai.integrations.whatsapp import MessagingProvider
from ledgerai.repositories.base import LedgerRepository
from ledgerai.services.tool_runtime import LedgerToolRuntime


@dataclass
class AppContainer:
    settings: Settings
    repo: LedgerRepository
    messaging: MessagingProvider
    runtime: LedgerToolRuntime
    mcp_server: MCPServer
    transport_factory: Callable[[], LiveModelTransport]
    session_listeners: dict[str, list[asyncio.Queue[dict[str, Any]]]] = field(
        default_factory=dict
    )

    async def broadcast_shop_event(self, shop_id: str, event: dict[str, Any]) -> None:
        for q in list(self.session_listeners.get(shop_id, [])):
            await q.put(event)


def get_container(request: Request) -> AppContainer:
    return request.app.state.container  # type: ignore[no-any-return]


def get_ws_container(websocket: WebSocket) -> AppContainer:
    return websocket.app.state.container  # type: ignore[no-any-return]


async def get_current_actor(
    authorization: str | None = Header(default=None),
    container: AppContainer = Depends(get_container),
) -> AuthenticatedActor:
    if not authorization:
        if container.settings.auth_mode == "mock":
            # Default mock actor for zero-friction local/demo testing when header omitted
            authorization = "Bearer mock:user_staff_raju"
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization header required",
            )
    return await verify_bearer_token(
        token=authorization,
        repo=container.repo,
        settings=container.settings,
    )
