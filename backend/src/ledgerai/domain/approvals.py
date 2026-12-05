"""Strict owner approval domain rules for credit-limit breaches."""
from datetime import datetime, timedelta

from ledgerai.domain.models import (
    ApprovalRecord,
    ApprovalStatus,
    PolicyStatus,
    Proposal,
    Role,
    User,
    utc_now,
)


def create_approval_request(
    *,
    proposal: Proposal,
    reason: str,
    ttl_seconds: int = 1800,
    now: datetime | None = None,
) -> ApprovalRecord:
    """Create a pending owner approval record bound to `proposal.payload_hash`."""
    ts = now or utc_now()
    if proposal.policy_status != PolicyStatus.NEEDS_OWNER_APPROVAL:
        raise ValueError("Approval request can only be created for proposals requiring owner approval")
    return ApprovalRecord(
        shop_id=proposal.shop_id,
        proposal_id=proposal.proposal_id,
        payload_hash=proposal.payload_hash,
        party_id=proposal.party_id,
        party_name=proposal.party_name,
        requested_by_user_id=proposal.created_by_user_id,
        amount_paise=proposal.total_paise,
        over_limit_paise=proposal.over_limit_paise,
        reason=reason,
        status=ApprovalStatus.PENDING,
        created_at=ts,
        expires_at=ts + timedelta(seconds=ttl_seconds),
    )


def decide_approval(
    *,
    approval: ApprovalRecord,
    actor: User,
    approve: bool,
    via: str,
    note: str = "",
    now: datetime | None = None,
) -> ApprovalRecord:
    """Approve or reject an approval request. Strictly enforces owner role & shop tenancy."""
    ts = now or utc_now()
    if actor.shop_id != approval.shop_id:
        raise PermissionError("Cross-shop approval is forbidden")
    if actor.role != Role.OWNER:
        raise PermissionError("Only the shop owner can approve or reject credit-limit overrides")
    if approval.status != ApprovalStatus.PENDING:
        raise ValueError(f"Approval {approval.approval_id} is already {approval.status.value}")
    if ts > approval.expires_at:
        approval.status = ApprovalStatus.EXPIRED
        raise ValueError(f"Approval {approval.approval_id} has expired")

    approval.status = ApprovalStatus.APPROVED if approve else ApprovalStatus.REJECTED
    approval.decided_by_user_id = actor.user_id
    approval.decided_via = via
    approval.decision_note = note.strip()
    approval.decided_at = ts
    return approval


def verify_approval_for_commit(
    *,
    proposal: Proposal,
    approval: ApprovalRecord | None,
    decider: User | None,
    now: datetime | None = None,
) -> None:
    """Verify an approval record before committing an over-limit proposal. Raises on any gap."""
    ts = now or utc_now()
    if proposal.policy_status != PolicyStatus.NEEDS_OWNER_APPROVAL:
        return
    if approval is None:
        raise PermissionError("Owner approval required: no ApprovalRecord found")
    if approval.shop_id != proposal.shop_id:
        raise PermissionError("ApprovalRecord belongs to a different shop")
    if approval.proposal_id != proposal.proposal_id:
        raise PermissionError("ApprovalRecord does not match proposal_id")
    if approval.payload_hash != proposal.payload_hash:
        raise PermissionError("ApprovalRecord payload_hash mismatch (proposal was modified)")
    if approval.status != ApprovalStatus.APPROVED:
        raise PermissionError(f"ApprovalRecord is not approved (status={approval.status.value})")
    if approval.consumed:
        raise PermissionError("ApprovalRecord has already been consumed")
    if ts > approval.expires_at:
        raise PermissionError("ApprovalRecord has expired")
    if decider is None or decider.role != Role.OWNER or decider.shop_id != proposal.shop_id:
        raise PermissionError("ApprovalRecord was not granted by a verified owner of this shop")
