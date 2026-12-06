"""MCP contract tests and full Section 1 example flow over in-process MCP client."""
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from ledgerai.config import Settings
from ledgerai.guardrails.tokens import issue_confirm_token
from ledgerai.integrations.messaging_mock import MockMessagingProvider
from ledgerai.repositories.memory import InMemoryLedgerRepository
from ledgerai.services.tool_runtime import LedgerToolRuntime
from mcp_server.server import create_mcp_server
from scripts.seed_demo import (
    DEMO_OWNER_ID,
    DEMO_SHOP_ID,
    DEMO_STAFF_ID,
    seed_demo_data,
)


async def _setup_mcp(tmp_path: Path) -> tuple[Any, LedgerToolRuntime]:
    repo = InMemoryLedgerRepository()
    await seed_demo_data(repo)
    messaging = MockMessagingProvider()
    settings = Settings(
        _env_file=None,
        gemini_api_key="",
        google_cloud_project="",
        confirm_token_secret="test-mcp-confirm-secret",
        approval_signing_secret="test-mcp-approval-secret",
        repo_backend="memory",
        messaging_provider="mock",
    )
    runtime = LedgerToolRuntime(
        repo=repo,
        messaging=messaging,
        settings=settings,
        invoice_dir=tmp_path / "invoices",
    )
    server = create_mcp_server(runtime)
    return server, runtime


