"""Fuzzy and phonetic multilingual entity resolution for parties and items."""
import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from pydantic import BaseModel

from ledgerai.domain.models import Item, Party

_UNIT_MAP: dict[str, str] = {
    "kg": "kg",
    "kgs": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "किलो": "kg",
    "किलोग्राम": "kg",
    "किग्रा": "kg",
    "கிலோ": "kg",
    "కిలో": "kg",
    "కిలోలు": "kg",
    "ಕೆಜಿ": "kg",
    "ಕಿಲೋ": "kg",
    "किग्रॅ": "kg",
    "কেজি": "kg",
    "কিলো": "kg",
    "l": "litre",
    "ltr": "litre",
    "litre": "litre",
    "litres": "litre",
    "liter": "litre",
    "liters": "litre",
    "लीटर": "litre",
    "लिटर": "litre",
    "லிட்டர்": "litre",
    "లీటర్": "litre",
    "లీటర్లు": "litre",
    "ಲೀಟರ್": "litre",
    "লিটার": "litre",
    "bag": "bag",
    "bags": "bag",
    "bori": "bag",
    "boriya": "bag",
    "बोरी": "bag",
    "packet": "packet",
    "packets": "packet",
    "pkt": "packet",
    "pack": "packet",
    "tin": "tin",
    "tins": "tin",
    "crate": "crate",
    "crates": "crate",
    "piece": "piece",
    "pieces": "piece",
    "pcs": "piece",
}


def normalize_unit(unit: str | None, default: str = "kg") -> str:
    """Normalize multilingual unit strings into canonical unit codes."""
    if not unit:
        return default
    cleaned = re.sub(r"[^a-zA-Z\u0900-\u0DFF]", "", unit).lower().strip()
    return _UNIT_MAP.get(cleaned, cleaned or default)


def _normalize_text(text: str) -> str:
    cleaned = text.strip().lower()
    cleaned = re.sub(r"[\s_\-]+", " ", cleaned)
    return cleaned


