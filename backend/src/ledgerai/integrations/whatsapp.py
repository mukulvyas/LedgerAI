"""MessagingProvider interface and WhatsApp Business Cloud API implementation."""
import hashlib
import hmac
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel

from ledgerai.config import Settings
from ledgerai.domain.models import ApprovalRecord
from ledgerai.domain.money import paise_to_rupees_str


class DeliveryReceipt(BaseModel):
    provider: str
    message_id: str
    status: str  # "sent" | "delivered" | "read" | "failed"
    recipient: str
    detail: str = ""


class MessagingProvider(ABC):
    """Unified interface for sending WhatsApp invoices and interactive owner approval requests."""

    @abstractmethod
    async def send_owner_approval_request(
        self,
        *,
        owner_phone: str,
        approval: ApprovalRecord,
        shop_name: str,
    ) -> DeliveryReceipt: ...

    @abstractmethod
    async def send_invoice_document(
        self,
        *,
        customer_phone: str,
        invoice_number: str,
        caption: str,
        pdf_path: Path,
        pdf_url: str = "",
    ) -> DeliveryReceipt: ...


def verify_whatsapp_webhook_signature(
    *, raw_body: bytes, signature_header: str | None, app_secret: str
) -> bool:
    """Verify Meta WhatsApp Cloud API `X-Hub-Signature-256` HMAC signature."""
    if not app_secret or not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def parse_whatsapp_approval_reply(payload: dict[str, Any]) -> list[dict[str, str]]:
    """Extract approval decisions and delivery statuses from a Meta WhatsApp webhook payload."""
    events: list[dict[str, str]] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                sender = str(msg.get("from", ""))
                msg_type = msg.get("type", "")
                button_payload = ""
                if msg_type == "button":
                    button_payload = str(msg.get("button", {}).get("payload", ""))
                elif msg_type == "interactive":
                    button_payload = str(
                        msg.get("interactive", {}).get("button_reply", {}).get("id", "")
                    )
                if button_payload.startswith(("APPROVE:", "REJECT:")):
                    action, approval_id = button_payload.split(":", 1)
                    events.append(
                        {
                            "kind": "approval_reply",
                            "from_phone": sender,
                            "action": action.lower(),
                            "approval_id": approval_id,
                            "message_id": str(msg.get("id", "")),
                        }
                    )
            for st in value.get("statuses", []):
                events.append(
                    {
                        "kind": "status",
                        "message_id": str(st.get("id", "")),
                        "status": str(st.get("status", "sent")),
                        "recipient": str(st.get("recipient_id", "")),
                    }
                )
    return events


