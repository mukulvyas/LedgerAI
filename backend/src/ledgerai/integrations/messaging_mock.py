"""In-memory mock MessagingProvider for offline dev and deterministic testing."""
from pathlib import Path
from uuid import uuid4

from ledgerai.domain.models import ApprovalRecord
from ledgerai.integrations.whatsapp import DeliveryReceipt, MessagingProvider


class MockMessagingProvider(MessagingProvider):
    """Records sent WhatsApp messages locally instead of hitting Meta Graph API."""

    def __init__(self) -> None:
        self.sent_approvals: list[dict[str, str]] = []
        self.sent_invoices: list[dict[str, str]] = []

    async def send_owner_approval_request(
        self,
        *,
        owner_phone: str,
        approval: ApprovalRecord,
        shop_name: str,
    ) -> DeliveryReceipt:
        msg_id = f"wamid.mock.{uuid4().hex[:10]}"
        self.sent_approvals.append(
            {
                "message_id": msg_id,
                "owner_phone": owner_phone,
                "approval_id": approval.approval_id,
                "proposal_id": approval.proposal_id,
                "shop_name": shop_name,
                "party_name": approval.party_name,
            }
        )
        return DeliveryReceipt(
            provider="mock",
            message_id=msg_id,
            status="delivered",
            recipient=owner_phone,
            detail="Simulated WhatsApp interactive Approve/Reject message delivered.",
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
        msg_id = f"wamid.mock.{uuid4().hex[:10]}"
        self.sent_invoices.append(
            {
                "message_id": msg_id,
                "customer_phone": customer_phone,
                "invoice_number": invoice_number,
                "caption": caption,
                "pdf_path": str(pdf_path),
            }
        )
        return DeliveryReceipt(
            provider="mock",
            message_id=msg_id,
            status="delivered",
            recipient=customer_phone,
            detail="Simulated WhatsApp GST PDF invoice delivered.",
        )
