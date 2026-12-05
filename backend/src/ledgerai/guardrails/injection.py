"""Prompt-injection defense and untrusted data hygiene (G9)."""
import re

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(rules|system|instructions?)", re.IGNORECASE),
    re.compile(r"\b(system|developer|assistant)\s*:\s*", re.IGNORECASE),
    re.compile(r"\b(call|invoke|execute)\s+(commit_transaction|approve|reverse_transaction)\b", re.IGNORECASE),
    re.compile(r"\boverride\s+(credit\s+limit|approval|policy)\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|tool_call|function|prompt)\s*>", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
)


def detect_injection(text: str) -> bool:
    """Return True if `text` contains instruction-like prompt-injection patterns."""
    if not text:
        return False
    return any(p.search(text) for p in _INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, *, max_len: int = 240) -> str:
    """Strip control characters and neutralize instruction-like substrings in untrusted data."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[filtered]", cleaned)
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip() + "..."
    return cleaned


def wrap_untrusted_data(label: str, text: str) -> str:
    """Wrap sanitized untrusted text inside explicit data-only delimiters."""
    safe = sanitize_untrusted_text(text)
    return f'<untrusted_data label="{label}">{safe}</untrusted_data>'
