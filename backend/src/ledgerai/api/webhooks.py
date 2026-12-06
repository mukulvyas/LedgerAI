"""WhatsApp Cloud API webhook verification and interactive approval/status callbacks."""
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status

from ledgerai.api.deps import AppContainer, get_container
from ledgerai.domain.models import Role
from ledgerai.guardrails.tokens import issue_confirm_token
from ledgerai.integrations.whatsapp import (
    parse_whatsapp_approval_reply,
    verify_whatsapp_webhook_signature,
)

webhook_router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@webhook_router.get("/whatsapp")
async def whatsapp_verify(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
    container: AppContainer = Depends(get_container),
) -> Response:
    """Meta WhatsApp Cloud API GET verification challenge handshake."""
    if (
        hub_mode == "subscribe"
        and hub_verify_token == container.settings.whatsapp_verify_token
    ):
        return Response(content=hub_challenge, media_type="text/plain", status_code=200)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid verify token")


@webhook_router.post("/whatsapp")
async def whatsapp_events(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    """Verify X-Hub-Signature-256, authenticate registered owner phone, and apply approval decision."""
    raw_body = await request.body()
    secret = container.settings.whatsapp_app_secret
    if secret:
        ok = verify_whatsapp_webhook_signature(
            raw_body=raw_body,
            signature_header=x_hub_signature_256,
            app_secret=secret,
        )
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid X-Hub-Signature-256 signature",
            )
    elif container.settings.messaging_provider == "whatsapp_cloud":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="WHATSAPP_APP_SECRET must be set when MESSAGING_PROVIDER=whatsapp_cloud",
        )

    payload = await request.json()
    events = parse_whatsapp_approval_reply(payload)
    processed: list[dict[str, Any]] = []

    for ev in events:
        if ev["kind"] == "approval_reply":
            approval_id = ev["approval_id"]
            from_phone = ev["from_phone"]
            approve = ev["action"] == "approve"
            req_shop_id = request.query_params.get("shop_id")
            approval = (
                await container.repo.get_approval(req_shop_id, approval_id)
                if req_shop_id
                else await container.repo.find_approval_by_id(approval_id)
            )
            if approval is None:
                continue
            shop_id = approval.shop_id
            user = await container.repo.get_user_by_phone(shop_id, from_phone)
            if user is None and not from_phone.startswith("+"):
                user = await container.repo.get_user_by_phone(shop_id, f"+{from_phone}")
            if user is None or user.role != Role.OWNER:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Webhook sender is not the registered shop owner",
                )

            updated = await container.runtime.process_owner_approval_decision(
                shop_id=shop_id,
                approval_id=approval_id,
                actor_user_id=user.user_id,
                approve=approve,
                via="whatsapp_webhook",
            )
            committed = None
            if approve:
                proposal = await container.repo.get_proposal(shop_id, updated.proposal_id)
                if proposal is not None and not proposal.committed:
                    token, _ = issue_confirm_token(
                        secret=container.settings.confirm_token_secret,
                        shop_id=shop_id,
                        proposal_id=proposal.proposal_id,
                        payload_hash=proposal.payload_hash,
                        session_id=proposal.session_id,
                        ttl_seconds=container.settings.confirm_token_ttl_seconds,
                    )
                    res = await container.runtime.commit_transaction(
                        proposal_id=proposal.proposal_id,
                        confirm_token=token,
                        shop_id=shop_id,
                        actor_user_id=user.user_id,
                        session_id=proposal.session_id,
                    )
                    committed = res.model_dump(mode="json")

            await container.broadcast_shop_event(
                shop_id,
                {
                    "type": "owner_decision",
                    "approval": updated.model_dump(mode="json"),
                    "committed": committed,
                },
            )
            processed.append({"approval_id": approval_id, "status": updated.status.value})
        elif ev["kind"] == "status":
            msg_id = ev.get("message_id", "")
            new_status = ev.get("status", "")
            if msg_id and new_status:
                inv = await container.repo.find_invoice_by_whatsapp_message_id(msg_id)
                if inv is not None:
                    inv.whatsapp_status = new_status
                    await container.repo.save_invoice(inv)
                    await container.broadcast_shop_event(
                        inv.shop_id,
                        {
                            "type": "invoice_status",
                            "invoice_id": inv.invoice_id,
                            "entry_id": inv.entry_id,
                            "invoice_number": inv.invoice_number,
                            "whatsapp_status": new_status,
                        },
                    )
                    processed.append(
                        {"invoice_id": inv.invoice_id, "whatsapp_status": new_status}
                    )

    return {"status": "ok", "processed": processed}
