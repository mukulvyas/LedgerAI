"""MCP tool registrations for LedgerAI's core ledger, customer, inventory, approval, and invoice tools."""
import json
from collections.abc import Awaitable
from decimal import Decimal
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from ledgerai.config import APP_NAME, TAGLINE
from ledgerai.domain.models import ProposalLineInput, TransactionType
from ledgerai.services.tool_runtime import (
    ApprovalRequestResult,
    CommitTransactionResult,
    CreatePartyResult,
    CreditStatusResult,
    DraftPurchaseOrderResult,
    LedgerToolRuntime,
    ProposeTransactionResult,
    ResolveItemsQuery,
    ReverseTransactionResult,
    SendInvoiceResult,
)


async def _run_domain[T](coro: Awaitable[T]) -> T:
    """Convert domain exceptions into descriptive MCP ToolError messages."""
    try:
        return await coro
    except (PermissionError, KeyError, ValueError) as exc:
        raise ToolError(str(exc)) from exc


class QueryItemInput(BaseModel):
    query: str = Field(description="Spoken item name or alias (e.g. 'sona masoori rice', 'tel').")
    qty: float = Field(default=1.0, gt=0, description="Numeric quantity requested.")
    unit: str | None = Field(default=None, description="Optional spoken unit (kg, litre, bag).")


class ProposeLineArg(BaseModel):
    sku: str = Field(description="Canonical SKU returned by resolve_items.")
    qty: float = Field(gt=0, description="Quantity in item's unit.")
    unit: str | None = Field(default=None, description="Optional unit override.")
    override_price_paise: int | None = Field(
        default=None,
        gt=0,
        description="Optional custom unit price in paise when overriding catalog rate.",
    )