@pytest.mark.asyncio
async def test_mcp_full_example_flow_and_contracts(tmp_path: Path) -> None:
    server, runtime = await _setup_mcp(tmp_path)
    session_id = "sess_demo_1"

    async with Client(server) as client:
        # 1. Verify all 11 tools + resources + prompts exist
        tools_res = await client.list_tools()
        tool_names = {t.name for t in tools_res.tools}
        expected_tools = {
            "resolve_party",
            "create_party",
            "resolve_items",
            "check_stock",
            "get_credit_status",
            "propose_transaction",
            "commit_transaction",
            "request_owner_approval",
            "reverse_transaction",
            "draft_purchase_order",
            "send_invoice",
            "get_workflow_timeline",
        }
        assert expected_tools.issubset(tool_names)

        rsrc = await client.read_resource(f"ledgerai://shop/{DEMO_SHOP_ID}/catalog")
        assert "Sona Masoori Rice" in rsrc.contents[0].text  # type: ignore[union-attr]

        pol = await client.read_resource(f"ledgerai://shop/{DEMO_SHOP_ID}/policies")
        assert "Sri Lakshmi Traders" in pol.contents[0].text  # type: ignore[union-attr]

        prm = await client.get_prompt("voice_entry_workflow", {"language": "en"})
        assert "LedgerAI" in prm.messages[0].content.text  # type: ignore[union-attr]

        # 2. Disambiguate "Ramesh" -> Ramesh Naidu vs Ramesh Traders
        p_ambig = await client.call_tool(
            "resolve_party",
            {
                "query": "Ramesh",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert p_ambig.structured_content is not None
        assert p_ambig.structured_content["ambiguous"] is True
        assert p_ambig.structured_content["resolved_party_id"] is None

        # User clarifies "Naidu"
        p_naidu = await client.call_tool(
            "resolve_party",
            {
                "query": "Naidu",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert p_naidu.structured_content is not None
        assert p_naidu.structured_content["ambiguous"] is False
        party_id = p_naidu.structured_content["resolved_party_id"]
        assert party_id == "party_ramesh_naidu"

        # 3. Resolve items: 10 kg Sona Masoori rice + 2 L oil
        items_res = await client.call_tool(
            "resolve_items",
            {
                "query_items": [
                    {"query": "sona masoori rice", "qty": 10, "unit": "kilos"},
                    {"query": "oil", "qty": 2, "unit": "litres"},
                ],
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        resolved_list = items_res.structured_content["items"]  # type: ignore[index]
        rice_sku = resolved_list[0]["resolution"]["resolved_sku"]
        oil_sku = resolved_list[1]["resolution"]["resolved_sku"]
        assert rice_sku == "RICE_SONA_MASOORI"
        assert oil_sku == "OIL_SUNFLOWER"

        # Check stock & credit status
        stk = await client.call_tool(
            "check_stock",
            {
                "sku": rice_sku,
                "qty": 10,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert stk.structured_content["sufficient"] is True  # type: ignore[index]

        cred = await client.call_tool(
            "get_credit_status",
            {
                "party_id": party_id,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert cred.structured_content["outstanding_paise"] == 430_000  # type: ignore[index]

        # 4. Propose 10 kg rice + 2L oil = ₹940 (within ₹5,000 limit? 4300 + 940 = 5240 > 5000)
        prop1 = await client.call_tool(
            "propose_transaction",
            {
                "party_id": party_id,
                "lines": [{"sku": rice_sku, "qty": 10}, {"sku": oil_sku, "qty": 2}],
                "type": "credit_sale",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
                "language": "en",
            },
        )
        assert prop1.structured_content["total_paise"] == 94_000  # type: ignore[index]
        assert "940 rupees" in prop1.structured_content["readback_text"]  # type: ignore[index]

        # 5. User interrupts: "No, make it 3 litres of oil." -> ₹1,120 -> 4300+1120 = 5420 > 5000
        prop2 = await client.call_tool(
            "propose_transaction",
            {
                "party_id": party_id,
                "lines": [{"sku": rice_sku, "qty": 10}, {"sku": oil_sku, "qty": 3}],
                "type": "credit_sale",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
                "language": "en",
            },
        )
        p2 = prop2.structured_content
        assert p2 is not None
        assert p2["total_paise"] == 112_000
        assert p2["projected_outstanding_paise"] == 542_000
        assert p2["requires_owner_approval"] is True
        assert "1,120 rupees" in p2["readback_text"]

        # 6. Request owner approval
        apr_res = await client.call_tool(
            "request_owner_approval",
            {
                "proposal_id": p2["proposal_id"],
                "reason": p2["policy_reason"],
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        approval_id = apr_res.structured_content["approval_id"]  # type: ignore[index]

        # Even with a valid confirm token, commit MUST fail before owner approves
        confirm_token, _ = issue_confirm_token(
            secret=runtime.settings.confirm_token_secret,
            shop_id=DEMO_SHOP_ID,
            proposal_id=p2["proposal_id"],
            payload_hash=p2["payload_hash"],
            session_id=session_id,
        )
        pre_commit = await client.call_tool(
            "commit_transaction",
            {
                "proposal_id": p2["proposal_id"],
                "confirm_token": confirm_token,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert pre_commit.is_error is True

        # 7. Owner approves on WhatsApp
        await runtime.process_owner_approval_decision(
            shop_id=DEMO_SHOP_ID,
            approval_id=approval_id,
            actor_user_id=DEMO_OWNER_ID,
            approve=True,
            via="whatsapp_webhook",
            session_id=session_id,
        )

        # 8. Now commit succeeds!
        commit_res = await client.call_tool(
            "commit_transaction",
            {
                "proposal_id": p2["proposal_id"],
                "confirm_token": confirm_token,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert commit_res.is_error is False
        c_data = commit_res.structured_content
        assert c_data is not None
        assert c_data["balance_after_paise"] == 542_000
        assert c_data["invoice_number"] == "INV-4090"
        assert c_data["whatsapp_status"] == "delivered"

        # Verify PDF was generated & stock decreased
        inv = await runtime.repo.get_invoice(DEMO_SHOP_ID, c_data["invoice_id"])
        assert inv is not None and Path(inv.pdf_path).is_file()
        rice_item = await runtime.repo.get_item(DEMO_SHOP_ID, rice_sku)
        oil_item = await runtime.repo.get_item(DEMO_SHOP_ID, oil_sku)
        assert rice_item is not None and rice_item.stock_qty == Decimal("90")
        assert oil_item is not None and oil_item.stock_qty == Decimal("22")

        # 9. Draft supplier PO for low-stock Sugar (12 kg <= reorder 25 kg)
        po_res = await client.call_tool(
            "draft_purchase_order",
            {
                "sku": "SUGAR_M30",
                "qty": 50,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert po_res.structured_content["status"] == "draft_pending_owner_approval"  # type: ignore[index]

        # 10. Reverse transaction (undo) -> restores balance & stock
        rev_res = await client.call_tool(
            "reverse_transaction",
            {
                "txn_id": c_data["entry_id"],
                "reason": "Shopkeeper undo test",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert rev_res.structured_content["balance_after_paise"] == 430_000  # type: ignore[index]
        rice_restored = await runtime.repo.get_item(DEMO_SHOP_ID, rice_sku)
        assert rice_restored is not None and rice_restored.stock_qty == Decimal("100")

        # 11. Workflow timeline contains all steps including human_approved=True
        tl = await client.call_tool(
            "get_workflow_timeline",
            {
                "session_id": session_id,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
            },
        )
        events = tl.structured_content["events"]  # type: ignore[index]
        assert len(events) >= 9
        assert any(e["human_approved"] is True for e in events)


@pytest.mark.asyncio
async def test_mcp_create_party_no_phone_and_sku_resolution_and_errors(tmp_path: Path) -> None:
    server, runtime = await _setup_mcp(tmp_path)
    session_id = "sess_create_party"

    async with Client(server) as client:
        # 1. Create a new customer with NO phone number -> succeeds cleanly
        cp = await client.call_tool(
            "create_party",
            {
                "name": "Anita Kirana",
                "phone": "",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert cp.is_error is False
        party_id = cp.structured_content["party_id"]  # type: ignore[index]
        assert cp.structured_content["phone"] == ""  # type: ignore[index]

        # 2. Guessed SKU like "SKU_SUGAR_2KG" resolves automatically to SUGAR_M30
        prop = await client.call_tool(
            "propose_transaction",
            {
                "party_id": party_id,
                "lines": [{"sku": "SKU_SUGAR_2KG", "qty": 2}],
                "type": "credit_sale",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert prop.is_error is False
        pdata = prop.structured_content
        assert pdata is not None
        assert pdata["total_paise"] == 9_240

        # 3. Unknown unresolvable SKU surfaces clear ToolError message
        bad_prop = await client.call_tool(
            "propose_transaction",
            {
                "party_id": party_id,
                "lines": [{"sku": "NONEXISTENT_WIDGET_999", "qty": 1}],
                "type": "credit_sale",
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert bad_prop.is_error is True
        err_txt = bad_prop.content[0].text  # type: ignore[union-attr]
        assert "Unknown SKU" in err_txt and "resolve_items" in err_txt

        # 4. Commit proposal for phone-less customer -> PDF generated cleanly
        tok, _ = issue_confirm_token(
            secret=runtime.settings.confirm_token_secret,
            shop_id=DEMO_SHOP_ID,
            proposal_id=pdata["proposal_id"],
            payload_hash=pdata["payload_hash"],
            session_id=session_id,
        )
        comm = await client.call_tool(
            "commit_transaction",
            {
                "proposal_id": pdata["proposal_id"],
                "confirm_token": tok,
                "shop_id": DEMO_SHOP_ID,
                "actor_user_id": DEMO_STAFF_ID,
                "session_id": session_id,
            },
        )
        assert comm.is_error is False
        assert comm.structured_content["whatsapp_status"] == "generated"  # type: ignore[index]

