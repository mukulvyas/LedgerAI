# LedgerAI — Speak. It's recorded.

Real-time multilingual voice ledger agent for Indian wholesale traders and kirana shops, built with **Gemini Live API**, **Google ADK**, **Model Context Protocol (MCP)**, **FastAPI**, **Firestore**, **WhatsApp Cloud API**, and a mobile-first **React PWA**.

> **Important Prototype Disclaimer:** LedgerAI generates GST-formatted PDF invoices (CGST+SGST intra-state / IGST inter-state, HSN, sequential series) as a hackathon prototype. It does **not** perform government IRP e-invoicing, and all tax rates/rules must be verified by a Chartered Accountant (CA) before real-world business use.

## Architecture & Key Capabilities
- **Voice-First Agentic Workflow (`backend/src/ledgerai/gateway/`):** Bidirectional 16 kHz PCM16 audio in / 24 kHz PCM16 audio out with live barge-in (`interrupted` queue flush), per-turn latency metering, and tuned noisy-counter VAD.
- **English-First + 7 Target Languages:** Default UI, voice, read-back, and eval baseline in English, seamlessly supporting Hindi, Tamil, Telugu, Kannada, Marathi, Bengali, plus Hinglish & Tanglish code-switching.
- **MCP Server (`backend/mcp_server/`):** Official `mcp` Python SDK (`MCPServer`) exposing 11 strictly typed tools (`resolve_party`, `resolve_items`, `check_stock`, `get_credit_status`, `propose_transaction`, `commit_transaction`, `request_owner_approval`, `reverse_transaction`, `draft_purchase_order`, `send_invoice`, `get_workflow_timeline`), resources, and prompts.
- **Hard Guardrails (`backend/src/ledgerai/domain/`, `backend/src/ledgerai/guardrails/`):**
  - Two-phase commit with HMAC-signed, single-use `confirm_token` (`G1`/`G2`)
  - Strict owner-only approval enforcement on credit-limit breaches (`G4`, zero bypass paths)
  - Integer-paise monetary arithmetic (floats rejected) & append-only ledger reversals (`G5`/`G7`)
  - Prompt-injection sanitization & PII log redaction (`G9`/`G10`)
- **ADK Back-Office Agents (`backend/src/ledgerai/agents/`):** `InvoiceComposerAgent`, `ReorderAgent`, and `DigestAgent`.
- **Noisy Mandi Eval Harness (`evals/`):** 270 utterances (30 × 9 languages/code-switches) mixed across `clean`, `15dB`, `10dB`, `5dB`, and `0dB` SNR + CI safety gates.

## Quickstart (Local Dev)

### 1. Environment
```bash
cp .env.example .env
# Add GEMINI_API_KEY (or Google Cloud credentials) to .env for live voice.
# Local dev defaults to REPO_BACKEND=memory, AUTH_MODE=mock, MESSAGING_PROVIDER=mock.
```

### 2. Backend
```bash
cd backend
.venv/bin/uvicorn ledgerai.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend PWA
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` on a mobile viewport (390×844) or over an HTTPS tunnel on a phone.

### 4. Tests, Headless Flow & Evals
```bash
make check-brand
make lint
make typecheck
make test
make headless
make eval
```

## Documentation
- [Architecture](docs/architecture.md)
- [Guardrails](docs/guardrails.md)
- [WhatsApp Cloud API Setup](docs/whatsapp-setup.md)
- [3-Minute Demo Script](docs/demo-script.md)
- [Unit Economics](docs/unit-economics.md)
- [Design System](design/DESIGN_SYSTEM.md) & [Screen Index](design/SCREEN_INDEX.md)
