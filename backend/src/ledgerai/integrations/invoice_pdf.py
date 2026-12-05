"""GST Invoice PDF generator using ReportLab with Noto script font fallback."""
from pathlib import Path
from typing import Final

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from ledgerai.config import APP_NAME, TAGLINE
from ledgerai.domain.models import LedgerEntry, Party, Shop, TransactionType
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.integrations.gst import build_gst_summary

_FONT_DIRS: Final[tuple[Path, ...]] = (
    Path(__file__).resolve().parents[4] / "assets" / "fonts",
    Path("/usr/share/fonts/truetype/noto"),
    Path("/System/Library/Fonts/Supplemental"),
)

_LANG_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "TAX INVOICE (PROTOTYPE)",
        "credit_due": "Total Credit Due / Balance",
        "thank_you": "Thank you for your business!",
    },
    "hi": {
        "title": "TAX INVOICE / कर चालान",
        "credit_due": "Total Credit Due / कुल बकाया (Udhaar)",
        "thank_you": "Dhanyavaad / Thank you for your business!",
    },
    "ta": {
        "title": "TAX INVOICE / வரி பில்",
        "credit_due": "Total Credit Due / கடன் பாக்கி",
        "thank_you": "Nandri / Thank you for your business!",
    },
    "te": {
        "title": "TAX INVOICE / పన్ను బిల్లు",
        "credit_due": "Total Credit Due / మొత్తం బాకీ",
        "thank_you": "Dhanyavaadalu / Thank you for your business!",
    },
    "kn": {
        "title": "TAX INVOICE / ತೆರಿಗೆ ಬಿಲ್",
        "credit_due": "Total Credit Due / ಒಟ್ಟು ಬಾಕಿ",
        "thank_you": "Dhanyavaadagalu / Thank you for your business!",
    },
    "mr": {
        "title": "TAX INVOICE / कर पावती",
        "credit_due": "Total Credit Due / एकूण उधार बाकी",
        "thank_you": "Dhanyavaad / Thank you for your business!",
    },
    "bn": {
        "title": "TAX INVOICE / কর চালান",
        "credit_due": "Total Credit Due / মোট বাকি",
        "thank_you": "Dhonnobad / Thank you for your business!",
    },
}


def _select_font(language: str) -> str:
    """Register bundled Noto font for regional scripts if available, else Helvetica."""
    lang_map = {
        "hi": "NotoSansDevanagari-Regular.ttf",
        "mr": "NotoSansDevanagari-Regular.ttf",
        "ta": "NotoSansTamil-Regular.ttf",
        "te": "NotoSansTelugu-Regular.ttf",
        "kn": "NotoSansKannada-Regular.ttf",
        "bn": "NotoSansBengali-Regular.ttf",
    }
    filename = lang_map.get(language, "")
    if filename:
        for d in _FONT_DIRS:
            cand = d / filename
            if cand.is_file():
                font_name = cand.stem
                if font_name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(font_name, str(cand)))
                return font_name
    return "Helvetica"


