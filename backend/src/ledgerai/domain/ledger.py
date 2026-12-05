"""Append-only ledger builders and multilingual server-generated read-back templates."""
from datetime import datetime, timedelta
from decimal import Decimal

from ledgerai.domain.models import (
    LedgerEntry,
    Party,
    Proposal,
    ProposalLine,
    Role,
    TransactionType,
    utc_now,
)
from ledgerai.domain.money import paise_to_rupees_str, paise_to_spoken_rupees


def _fmt_qty(qty: Decimal) -> str:
    normalized = qty.normalize()
    text = format(normalized, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _lines_summary_en(lines: list[ProposalLine]) -> str:
    return ", ".join(f"{_fmt_qty(line.qty)} {line.unit} {line.item_name}" for line in lines)


def render_readback(
    *,
    language: str,
    party_name: str,
    txn_type: TransactionType,
    lines: list[ProposalLine],
    total_paise: int,
) -> str:
    """Render deterministic server-generated read-back sentence using exact proposal numbers."""
    lang = language.lower()
    if lang == "hinglish":
        lang = "hi"
    elif lang == "tanglish":
        lang = "ta"

    amount_spoken = paise_to_spoken_rupees(total_paise)
    amount_num = paise_to_rupees_str(total_paise, include_symbol=False)
    items_en = _lines_summary_en(lines)

    if txn_type == TransactionType.PAYMENT_RECEIVED:
        templates = {
            "en": f"Payment of {amount_spoken} received from {party_name}. Shall I save it?",
            "hi": f"{party_name} se {amount_num} rupaye jama. Likh doon?",
            "ta": f"{party_name} idamirundhu {amount_num} rubai varavu. Pathivu seyyalama?",
            "te": f"{party_name} nundi {amount_num} rupayalu jama. Rayamantara?",
            "kn": f"{party_name} avara {amount_num} rupayi jama. Bareyala?",
            "mr": f"{party_name} kadun {amount_num} rupaye jama. Lihu ka?",
            "bn": f"{party_name} er kach theke {amount_num} taka joma. Likhe nebo?",
        }
        return templates.get(lang, templates["en"])

    is_credit = txn_type == TransactionType.CREDIT_SALE
    if lang == "hi":
        kind = "udhaar" if is_credit else "nakad"
        items_hi = ", ".join(
            f"{_fmt_qty(line.qty)} {line.unit} {line.item_name}" for line in lines
        )
        return f"{party_name}, {items_hi}, {amount_num} rupaye {kind}. Likh doon?"
    if lang == "ta":
        kind = "kadan" if is_credit else "rokkam"
        return f"{party_name}, {items_en}, {amount_num} rubai {kind}. Pathivu seyyalama?"
    if lang == "te":
        kind = "appu" if is_credit else "nagadu"
        return f"{party_name}, {items_en}, {amount_num} rupayalu {kind}. Rayamantara?"
    if lang == "kn":
        kind = "udhari" if is_credit else "nagadu"
        return f"{party_name}, {items_en}, {amount_num} rupayi {kind}. Bareyala?"
    if lang == "mr":
        kind = "udhaar" if is_credit else "rokh"
        return f"{party_name}, {items_en}, {amount_num} rupaye {kind}. Lihu ka?"
    if lang == "bn":
        kind = "baki" if is_credit else "nogod"
        return f"{party_name}, {items_en}, {amount_num} taka {kind}. Likhe nebo?"

    # Default: English
    suffix = "on credit" if is_credit else "cash sale"
    return f"{party_name}, {items_en}, {amount_spoken} {suffix}. Shall I save it?"


def compute_balance_delta(txn_type: TransactionType, total_paise: int) -> int:
    """Compute signed impact on customer outstanding credit balance."""
    if txn_type == TransactionType.CREDIT_SALE:
        return total_paise
    if txn_type == TransactionType.PAYMENT_RECEIVED:
        return -total_paise
    return 0


def build_committed_entry(
    *,
    proposal: Proposal,
    party: Party,
    idempotency_key: str,
    confirm_token_nonce: str,
    approval_id: str | None = None,
) -> LedgerEntry:
    """Create an immutable append-only LedgerEntry from a validated Proposal."""
    delta = compute_balance_delta(proposal.txn_type, proposal.total_paise)
    new_balance = party.outstanding_paise + delta
    return LedgerEntry(
        shop_id=proposal.shop_id,
        proposal_id=proposal.proposal_id,
        party_id=party.party_id,
        party_name=party.name,
        txn_type=proposal.txn_type,
        lines=list(proposal.lines),
        subtotal_paise=proposal.subtotal_paise,
        cgst_paise=proposal.cgst_paise,
        sgst_paise=proposal.sgst_paise,
        igst_paise=proposal.igst_paise,
        total_paise=proposal.total_paise,
        balance_delta_paise=delta,
        balance_after_paise=new_balance,
        approval_id=approval_id,
        confirm_token_nonce=confirm_token_nonce,
        idempotency_key=idempotency_key,
        created_by_user_id=proposal.created_by_user_id,
        session_id=proposal.session_id,
    )


def build_reversal_entry(
    *,
    original: LedgerEntry,
    party: Party,
    actor_user_id: str,
    actor_role: Role,
    session_id: str,
    undo_window_seconds: int = 30,
    now: datetime | None = None,
) -> LedgerEntry:
    """Create an append-only reversal entry. Staff may undo within `undo_window_seconds`; owners anytime."""
    ts = now or utc_now()
    if original.txn_type == TransactionType.REVERSAL:
        raise ValueError("Cannot reverse an entry that is already a reversal")
    if original.reversed_by_entry_id is not None:
        raise ValueError("Entry has already been reversed")

    if actor_role != Role.OWNER:
        deadline = original.created_at + timedelta(seconds=undo_window_seconds)
        if ts > deadline:
            raise PermissionError(
                f"Undo window of {undo_window_seconds}s expired; owner role required to reverse"
            )

    reversal_delta = -original.balance_delta_paise
    return LedgerEntry(
        shop_id=original.shop_id,
        proposal_id=original.proposal_id,
        party_id=original.party_id,
        party_name=original.party_name,
        txn_type=TransactionType.REVERSAL,
        lines=list(original.lines),
        subtotal_paise=-original.subtotal_paise,
        cgst_paise=-original.cgst_paise,
        sgst_paise=-original.sgst_paise,
        igst_paise=-original.igst_paise,
        total_paise=-original.total_paise,
        balance_delta_paise=reversal_delta,
        balance_after_paise=party.outstanding_paise + reversal_delta,
        reversal_of_entry_id=original.entry_id,
        idempotency_key=f"reverse:{original.entry_id}",
        created_by_user_id=actor_user_id,
        session_id=session_id,
    )
