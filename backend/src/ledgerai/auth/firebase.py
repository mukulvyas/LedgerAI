"""Firebase Auth ID token verification and shop/role resolution."""
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, status

from ledgerai.config import Settings
from ledgerai.domain.models import Role, User
from ledgerai.repositories.base import LedgerRepository

_FIREBASE_APP: Any = None


@dataclass(frozen=True)
class AuthenticatedActor:
    user_id: str
    shop_id: str
    role: Role
    name: str
    language: str = "en"


def _ensure_firebase_initialized(settings: Settings) -> Any:
    global _FIREBASE_APP
    if _FIREBASE_APP is not None:
        return _FIREBASE_APP
    import firebase_admin
    from firebase_admin import credentials

    if not firebase_admin._apps:
        options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
        _FIREBASE_APP = firebase_admin.initialize_app(credentials.ApplicationDefault(), options=options)
    else:
        _FIREBASE_APP = firebase_admin.get_app()
    return _FIREBASE_APP


def decode_firebase_id_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify and decode a Firebase ID token using the configured Firebase project."""
    try:
        _ensure_firebase_initialized(settings)
        from firebase_admin import auth as fb_auth

        return dict(fb_auth.verify_id_token(token))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Firebase ID token",
        ) from exc


async def resolve_firebase_user(
    *,
    decoded: dict[str, Any],
    repo: LedgerRepository,
) -> User | None:
    """Resolve an existing shop user from Firebase uid, phone_number, or email."""
    uid = str(decoded.get("uid", ""))
    user = await repo.get_user(uid) if uid else None
    if user is None:
        phone = str(decoded.get("phone_number", "")).strip()
        if phone:
            user = await repo.find_user_by_phone(phone)
    if user is None:
        email = str(decoded.get("email", "")).strip()
        if email:
            user = await repo.find_user_by_email(email)
    return user


async def verify_bearer_token(
    *,
    token: str,
    repo: LedgerRepository,
    settings: Settings,
) -> AuthenticatedActor:
    """Verify either a Firebase ID token (`AUTH_MODE=firebase`) or dev mock token (`AUTH_MODE=mock`)."""
    raw = token.removeprefix("Bearer ").strip()
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing auth token")

    if settings.auth_mode == "mock" and raw.startswith("mock:"):
        user_id = raw.split(":", 1)[1].strip()
        user: User | None = await repo.get_user(user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Unknown mock user {user_id}"
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your access was removed by the shop owner.",
            )
        return AuthenticatedActor(
            user_id=user.user_id,
            shop_id=user.shop_id,
            role=user.role,
            name=user.name,
            language=user.language,
        )

    if settings.auth_mode == "firebase":
        decoded = decode_firebase_id_token(raw, settings)
        uid = str(decoded.get("uid", ""))
        user = await resolve_firebase_user(decoded=decoded, repo=repo)
        if user is not None:
            if not user.is_active:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Your access was removed by the shop owner.",
                )
            return AuthenticatedActor(
                user_id=user.user_id,
                shop_id=user.shop_id,
                role=user.role,
                name=user.name,
                language=user.language,
            )
        claim_shop = str(decoded.get("shop_id", ""))
        claim_role = str(decoded.get("role", "staff"))
        if not claim_shop:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User has no assigned shop_id",
            )
        return AuthenticatedActor(
            user_id=uid,
            shop_id=claim_shop,
            role=Role(claim_role),
            name=str(decoded.get("name", "User")),
            language=str(decoded.get("language", "en")),
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid credentials for configured AUTH_MODE",
    )


def require_owner(actor: AuthenticatedActor) -> AuthenticatedActor:
    """Enforce owner role for privileged operations."""
    if actor.role != Role.OWNER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner role required",
        )
    return actor