def generate_gst_invoice_pdf(
    *,
    output_path: Path,
    invoice_number: str,
    shop: Shop,
    party: Party,
    entry: LedgerEntry,
    language: str = "en",
) -> Path:
    """Render a GST-compliant invoice PDF (prototype; verify tax rules with CA) and return path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary = build_gst_summary(
        invoice_number=invoice_number, shop=shop, party=party, entry=entry
    )
    font_name = _select_font(language)
    labels = _LANG_LABELS.get(language, _LANG_LABELS["en"])

    c = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4
    margin = 18 * mm
    y = height - 20 * mm

    # Brand header bar
    c.setFillColor(colors.HexColor("#152270"))
    c.rect(margin, y - 14 * mm, width - 2 * margin, 16 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin + 5 * mm, y - 6 * mm, summary.seller_name.upper())
    c.setFont("Helvetica", 9)
    c.drawString(margin + 5 * mm, y - 11 * mm, f"{APP_NAME} — {TAGLINE}")
    doc_title = (
        "PAYMENT RECEIPT"
        if entry.txn_type == TransactionType.PAYMENT_RECEIVED
        else labels["title"]
    )
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(width - margin - 5 * mm, y - 6 * mm, doc_title)
    c.setFont("Helvetica", 9)
    c.drawRightString(width - margin - 5 * mm, y - 11 * mm, f"Invoice #{summary.invoice_number}")

    y -= 22 * mm
    c.setFillColor(colors.HexColor("#191c1f"))
    c.setFont("Helvetica", 9)
    c.drawString(margin, y, f"Seller GSTIN: {summary.seller_gstin}  |  State: {summary.seller_state_code}")
    c.drawRightString(
        width - margin,
        y,
        f"Date: {entry.created_at.strftime('%d-%b-%Y %I:%M %p UTC')}",
    )
    y -= 5 * mm
    c.drawString(margin, y, f"Address: {shop.address or 'Market Road, Wholesale Mandi'}")
    y -= 8 * mm

    # Buyer box
    c.setFillColor(colors.HexColor("#f2f3f7"))
    c.rect(margin, y - 16 * mm, width - 2 * margin, 18 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#152270"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 4 * mm, y - 4 * mm, f"Bill To: {summary.buyer_name}")
    c.setFillColor(colors.HexColor("#454651"))
    c.setFont("Helvetica", 9)
    c.drawString(
        margin + 4 * mm,
        y - 9.5 * mm,
        f"Address: {party.address or 'Local Market'}  |  Place of Supply: {summary.place_of_supply}",
    )
    if summary.buyer_gstin:
        c.drawString(margin + 4 * mm, y - 14 * mm, f"Buyer GSTIN: {summary.buyer_gstin}")
    y -= 24 * mm

    # Table header
    c.setFillColor(colors.HexColor("#2e3a87"))
    c.rect(margin, y - 7 * mm, width - 2 * margin, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margin + 3 * mm, y - 5 * mm, "Item")
    c.drawString(margin + 68 * mm, y - 5 * mm, "HSN")
    c.drawRightString(margin + 98 * mm, y - 5 * mm, "Qty")
    c.drawRightString(margin + 124 * mm, y - 5 * mm, "Rate")
    c.drawRightString(margin + 148 * mm, y - 5 * mm, "Tax")
    c.drawRightString(width - margin - 3 * mm, y - 5 * mm, "Amount")
    y -= 10 * mm

    c.setFillColor(colors.HexColor("#191c1f"))
    c.setFont("Helvetica", 9)
    if summary.lines:
        for line in summary.lines:
            tax_paise = line.cgst_paise + line.sgst_paise + line.igst_paise
            c.drawString(margin + 3 * mm, y - 3 * mm, line.item_name[:34])
            c.drawString(margin + 68 * mm, y - 3 * mm, line.hsn)
            c.drawRightString(margin + 98 * mm, y - 3 * mm, f"{line.qty} {line.unit}")
            c.drawRightString(
                margin + 124 * mm,
                y - 3 * mm,
                paise_to_rupees_str(line.unit_price_paise, include_symbol=False),
            )
            c.drawRightString(
                margin + 148 * mm,
                y - 3 * mm,
                paise_to_rupees_str(tax_paise, include_symbol=False),
            )
            c.drawRightString(
                width - margin - 3 * mm,
                y - 3 * mm,
                paise_to_rupees_str(line.total_paise, include_symbol=False),
            )
            y -= 7 * mm
    else:
        desc = (
            "Payment Received Against Account Credit"
            if entry.txn_type == TransactionType.PAYMENT_RECEIVED
            else "Ledger Entry"
        )
        c.drawString(margin + 3 * mm, y - 3 * mm, desc)
        c.drawString(margin + 68 * mm, y - 3 * mm, "—")
        c.drawRightString(margin + 98 * mm, y - 3 * mm, "1")
        c.drawRightString(
            margin + 124 * mm,
            y - 3 * mm,
            paise_to_rupees_str(entry.total_paise, include_symbol=False),
        )
        c.drawRightString(margin + 148 * mm, y - 3 * mm, "0")
        c.drawRightString(
            width - margin - 3 * mm,
            y - 3 * mm,
            paise_to_rupees_str(entry.total_paise, include_symbol=False),
        )
        y -= 7 * mm

    y -= 4 * mm
    c.setStrokeColor(colors.HexColor("#c6c5d3"))
    c.line(margin, y, width - margin, y)
    y -= 7 * mm

    # Tax totals
    c.setFont("Helvetica", 9)
    c.drawRightString(width - margin - 35 * mm, y, "Taxable Value:")
    c.drawRightString(width - margin - 3 * mm, y, paise_to_rupees_str(summary.subtotal_paise))
    y -= 5 * mm
    if summary.inter_state:
        c.drawRightString(width - margin - 35 * mm, y, "IGST:")
        c.drawRightString(width - margin - 3 * mm, y, paise_to_rupees_str(summary.igst_paise))
        y -= 5 * mm
    else:
        c.drawRightString(width - margin - 35 * mm, y, "CGST:")
        c.drawRightString(width - margin - 3 * mm, y, paise_to_rupees_str(summary.cgst_paise))
        y -= 5 * mm
        c.drawRightString(width - margin - 35 * mm, y, "SGST:")
        c.drawRightString(width - margin - 3 * mm, y, paise_to_rupees_str(summary.sgst_paise))
        y -= 5 * mm

    c.setFont("Helvetica-Bold", 11)
    c.setFillColor(colors.HexColor("#152270"))
    c.drawRightString(width - margin - 35 * mm, y - 1 * mm, "Grand Total:")
    c.drawRightString(
        width - margin - 3 * mm, y - 1 * mm, paise_to_rupees_str(summary.grand_total_paise)
    )
    y -= 9 * mm

    c.setFillColor(colors.HexColor("#191c1f"))
    c.setFont("Helvetica", 9)
    c.drawString(margin, y, f"Amount in Words: {summary.amount_in_words}")
    y -= 8 * mm

    # Credit / Balance Due box
    c.setFillColor(colors.HexColor("#ffddb5"))
    c.rect(margin, y - 9 * mm, width - 2 * margin, 10 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#2a1800"))
    try:
        c.setFont(font_name, 10)
    except Exception:
        c.setFont("Helvetica-Bold", 10)
    c.drawString(
        margin + 4 * mm,
        y - 6 * mm,
        f"{labels['credit_due']}: {paise_to_rupees_str(summary.credit_due_paise)}",
    )
    y -= 18 * mm

    c.setFillColor(colors.HexColor("#454651"))
    c.setFont("Helvetica", 8)
    c.drawString(margin, y, labels["thank_you"])
    c.drawString(
        margin,
        y - 4.5 * mm,
        f"Generated by {APP_NAME}. Prototype invoice — verify GST rules with a CA before production filing.",
    )

    c.showPage()
    c.save()
    return output_path


def generate_party_statement_pdf(
    *,
    output_path: Path,
    shop: Shop,
    party: Party,
    entries: list[LedgerEntry],
) -> Path:
    """Render an A4 Ledger Account Statement PDF for a customer."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4
    margin = 18 * mm
    y = height - 20 * mm

    c.setFillColor(colors.HexColor("#152270"))
    c.rect(margin, y - 14 * mm, width - 2 * margin, 16 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin + 5 * mm, y - 6 * mm, shop.name.upper())
    c.setFont("Helvetica", 9)
    c.drawString(margin + 5 * mm, y - 11 * mm, f"{APP_NAME} — Verified Account Statement")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(width - margin - 5 * mm, y - 8 * mm, "ACCOUNT STATEMENT")
    y -= 22 * mm

    c.setFillColor(colors.HexColor("#191c1f"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin, y, f"Customer: {party.name}")
    c.setFont("Helvetica", 9)
    c.drawRightString(width - margin, y, f"Closing Credit Due: {paise_to_rupees_str(party.outstanding_paise)}")
    y -= 5 * mm
    c.drawString(margin, y, f"Phone: {party.phone or 'N/A'}  |  Address: {party.address or 'Market Road'}")
    c.drawRightString(width - margin, y, f"Credit Limit: {paise_to_rupees_str(party.credit_limit_paise)}")
    y -= 10 * mm

    c.setFillColor(colors.HexColor("#2e3a87"))
    c.rect(margin, y - 7 * mm, width - 2 * margin, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(margin + 3 * mm, y - 5 * mm, "Date")
    c.drawString(margin + 32 * mm, y - 5 * mm, "Particulars")
    c.drawRightString(margin + 132 * mm, y - 5 * mm, "Type")
    c.drawRightString(width - margin - 3 * mm, y - 5 * mm, "Amount")
    y -= 10 * mm

    c.setFillColor(colors.HexColor("#191c1f"))
    c.setFont("Helvetica", 9)
    for e in entries[:25]:
        items_desc = ", ".join(f"{line.qty} {line.unit} {line.item_name}" for line in e.lines) or "Payment Received"
        c.drawString(margin + 3 * mm, y - 3 * mm, e.created_at.strftime("%d-%b-%y"))
        c.drawString(margin + 32 * mm, y - 3 * mm, items_desc[:48])
        c.drawRightString(margin + 132 * mm, y - 3 * mm, e.txn_type.value.replace("_", " ").title())
        c.drawRightString(width - margin - 3 * mm, y - 3 * mm, paise_to_rupees_str(e.total_paise))
        y -= 7 * mm
        if y < 30 * mm:
            c.showPage()
            y = height - 20 * mm

    y -= 6 * mm
    c.setFillColor(colors.HexColor("#454651"))
    c.setFont("Helvetica", 8)
    c.drawString(margin, y, f"Generated by {APP_NAME} ({TAGLINE}).")
    c.showPage()
    c.save()
    return output_path
