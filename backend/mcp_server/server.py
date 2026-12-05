"""LedgerAI MCP Server entrypoint (supports in-process, stdio, and streamable-http)."""
import asyncio

from mcp.server.mcpserver import MCPServer

from ledgerai.config import APP_NAME, get_settings
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.integrations.whatsapp import MessagingProvider, WhatsAppCloudProvider
from ledgerai.repositories.base import LedgerRepository
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.repositories.sqlite import SqliteLedgerRepository
from ledgerai.services.tool_runtime import LedgerToolRuntime
from mcp_server.tools.ledger_tools import register_ledger_tools


def create_mcp_server(runtime: LedgerToolRuntime) -> MCPServer:
    """Instantiate and configure the LedgerAI MCPServer with all tools, resources, and prompts."""
    server = MCPServer(
        name=APP_NAME,
        instructions="LedgerAI tools for shop ledger, inventory, owner approvals, and GST invoicing.",
    )
    register_ledger_tools(server, runtime)
    return server


def build_default_runtime() -> LedgerToolRuntime:
    """Build a default LedgerToolRuntime from environment settings."""
    settings = get_settings()
    repo: LedgerRepository
    if settings.repo_backend == "sqlite":
        repo = SqliteLedgerRepository(settings.sqlite_db_path)
    else:
        repo = InMemoryLedgerRepository()

    messaging: MessagingProvider
    if settings.messaging_provider == "whatsapp_cloud":
        messaging = WhatsAppCloudProvider(settings)
    else:
        messaging = MockMessagingProvider()

    return LedgerToolRuntime(repo=repo, messaging=messaging, settings=settings)


def main() -> None:
    from scripts.seed_demo import seed_demo_data

    runtime = build_default_runtime()
    if isinstance(runtime.repo, InMemoryLedgerRepository):
        asyncio.run(seed_demo_data(runtime.repo))
    server = create_mcp_server(runtime)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
