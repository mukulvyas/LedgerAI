"""PII redaction utilities for structured logs and telemetry (G10)."""
import re
from typing import Any

_PHONE_RE = re.compile(r"(\+?\d{1,3}[\s\-]?)?(\d{6})(\d{4})\b")
_GSTIN_RE = re.compile(r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z])\b")


def redact_phone(phone: str) -> str:
    """Mask all but the last 4 digits of a phone number."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "****"
    return f"***{digits[-4:]}"


def redact_gstin(gstin: str) -> str:
    """Mask middle characters of a 15-char Indian GSTIN."""
    g = gstin.strip().upper()
    if len(g) != 15:
        return "[REDACTED_GSTIN]"
    return f"{g[:2]}***********{g[-2:]}"


def redact_text(text: str) -> str:
    """Redact phone numbers and GSTINs inside free-form log strings."""
    out = _GSTIN_RE.sub(lambda m: redact_gstin(m.group(1)), text)
    out = _PHONE_RE.sub(lambda m: f"***{m.group(3)}", out)
    return out


def redact_mapping(payload: dict[str, Any]) -> dict[str, Any]:
    """Recursively redact sensitive fields (phone, gstin, secrets) in log dictionaries."""
    sensitive_keys = {"phone", "owner_phone", "customer_phone", "gstin", "token", "secret", "confirm_token"}
    sanitized: dict[str, Any] = {}
    for k, v in payload.items():
        kl = k.lower()
        if isinstance(v, dict):
            sanitized[k] = redact_mapping(v)
        elif kl in sensitive_keys and isinstance(v, str):
            if "phone" in kl:
                sanitized[k] = redact_phone(v)
            elif "gstin" in kl:
                sanitized[k] = redact_gstin(v)
            else:
                sanitized[k] = "[REDACTED]"
        elif isinstance(v, str):
            sanitized[k] = redact_text(v)
        else:
            sanitized[k] = v
    return sanitized
