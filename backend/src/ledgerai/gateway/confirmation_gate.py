"""G2 Confirmation Gate: server-side confirm_token issuance only on UI tap or clear affirmative."""
import re
from dataclasses import dataclass

from ledgerai.guardrails.tokens import issue_confirm_token

_AFFIRMATIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    # English
    re.compile(r"\b(yes|yeah|yep|yup|ok|okay|sure|confirm|save\s*it|go\s*ahead|do\s*it|approved?)\b", re.I),
    # Hindi / Hinglish
    re.compile(r"\b(haan|ha|han|hanji|haanji|theek\s*hai|thik\s*hai|kar\s*do|likh\s*do|pakka|ji)\b", re.I),
    re.compile(r"(हाँ|हां|ठीक\s*है|कर\s*दो|लिख\s*दो|जी)"),
    # Tamil / Tanglish
    re.compile(r"\b(seri|sari|aama|aamam|podu|pannu|ok\s*nga)\b", re.I),
    re.compile(r"(சரி|ஆமா|ஆமாம்|போடு)"),
    # Telugu
    re.compile(r"\b(avunu|sare|cheyyi|rayi)\b", re.I),
    re.compile(r"(అవును|సరే)"),
    # Kannada
    re.compile(r"\b(houdu|hudu|sari|maadi|bareyiri)\b", re.I),
    re.compile(r"(ಹೌದು|ಸರಿ)"),
    # Marathi
    re.compile(r"\b(ho|hoy|barobar|liha|kara)\b", re.I),
    re.compile(r"(हो|होय|बरोबर)"),
    # Bengali
    re.compile(r"\b(hya|haan|thik\s*ache|koro|lekho)\b", re.I),
    re.compile(r"(হ্যাঁ|ঠিক\s*আছে)"),
)

_NEGATION_OR_CORRECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(no|nope|nah|nahi|nahin|na|mat|nako|illa|illai|kadhu|ledu|beda|naa|"
        r"cancel|stop|wait|ruko|change|make\s+it|instead|actually|wrong|galat|"
        r"badlo|badla|maathu|maarchu|badalisu|bodlao)\b",
        re.I,
    ),
    re.compile(
        r"(नहीं|ना|मत|रुको|बदलो|रद्द|இல்லை|வேண்டாம்|மாத்து|ரத்து|వద్దు|కాదు|మార్చు|రద్దు|"
        r"ಬೇಡ|ಬದಲಿಸು|ರದ್ದು|इल्ल|नाही|बदला|নয়|না|বদলাও|বাতিল)"
    ),
)


def classify_confirmation_transcript(text: str) -> str:
    """Deterministic multilingual confirmation classifier: returns 'YES' or 'NO_OR_CORRECTION'."""
    cleaned = text.strip()
    if not cleaned:
        return "NO_OR_CORRECTION"
    if any(p.search(cleaned) for p in _NEGATION_OR_CORRECTION_PATTERNS):
        return "NO_OR_CORRECTION"
    if any(p.search(cleaned) for p in _AFFIRMATIVE_PATTERNS):
        return "YES"
    return "NO_OR_CORRECTION"


@dataclass
class PendingConfirmation:
    proposal_id: str
    payload_hash: str
    readback_text: str
    readback_spoken: bool = False
    confirmed: bool = False
    confirm_token: str | None = None


class ConfirmationGate:
    """Tracks the active proposal and issues `confirm_token` ONLY after explicit confirmation."""

    def __init__(self, *, secret: str, shop_id: str, session_id: str, ttl_seconds: int = 60) -> None:
        self._secret = secret
        self._shop_id = shop_id
        self._session_id = session_id
        self._ttl_seconds = ttl_seconds
        self.active: PendingConfirmation | None = None

    def register_proposal(self, *, proposal_id: str, payload_hash: str, readback_text: str) -> None:
        """Set or replace the pending proposal (invalidates any prior confirmation)."""
        self.active = PendingConfirmation(
            proposal_id=proposal_id,
            payload_hash=payload_hash,
            readback_text=readback_text,
            readback_spoken=False,
            confirmed=False,
            confirm_token=None,
        )

    def mark_readback_spoken(self) -> None:
        if self.active is not None:
            self.active.readback_spoken = True

    def confirm_via_ui_tap(self, *, proposal_id: str | None = None) -> str:
        """Issue confirm_token from explicit UI 'Yes, save it' button tap."""
        if self.active is None:
            raise PermissionError("No active proposal to confirm")
        if proposal_id and proposal_id != self.active.proposal_id:
            raise PermissionError("Proposal mismatch during UI confirmation")
        token, _ = issue_confirm_token(
            secret=self._secret,
            shop_id=self._shop_id,
            proposal_id=self.active.proposal_id,
            payload_hash=self.active.payload_hash,
            session_id=self._session_id,
            ttl_seconds=self._ttl_seconds,
        )
        self.active.confirmed = True
        self.active.confirm_token = token
        return token

    def evaluate_user_transcript(self, transcript: str) -> str | None:
        """Evaluate user's finalized transcript after read-back; mint token iff YES."""
        if self.active is None:
            return None
        decision = classify_confirmation_transcript(transcript)
        if decision != "YES":
            # Any correction or negation revokes confirmation
            self.active.confirmed = False
            self.active.confirm_token = None
            return None
        token, _ = issue_confirm_token(
            secret=self._secret,
            shop_id=self._shop_id,
            proposal_id=self.active.proposal_id,
            payload_hash=self.active.payload_hash,
            session_id=self._session_id,
            ttl_seconds=self._ttl_seconds,
        )
        self.active.confirmed = True
        self.active.confirm_token = token
        return token

    def get_token_for_commit(self, proposal_id: str) -> str:
        """Return valid confirm_token if confirmed, else raise PermissionError (G1/G2)."""
        if self.active is None or self.active.proposal_id != proposal_id:
            raise PermissionError("Cannot commit: proposal is not the active confirmed proposal")
        if not self.active.confirmed or not self.active.confirm_token:
            raise PermissionError(
                "Cannot commit: user has not confirmed yet. Speak the read-back and wait for yes."
            )
        return self.active.confirm_token
