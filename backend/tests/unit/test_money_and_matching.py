"""Unit tests for money helpers and multilingual entity resolution."""
from decimal import Decimal

import pytest

from ledgerai.domain.matching import (
    normalize_unit,
    resolve_item_candidates,
    resolve_party_candidates,
)
from ledgerai.domain.models import Item, Party
from ledgerai.domain.money import (
    amount_in_words_inr,
    compute_gst_paise,
    compute_line_total_paise,
    paise_to_rupees_str,
    rupees_to_paise,
)


def test_rupees_to_paise_rejects_float() -> None:
    with pytest.raises(TypeError):
        rupees_to_paise(10.5)  # type: ignore[arg-type]


def test_money_formatting_and_gst() -> None:
    assert rupees_to_paise("1120.50") == 112050
    assert paise_to_rupees_str(112000) == "₹1,120"
    assert paise_to_rupees_str(18432000) == "₹1,84,320"
    assert compute_line_total_paise(Decimal("10"), 5800) == 58000
    assert compute_gst_paise(100000, 500, inter_state=False) == (2500, 2500, 0)
    assert compute_gst_paise(100000, 500, inter_state=True) == (0, 0, 5000)
    assert amount_in_words_inr(112000) == "One Thousand One Hundred Twenty Rupees Only"


def test_party_disambiguation_ramesh() -> None:
    parties = [
        Party(party_id="p1", shop_id="s1", name="Ramesh Naidu", aliases=["रमेश नायडू", "Naidu"]),
        Party(party_id="p2", shop_id="s1", name="Ramesh Traders", aliases=["रमेश ट्रेडर्स"]),
        Party(party_id="p3", shop_id="s1", name="Murugan Stores"),
    ]
    res = resolve_party_candidates("Ramesh", parties)
    assert res.ambiguous is True
    assert res.resolved_party_id is None
    assert {c.party_id for c in res.candidates} >= {"p1", "p2"}

    res2 = resolve_party_candidates("Naidu", parties)
    assert res2.ambiguous is False
    assert res2.resolved_party_id == "p1"

    res3 = resolve_party_candidates("Naidoo", parties)
    assert res3.ambiguous is False
    assert res3.resolved_party_id == "p1"


def test_item_resolution_and_unit_normalization() -> None:
    items = [
        Item(
            sku="RICE_SM",
            shop_id="s1",
            name="Sona Masoori Rice",
            aliases=["sona masoori", "sona masuri", "chawal", "rice", "अरिसी"],
            unit="kg",
            price_paise=5800,
            stock_qty=Decimal("100"),
        ),
        Item(
            sku="OIL_SF",
            shop_id="s1",
            name="Sunflower Oil",
            aliases=["tel", "oil", "ennai"],
            unit="litre",
            price_paise=18000,
            stock_qty=Decimal("25"),
        ),
    ]
    assert normalize_unit("kilos") == "kg"
    assert normalize_unit("litres") == "litre"
    assert normalize_unit("बोरी") == "bag"

    r1 = resolve_item_candidates("sona masuri chawal", items, unit_hint="kilos")
    assert r1.resolved_sku == "RICE_SM"

    r2 = resolve_item_candidates("tel", items, unit_hint="litre")
    assert r2.resolved_sku == "OIL_SF"