class WhatsAppCloudProvider(MessagingProvider):
    """Live Meta WhatsApp Business Cloud API provider (interactive templates + media upload)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base_url = (
            f"https://graph.facebook.com/{settings.whatsapp_api_version}"
            f"/{settings.whatsapp_phone_number_id}"
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _needs_template_fallback(resp: httpx.Response) -> bool:
        if resp.status_code not in {400, 403}:
            return False
        text = resp.text.lower()
        return any(
            marker in text
            for marker in ("131047", "131026", "re-engagement", "24 hour", "outside the allowed window")
        )

    async def send_owner_approval_request(
        self,
        *,
        owner_phone: str,
        approval: ApprovalRecord,
        shop_name: str,
    ) -> DeliveryReceipt:
        to_digits = "".join(ch for ch in owner_phone if ch.isdigit())
        body = {
            "messaging_product": "whatsapp",
            "to": to_digits,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "header": {"type": "text", "text": f"{shop_name} — Approval Needed"},
                "body": {
                    "text": (
                        f"Customer: {approval.party_name}\n"
                        f"New Credit: {paise_to_rupees_str(approval.amount_paise)}\n"
                        f"Over limit by: {paise_to_rupees_str(approval.over_limit_paise)}\n"
                        f"Reason: {approval.reason}"
                    )
                },
                "footer": {"text": f"Ref: {approval.approval_id}"},
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {"id": f"APPROVE:{approval.approval_id}", "title": "Approve"},
                        },
                        {
                            "type": "reply",
                            "reply": {"id": f"REJECT:{approval.approval_id}", "title": "Reject"},
                        },
                    ]
                },
            },
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{self._base_url}/messages", headers=self._headers(), json=body
            )
            if self._needs_template_fallback(resp) and self._settings.whatsapp_approval_template:
                template_body = {
                    "messaging_product": "whatsapp",
                    "to": to_digits,
                    "type": "template",
                    "template": {
                        "name": self._settings.whatsapp_approval_template,
                        "language": {"code": "en"},
                        "components": [
                            {
                                "type": "body",
                                "parameters": [
                                    {"type": "text", "text": approval.party_name},
                                    {"type": "text", "text": paise_to_rupees_str(approval.amount_paise)},
                                    {"type": "text", "text": paise_to_rupees_str(approval.over_limit_paise)},
                                    {"type": "text", "text": approval.approval_id},
                                ],
                            },
                            {
                                "type": "button",
                                "sub_type": "quick_reply",
                                "index": "0",
                                "parameters": [{"type": "payload", "payload": f"APPROVE:{approval.approval_id}"}],
                            },
                            {
                                "type": "button",
                                "sub_type": "quick_reply",
                                "index": "1",
                                "parameters": [{"type": "payload", "payload": f"REJECT:{approval.approval_id}"}],
                            },
                        ],
                    },
                }
                resp = await client.post(
                    f"{self._base_url}/messages", headers=self._headers(), json=template_body
                )
            resp.raise_for_status()
            data = resp.json()
            msg_id = data.get("messages", [{}])[0].get("id", "")
            return DeliveryReceipt(
                provider="whatsapp_cloud",
                message_id=msg_id,
                status="sent",
                recipient=to_digits,
            )

    async def send_invoice_document(
        self,
        *,
        customer_phone: str,
        invoice_number: str,
        caption: str,
        pdf_path: Path,
        pdf_url: str = "",
    ) -> DeliveryReceipt:
        to_digits = "".join(ch for ch in customer_phone if ch.isdigit())
        async with httpx.AsyncClient(timeout=20.0) as client:
            media_payload: dict[str, Any]
            media_id: str | None = None
            if pdf_path.is_file():
                upload_resp = await client.post(
                    f"{self._base_url}/media",
                    headers={"Authorization": f"Bearer {self._settings.whatsapp_access_token}"},
                    data={"messaging_product": "whatsapp", "type": "application/pdf"},
                    files={"file": (f"{invoice_number}.pdf", pdf_path.read_bytes(), "application/pdf")},
                )
                upload_resp.raise_for_status()
                media_id = upload_resp.json()["id"]
                media_payload = {
                    "id": media_id,
                    "filename": f"{invoice_number}.pdf",
                    "caption": caption,
                }
            else:
                media_payload = {
                    "link": pdf_url,
                    "filename": f"{invoice_number}.pdf",
                    "caption": caption,
                }

            body = {
                "messaging_product": "whatsapp",
                "to": to_digits,
                "type": "document",
                "document": media_payload,
            }
            resp = await client.post(
                f"{self._base_url}/messages", headers=self._headers(), json=body
            )
            if self._needs_template_fallback(resp) and self._settings.whatsapp_invoice_template:
                doc_param: dict[str, Any] = (
                    {"id": media_id, "filename": f"{invoice_number}.pdf"}
                    if media_id
                    else {"link": pdf_url, "filename": f"{invoice_number}.pdf"}
                )
                template_body = {
                    "messaging_product": "whatsapp",
                    "to": to_digits,
                    "type": "template",
                    "template": {
                        "name": self._settings.whatsapp_invoice_template,
                        "language": {"code": "en"},
                        "components": [
                            {
                                "type": "header",
                                "parameters": [{"type": "document", "document": doc_param}],
                            },
                            {
                                "type": "body",
                                "parameters": [
                                    {"type": "text", "text": invoice_number},
                                    {"type": "text", "text": caption[:512]},
                                ],
                            },
                        ],
                    },
                }
                resp = await client.post(
                    f"{self._base_url}/messages", headers=self._headers(), json=template_body
                )
            resp.raise_for_status()
            data = resp.json()
            msg_id = data.get("messages", [{}])[0].get("id", "")
            return DeliveryReceipt(
                provider="whatsapp_cloud",
                message_id=msg_id,
                status="sent",
                recipient=to_digits,
            )
