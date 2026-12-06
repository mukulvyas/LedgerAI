"""HMAC-signed confirmation tokens bound to {shop_id, proposal_id, payload_hash, session_id, exp}."""
import base64
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4


class TokenValidationError(PermissionError):
    """Raised when a confirm token is missing, malformed, tampered, expired, or mismatched."""


@dataclass(frozen=True)
class ConfirmTokenClaims:
    shop_id: str
    proposal_id: str
    payload_hash: str
    session_id: str
    exp: int
    nonce: str


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def issue_confirm_token(
    *,
    secret: str,
    shop_id: str,
    proposal_id: str,
    payload_hash: str,
    session_id: str,
    ttl_seconds: int = 60,
    now: datetime | None = None,
) -> tuple[str, str]:
    """Issue an HMAC-SHA256 confirm token and return (token, nonce)."""
    if not secret:
        raise ValueError("CONFIRM_TOKEN_SECRET must not be empty")
    ts = int((now or datetime.now(UTC)).timestamp())
    nonce = uuid4().hex
    payload = {
        "shop_id": shop_id,
        "proposal_id": proposal_id,
        "payload_hash": payload_hash,
        "session_id": session_id,
        "exp": ts + ttl_seconds,
        "nonce": nonce,
    }
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    sig_b64 = _b64url_encode(sig)
    return f"{payload_b64}.{sig_b64}", nonce


def verify_confirm_token(
    *,
    token: str,
    secret: str,
    expected_shop_id: str,
    expected_proposal_id: str,
    expected_payload_hash: str,
    expected_session_id: str | None = None,
    consumed_nonces: set[str] | None = None,
    now: datetime | None = None,
) -> ConfirmTokenClaims:
    """Verify signature, expiry, single-use nonce, and payload binding of a confirm_token."""
    if not token or "." not in token:
        raise TokenValidationError("Malformed or missing confirm_token")
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise TokenValidationError("Invalid confirm_token encoding") from exc

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise TokenValidationError("Invalid confirm_token signature")

    try:
        data = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        claims = ConfirmTokenClaims(
            shop_id=str(data["shop_id"]),
            proposal_id=str(data["proposal_id"]),
            payload_hash=str(data["payload_hash"]),
            session_id=str(data["session_id"]),
            exp=int(data["exp"]),
            nonce=str(data["nonce"]),
        )
    except Exception as exc:
        raise TokenValidationError("Invalid confirm_token payload") from exc

    ts = int((now or datetime.now(UTC)).timestamp())
    if ts > claims.exp:
        raise TokenValidationError("confirm_token has expired")
    if claims.shop_id != expected_shop_id:
        raise TokenValidationError("confirm_token shop_id mismatch")
    if claims.proposal_id != expected_proposal_id:
        raise TokenValidationError("confirm_token proposal_id mismatch")
    if claims.payload_hash != expected_payload_hash:
        raise TokenValidationError("confirm_token payload_hash mismatch (proposal modified)")
    if expected_session_id is not None and claims.session_id != expected_session_id:
        raise TokenValidationError("confirm_token session_id mismatch")
    if consumed_nonces is not None and claims.nonce in consumed_nonces:
        raise TokenValidationError("confirm_token replay detected")

    return claims


@dataclass(frozen=True)
class OnboardingClaims:
    uid: str
    phone: str
    email: str
    name: str
    exp: int


def issue_onboarding_token(
    *,
    secret: str,
    phone: str = "",
    email: str = "",
    name: str = "",
    uid: str = "",
    ttl_seconds: int = 1800,
    now: datetime | None = None,
) -> str:
    """Issue a short-lived HMAC-signed token carrying a verified signup identity."""
    if not secret:
        raise ValueError("CONFIRM_TOKEN_SECRET must not be empty")
    ts = int((now or datetime.now(UTC)).timestamp())
    payload = {
        "kind": "onboarding",
        "uid": uid,
        "phone": phone,
        "email": email,
        "name": name,
        "exp": ts + ttl_seconds,
    }
    payload_bytes = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_b64 = _b64url_encode(payload_bytes)
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_onboarding_token(
    *,
    token: str,
    secret: str,
    now: datetime | None = None,
) -> OnboardingClaims:
    """Verify and decode a signed onboarding token."""
    if not token or "." not in token:
        raise TokenValidationError("Malformed or missing onboarding_token")
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            secret.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
    except Exception as exc:
        raise TokenValidationError("Invalid onboarding_token encoding") from exc

    if not hmac.compare_digest(expected_sig, provided_sig):
        raise TokenValidationError("Invalid onboarding_token signature")

    try:
        data = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if data.get("kind") != "onboarding":
            raise ValueError("wrong token kind")
        claims = OnboardingClaims(
            uid=str(data.get("uid", "")),
            phone=str(data.get("phone", "")),
            email=str(data.get("email", "")),
            name=str(data.get("name", "")),
            exp=int(data["exp"]),
        )
    except Exception as exc:
        raise TokenValidationError("Invalid onboarding_token payload") from exc

    ts = int((now or datetime.now(UTC)).timestamp())
    if ts > claims.exp:
        raise TokenValidationError("Onboarding session expired. Please sign in again.")
    return claims
