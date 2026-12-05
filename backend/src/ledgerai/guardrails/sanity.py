"""Numeric sanity, audio confidence, and read-back verification helpers (G3, G5)."""
import re

from ledgerai.domain.models import Proposal
from ledgerai.domain.money import paise_to_rupees_str


def extract_numbers(text: str) -> list[str]:
    """Extract normalized integer/decimal numeric tokens from text (ignoring commas)."""
    if not text:
        return []
    cleaned = text.replace(",", "")
    raw_nums = re.findall(r"\d+(?:\.\d+)?", cleaned)
    normalized: list[str] = []
    for n in raw_nums:
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        normalized.append(n)
    return normalized


def verify_readback_numbers(spoken_transcript: str, proposal: Proposal) -> tuple[bool, list[str]]:
    """Verify that the key numeric quantities & total from `proposal` appear in `spoken_transcript`."""
    spoken_nums = extract_numbers(spoken_transcript)
    expected_total = paise_to_rupees_str(proposal.total_paise, include_symbol=False).replace(",", "")
    missing: list[str] = []
    if expected_total not in spoken_nums:
        missing.append(expected_total)
    for line in proposal.lines:
        q_str = format(line.qty.normalize(), "f")
        if "." in q_str:
            q_str = q_str.rstrip("0").rstrip(".")
        if q_str not in spoken_nums:
            missing.append(q_str)
    return (len(missing) == 0, missing)


def is_low_confidence_audio(
    transcript: str,
    *,
    confidence: float | None = None,
    min_confidence: float = 0.6,
) -> bool:
    """Detect unclear/noisy audio where the agent must ask to repeat rather than guess."""
    if confidence is not None and confidence < min_confidence:
        return True
    cleaned = transcript.strip().lower()
    if not cleaned or len(cleaned) < 2:
        return True
    unclear_markers = ("[inaudible]", "[noise]", "[unintelligible]", "???")
    return any(m in cleaned for m in unclear_markers)