def register_ledger_tools(server: MCPServer, runtime: LedgerToolRuntime) -> None:
    """Register all LedgerAI tools, resources, and prompts on `server`."""

    @server.tool(
        name="resolve_party",
        description=(
            "Fuzzy and phonetic match on customer names across scripts and spellings. "
            "Returns ranked candidates with scores; if ambiguous is true, ask the user which customer."
        ),
    )
    async def resolve_party(
        query: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> dict[str, Any]:
        res = await _run_domain(
            runtime.resolve_party(
                query=query, shop_id=shop_id, actor_user_id=actor_user_id, session_id=session_id
            )
        )
        return res.model_dump(mode="json")

    @server.tool(
        name="create_party",
        description=(
            "Create a new customer when resolve_party finds no match. "
            "Phone/WhatsApp number is OPTIONAL (pass phone='' if unknown — NEVER block or require a phone number)."
        ),
    )
    async def create_party(
        name: str,
        shop_id: str,
        actor_user_id: str,
        phone: str = "",
        address: str = "",
        credit_limit_paise: int = 500_000,
        language: str = "en",
        session_id: str = "default",
    ) -> CreatePartyResult:
        return await _run_domain(
            runtime.create_party(
                name=name,
                phone=phone,
                address=address,
                credit_limit_paise=credit_limit_paise,
                language=language,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="resolve_items",
        description=(
            "Map spoken item names/aliases across languages to shop SKUs with normalized units."
        ),
    )
    async def resolve_items(
        query_items: list[QueryItemInput],
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> dict[str, Any]:
        queries = [
            ResolveItemsQuery(query=qi.query, qty=Decimal(str(qi.qty)), unit=qi.unit)
            for qi in query_items
        ]
        res = await runtime.resolve_items(
            query_items=queries,
            shop_id=shop_id,
            actor_user_id=actor_user_id,
            session_id=session_id,
        )
        return {"items": [r.model_dump(mode="json") for r in res]}

    @server.tool(
        name="check_stock",
        description="Check current stock availability for a SKU and return shortfall and reorder flag.",
    )
    async def check_stock(
        sku: str,
        qty: float,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> dict[str, Any]:
        res = await _run_domain(
            runtime.check_stock(
                sku=sku,
                qty=Decimal(str(qty)),
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )
        return res.model_dump(mode="json")

    @server.tool(
        name="get_credit_status",
        description="Get customer's current outstanding balance, credit limit, and last payment date.",
    )
    async def get_credit_status(
        party_id: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> CreditStatusResult:
        return await _run_domain(
            runtime.get_credit_status(
                party_id=party_id,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="list_recent_entries",
        description=(
            "List recent active (non-cancelled) ledger entries for the shop or a specific customer. "
            "Use this to find an entry_id when the shopkeeper asks to update or cancel a saved entry."
        ),
    )
    async def list_recent_entries(
        shop_id: str,
        actor_user_id: str,
        party_id: str | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        entries = await runtime.list_recent_entries(
            shop_id=shop_id,
            actor_user_id=actor_user_id,
            party_id=party_id,
            limit=limit,
        )
        return {"entries": entries}

    @server.tool(
        name="propose_transaction",
        description=(
            "Dry-run validation: computes price, GST, stock, duplicates, and credit policy. "
            "`type` MUST be one of 'credit_sale', 'cash_sale', or 'payment_received'. "
            "Supports overriding unit price and optionally replacing a saved entry via replaces_entry_id. "
            "Returns a server-generated readback_text and proposal_id. Never writes to ledger."
        ),
    )
    async def propose_transaction(
        party_id: str,
        lines: list[ProposeLineArg],
        type: Annotated[
            str,
            Field(description="Transaction type: 'credit_sale' (for udhaar/credit), 'cash_sale', or 'payment_received'."),
        ],
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
        language: str = "en",
        payment_amount_paise: int | None = None,
        allow_duplicate_override: bool = False,
        replaces_entry_id: str | None = None,
    ) -> ProposeTransactionResult:
        raw_t = type.strip().lower()
        txn_alias_map = {
            "credit": "credit_sale",
            "credit_sale": "credit_sale",
            "udhaar": "credit_sale",
            "udhar": "credit_sale",
            "cash": "cash_sale",
            "cash_sale": "cash_sale",
            "nakad": "cash_sale",
            "payment": "payment_received",
            "payment_received": "payment_received",
            "paid": "payment_received",
            "jama": "payment_received",
        }
        try:
            txn_type = TransactionType(txn_alias_map.get(raw_t, raw_t))
        except ValueError as exc:
            raise ToolError(
                f"Invalid transaction type '{type}'. Use 'credit_sale', 'cash_sale', or 'payment_received'."
            ) from exc
        line_inputs = [
            ProposalLineInput(
                sku=line.sku,
                qty=Decimal(str(line.qty)),
                unit=line.unit,
                override_price_paise=line.override_price_paise,
            )
            for line in lines
        ]
        return await _run_domain(
            runtime.propose_transaction(
                party_id=party_id,
                lines=line_inputs,
                txn_type=txn_type,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
                language=language,
                payment_amount_paise=payment_amount_paise,
                allow_duplicate_override=allow_duplicate_override,
                replaces_entry_id=replaces_entry_id,
            )
        )

    @server.tool(
        name="commit_transaction",
        description=(
            "Commit a validated proposal to ledger and stock and send GST invoice. "
            "Requires a valid confirm_token and, for credit breaches, an owner ApprovalRecord."
        ),
    )
    async def commit_transaction(
        proposal_id: str,
        confirm_token: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
        auto_send_invoice: bool = True,
    ) -> CommitTransactionResult:
        return await _run_domain(
            runtime.commit_transaction(
                proposal_id=proposal_id,
                confirm_token=confirm_token,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
                auto_send_invoice=auto_send_invoice,
            )
        )

    @server.tool(
        name="request_owner_approval",
        description=(
            "Create an owner approval request tied to a proposal's payload_hash and send "
            "an interactive Approve/Reject WhatsApp message to the shop owner."
        ),
    )
    async def request_owner_approval(
        proposal_id: str,
        reason: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> ApprovalRequestResult:
        return await _run_domain(
            runtime.request_owner_approval(
                proposal_id=proposal_id,
                reason=reason,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="reverse_transaction",
        description=(
            "Append a reversal entry (undo/delete) for a committed transaction. "
            "Staff may undo within the undo window; owners anytime."
        ),
    )
    async def reverse_transaction(
        txn_id: str,
        reason: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> ReverseTransactionResult:
        return await _run_domain(
            runtime.reverse_transaction(
                txn_id=txn_id,
                reason=reason,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="draft_purchase_order",
        description="Draft a supplier purchase order when stock is low. Requires owner approval before sending.",
    )
    async def draft_purchase_order(
        sku: str,
        qty: float,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> DraftPurchaseOrderResult:
        return await _run_domain(
            runtime.draft_purchase_order(
                sku=sku,
                qty=Decimal(str(qty)),
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="send_invoice",
        description="Generate a GST invoice PDF and send it to the customer on WhatsApp.",
    )
    async def send_invoice(
        txn_id: str,
        channel: str,
        shop_id: str,
        actor_user_id: str,
        session_id: str = "default",
    ) -> SendInvoiceResult:
        return await _run_domain(
            runtime.send_invoice(
                txn_id=txn_id,
                channel=channel,
                shop_id=shop_id,
                actor_user_id=actor_user_id,
                session_id=session_id,
            )
        )

    @server.tool(
        name="get_workflow_timeline",
        description="Return the ordered workflow action timeline for a voice session.",
    )
    async def get_workflow_timeline(
        session_id: str,
        shop_id: str,
        actor_user_id: str,
    ) -> dict[str, Any]:
        events = await runtime.get_workflow_timeline(
            session_id=session_id, shop_id=shop_id, actor_user_id=actor_user_id
        )
        return {"events": [e.model_dump(mode="json") for e in events]}

    @server.resource(
        "ledgerai://shop/{shop_id}/catalog",
        name="shop_catalog",
        description="Read-only SKU catalog for a shop.",
        mime_type="application/json",
    )
    async def shop_catalog_resource(shop_id: str) -> str:
        items = await runtime.repo.list_items(shop_id)
        return json.dumps([i.model_dump(mode="json") for i in items], indent=2)

    @server.resource(
        "ledgerai://shop/{shop_id}/policies",
        name="shop_policies",
        description="Read-only policy thresholds and shop configuration.",
        mime_type="application/json",
    )
    async def shop_policies_resource(shop_id: str) -> str:
        shop = await runtime.repo.get_shop(shop_id)
        if shop is None:
            return json.dumps({"error": f"Unknown shop {shop_id}"})
        return json.dumps(
            {
                "app_name": APP_NAME,
                "tagline": TAGLINE,
                "shop_id": shop.shop_id,
                "shop_name": shop.name,
                "default_language": shop.default_language,
                "allow_negative_stock": shop.allow_negative_stock,
                "confirm_token_ttl_seconds": runtime.settings.confirm_token_ttl_seconds,
                "undo_window_seconds": runtime.settings.undo_window_seconds,
                "duplicate_window_seconds": runtime.settings.duplicate_window_seconds,
            },
            indent=2,
        )

    @server.prompt(
        name="voice_entry_workflow",
        description="Standard LedgerAI two-phase commit workflow prompt.",
    )
    async def voice_entry_workflow(language: str = "en") -> str:
        return (
            f"Run {APP_NAME} ({TAGLINE}) voice entry in '{language}': "
            "1) resolve_party, 2) resolve_items, 3) propose_transaction, "
            "4) read back verbatim and await user yes, 5) commit_transaction or request_owner_approval."
        )
