# LedgerAI Guardrails (G1–G12)

Every guardrail below is enforced in deterministic Python code and covered by `backend/tests/security/`, `backend/tests/unit/`, `backend/tests/property/`, and `evals/safety/run_safety_suite.py`.

| ID | Guardrail | Enforcement Location |
|---|---|---|
| **G1** | Two-phase commit with HMAC `confirm_token` bound to `{shop_id, proposal_id, payload_hash, session_id, exp, nonce}` | `guardrails/tokens.py`, `services/tool_runtime.py` |
| **G2** | Confirmation gate: model cannot mint tokens; issued only on UI tap or affirmative post-readback transcript | `gateway/confirmation_gate.py`, `gateway/live_session.py` |
| **G3** | Server-generated read-back text in user language; numeric parity checker flags mismatches | `domain/ledger.py`, `guardrails/sanity.py` |
| **G4** | Strict owner approval on credit-limit breaches (`outstanding + amount > limit`), bound to `payload_hash`, owner role only, single-use | `domain/policy_engine.py`, `domain/approvals.py` |
| **G5** | Integer paise money, sanity caps (`SANITY_MAX_QTY`, `SANITY_MAX_AMOUNT_PAISE`), low-confidence repeat requests | `domain/money.py`, `guardrails/sanity.py` |
| **G6** | Idempotency keys (`commit:{proposal_id}`) and duplicate entry detection within `DUPLICATE_WINDOW_SECONDS` | `domain/policy_engine.py`, `repositories/*` |
| **G7** | Append-only ledger & full audit log; undo creates linked reversal entry | `domain/ledger.py`, `infra/firestore.rules` |
| **G8** | Shop tenancy & role authorization (`owner` vs `staff`) on every tool and REST endpoint | `auth/firebase.py`, `services/tool_runtime.py` |
| **G9** | Prompt-injection neutralization on untrusted names/notes/replies | `guardrails/injection.py` |
| **G10** | Phone & GSTIN redaction in structured JSON logs; opt-in raw audio storage | `guardrails/redaction.py`, `observability/logging.py` |
| **G11** | Timeouts on external HTTP calls & graceful fallback | `integrations/whatsapp.py`, `agents/backoffice.py` |
| **G12** | Fail closed on policy/tool/verification error — never mutates ledger on uncertainty | `services/tool_runtime.py` |
