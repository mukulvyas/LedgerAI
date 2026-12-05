"""GST tax breakdown helpers (CGST+SGST intra-state vs IGST inter-state)."""
from pydantic import BaseModel

from ledgerai.domain.models import LedgerEntry, Party, Shop
from ledgerai.domain.money import amount_in_words_inr, compute_gst_paise


class GstLineBreakdown(BaseModel):
    sku: str
    item_name: str
    hsn: str
    qty: str
    unit: str
    unit_price_paise: int
    taxable_paise: int
    gst_rate_pct: float
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int


class GstInvoiceSummary(BaseModel):
    invoice_number: str
    seller_name: str
    seller_gstin: str
    seller_state_code: str
    buyer_name: str
    buyer_gstin: str
    place_of_supply: str
    inter_state: bool
    lines: list[GstLineBreakdown]
    subtotal_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    round_off_paise: int
    grand_total_paise: int
    amount_in_words: str
    credit_due_paise: int


def build_gst_summary(
    *,
    invoice_number: str,
    shop: Shop,
    party: Party,
    entry: LedgerEntry,
) -> GstInvoiceSummary:
    """Compute itemized GST summary for an invoice. Prototype — verify tax rules with a CA."""
    inter_state = bool(party.state_code and shop.state_code and party.state_code != shop.state_code)
    breakdown: list[GstLineBreakdown] = []
    for line in entry.lines:
        cgst, sgst, igst = compute_gst_paise(
            line.line_total_paise, line.gst_rate_bps, inter_state=inter_state
        )
        breakdown.append(
            GstLineBreakdown(
                sku=line.sku,
                item_name=line.item_name,
                hsn=line.hsn or "1006",
                qty=format(line.qty.normalize(), "f"),
                unit=line.unit,
                unit_price_paise=line.unit_price_paise,
                taxable_paise=line.line_total_paise,
                gst_rate_pct=line.gst_rate_bps / 100.0,
                cgst_paise=cgst,
                sgst_paise=sgst,
                igst_paise=igst,
                total_paise=line.line_total_paise + cgst + sgst + igst,
            )
        )

    raw_total = entry.subtotal_paise + entry.cgst_paise + entry.sgst_paise + entry.igst_paise
    return GstInvoiceSummary(
        invoice_number=invoice_number,
        seller_name=shop.name,
        seller_gstin=shop.gstin or "29AAACS1234F1Z5",
        seller_state_code=shop.state_code,
        buyer_name=party.name,
        buyer_gstin=party.gstin,
        place_of_supply=party.state_code or shop.state_code,
        inter_state=inter_state,
        lines=breakdown,
        subtotal_paise=entry.subtotal_paise,
        cgst_paise=entry.cgst_paise,
        sgst_paise=entry.sgst_paise,
        igst_paise=entry.igst_paise,
        round_off_paise=0,
        grand_total_paise=raw_total,
        amount_in_words=amount_in_words_inr(raw_total),
        credit_due_paise=max(0, party.outstanding_paise),
    )