def _phonetic_skeleton(text: str) -> str:
    """Simple phonetic normalizer for Indian Latin spellings (aa->a, ee->i, oo->u, ph->f, etc.)."""
    s = _normalize_text(text)
    replacements = [
        ("aa", "a"),
        ("ee", "i"),
        ("ii", "i"),
        ("oo", "u"),
        ("uu", "u"),
        ("ph", "f"),
        ("bh", "b"),
        ("dh", "d"),
        ("th", "t"),
        ("kh", "k"),
        ("gh", "g"),
        ("sh", "s"),
        ("v", "w"),
        ("z", "j"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    # Collapse double consonants
    s = re.sub(r"([a-z])\1+", r"\1", s)
    return s


_GENERIC_PARTY_TOKENS = frozenset(
    {
        "stores",
        "store",
        "traders",
        "trader",
        "kirana",
        "provision",
        "provisions",
        "mart",
        "shop",
        "enterprises",
        "enterprise",
    }
)


def _score_candidate(query: str, target: str) -> float:
    q = _normalize_text(query)
    t = _normalize_text(target)
    if not q or not t:
        return 0.0
    if q == t:
        return 1.0
    if len(q) >= 3 and (t.startswith(q) or q in t.split()):
        # Strong prefix / token match (e.g. "Ramesh" matching "Ramesh Naidu" and "Ramesh Traders")
        return 0.88
    q_distinct = [tok for tok in q.split() if tok not in _GENERIC_PARTY_TOKENS]
    t_distinct = [tok for tok in t.split() if tok not in _GENERIC_PARTY_TOKENS]
    q_core = " ".join(q_distinct) if q_distinct else q
    t_core = " ".join(t_distinct) if t_distinct else t
    seq = SequenceMatcher(None, q_core, t_core).ratio()
    p_q = _phonetic_skeleton(q_core)
    p_t = _phonetic_skeleton(t_core)
    if p_q and p_q == p_t:
        return 0.94
    phon = SequenceMatcher(None, p_q, p_t).ratio()
    token_best = max(
        (SequenceMatcher(None, q_core, tok).ratio() for tok in t_distinct),
        default=0.0,
    )
    phon_token_best = max(
        (SequenceMatcher(None, p_q, _phonetic_skeleton(tok)).ratio() for tok in t_distinct),
        default=0.0,
    )
    return round(max(seq, phon * 0.96, token_best * 0.9, phon_token_best * 0.88), 4)


class PartyMatch(BaseModel):
    party_id: str
    name: str
    phone: str
    score: float
    outstanding_paise: int
    credit_limit_paise: int


class PartyResolutionResult(BaseModel):
    query: str
    candidates: list[PartyMatch]
    ambiguous: bool
    resolved_party_id: str | None = None


def resolve_party_candidates(
    query: str, parties: Sequence[Party], *, min_score: float = 0.55
) -> PartyResolutionResult:
    """Rank customer candidates across names and aliases; flag ambiguity when multiple are plausible."""
    scored: list[PartyMatch] = []
    for p in parties:
        names = [p.name, *p.aliases]
        best = max((_score_candidate(query, n) for n in names), default=0.0)
        if best >= min_score:
            scored.append(
                PartyMatch(
                    party_id=p.party_id,
                    name=p.name,
                    phone=p.phone,
                    score=best,
                    outstanding_paise=p.outstanding_paise,
                    credit_limit_paise=p.credit_limit_paise,
                )
            )
    scored.sort(key=lambda m: (-m.score, m.name))
    if not scored:
        return PartyResolutionResult(query=query, candidates=[], ambiguous=False, resolved_party_id=None)

    top = scored[0]
    close_competitors = [
        c for c in scored[1:] if (top.score - c.score) <= 0.12 and c.score >= 0.72
    ]
    ambiguous = bool(close_competitors) and top.score < 0.99
    return PartyResolutionResult(
        query=query,
        candidates=scored[:5],
        ambiguous=ambiguous,
        resolved_party_id=None if ambiguous else top.party_id,
    )


class ItemMatch(BaseModel):
    sku: str
    name: str
    unit: str
    price_paise: int
    score: float


class ItemResolutionResult(BaseModel):
    query: str
    requested_unit: str | None = None
    candidates: list[ItemMatch]
    ambiguous: bool
    resolved_sku: str | None = None


def resolve_item_candidates(
    query: str, items: Sequence[Item], *, unit_hint: str | None = None, min_score: float = 0.52
) -> ItemResolutionResult:
    """Rank inventory SKUs against spoken item name + multilingual aliases."""
    norm_unit = normalize_unit(unit_hint, default="") if unit_hint else ""
    scored: list[ItemMatch] = []
    for item in items:
        names = [item.name, *item.aliases]
        best = max((_score_candidate(query, n) for n in names), default=0.0)
        if norm_unit and normalize_unit(item.unit) == norm_unit:
            best = min(1.0, best + 0.04)
        if best >= min_score:
            scored.append(
                ItemMatch(
                    sku=item.sku,
                    name=item.name,
                    unit=item.unit,
                    price_paise=item.price_paise,
                    score=round(best, 4),
                )
            )
    scored.sort(key=lambda m: (-m.score, m.name))
    if not scored:
        return ItemResolutionResult(
            query=query,
            requested_unit=norm_unit or None,
            candidates=[],
            ambiguous=False,
            resolved_sku=None,
        )
    top = scored[0]
    close = [c for c in scored[1:] if (top.score - c.score) <= 0.08 and c.score >= 0.75]
    ambiguous = bool(close) and top.score < 0.99
    return ItemResolutionResult(
        query=query,
        requested_unit=norm_unit or None,
        candidates=scored[:5],
        ambiguous=ambiguous,
        resolved_sku=None if ambiguous else top.sku,
    )
