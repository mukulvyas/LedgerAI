"""Integer-paise monetary helpers. Never uses floats for money."""
from decimal import ROUND_HALF_UP, Decimal

MoneyInput = int | str | Decimal


def rupees_to_paise(amount: MoneyInput) -> int:
    """Convert a rupee amount (int, str, or Decimal) into integer paise.

    Raises TypeError if a float is passed to enforce exact monetary representation.
    """
    if isinstance(amount, bool):
        raise TypeError("Boolean is not a valid monetary amount")
    if isinstance(amount, float):
        raise TypeError("Float money is forbidden; pass int, str, or Decimal")
    dec = Decimal(str(amount).strip())
    if not dec.is_finite():
        raise ValueError("Monetary amount must be finite")
    paise = (dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(paise)


def _format_indian_int(n: int) -> str:
    """Format a non-negative integer using Indian lakh/crore grouping (e.g. 1,84,320)."""
    s = str(n)
    if len(s) <= 3:
        return s
    last3 = s[-3:]
    rest = s[:-3]
    groups: list[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last3


def paise_to_rupees_str(paise: int, *, include_symbol: bool = True) -> str:
    """Format integer paise into Indian Rupee string (e.g. '₹1,120' or '₹940.50')."""
    sign = "-" if paise < 0 else ""
    abs_p = abs(paise)
    rupees, rem = divmod(abs_p, 100)
    formatted = _format_indian_int(rupees)
    prefix = "₹" if include_symbol else ""
    if rem == 0:
        return f"{sign}{prefix}{formatted}"
    return f"{sign}{prefix}{formatted}.{rem:02d}"


def paise_to_spoken_rupees(paise: int) -> str:
    """Format integer paise for clear spoken read-back (e.g. '940 rupees' or '940 rupees 50 paise')."""
    abs_p = abs(paise)
    rupees, rem = divmod(abs_p, 100)
    if rem == 0:
        return f"{rupees:,} rupees" if rupees >= 1000 else f"{rupees} rupees"
    return f"{rupees} rupees {rem} paise"


def compute_line_total_paise(qty: Decimal, unit_price_paise: int) -> int:
    """Compute exact line total in integer paise using Decimal quantity."""
    if qty < 0:
        raise ValueError("Quantity cannot be negative")
    if unit_price_paise < 0:
        raise ValueError("Unit price cannot be negative")
    total = (qty * Decimal(unit_price_paise)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(total)


def compute_gst_paise(
    taxable_paise: int, gst_rate_bps: int, *, inter_state: bool = False
) -> tuple[int, int, int]:
    """Compute (cgst_paise, sgst_paise, igst_paise) from taxable amount and GST bps (e.g. 500 = 5%)."""
    if taxable_paise < 0 or gst_rate_bps < 0:
        raise ValueError("Taxable amount and GST rate must be non-negative")
    if gst_rate_bps == 0 or taxable_paise == 0:
        return (0, 0, 0)
    total_tax = int(
        (Decimal(taxable_paise) * Decimal(gst_rate_bps) / Decimal("10000")).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )
    if inter_state:
        return (0, 0, total_tax)
    cgst = total_tax // 2
    sgst = total_tax - cgst
    return (cgst, sgst, 0)


_ONES = (
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
)
_TENS = ("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return f"{_TENS[n // 10]} {_ONES[n % 10]}".strip()


def _int_to_indian_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts: list[str] = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1_000)
    hundred, rem = divmod(n, 100)
    if crore:
        parts.append(f"{_int_to_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_two_digits(lakh)} Lakh")
    if thousand:
        parts.append(f"{_two_digits(thousand)} Thousand")
    if hundred:
        parts.append(f"{_ONES[hundred]} Hundred")
    if rem:
        parts.append(_two_digits(rem))
    return " ".join(parts)


def amount_in_words_inr(paise: int) -> str:
    """Convert integer paise into Indian English currency words for GST invoices."""
    abs_p = abs(paise)
    rupees, rem = divmod(abs_p, 100)
    words = f"{_int_to_indian_words(rupees)} Rupees"
    if rem:
        words += f" and {_two_digits(rem)} Paise"
    return f"{words} Only"
