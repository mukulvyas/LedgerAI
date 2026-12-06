# LedgerAI — Speak. It's recorded.

Real-time multilingual voice ledger agent for Indian wholesale traders and kirana shops, built with **Gemini Live API**, **Google ADK**, **Model Context Protocol (MCP)**, **FastAPI**, **Firestore**, **WhatsApp Business Cloud API**, and a mobile-first **React PWA**.

> **Important Prototype Disclaimer:** LedgerAI generates GST-formatted PDF invoices (CGST+SGST intra-state / IGST inter-state with GSTIN state-code inference, HSN, and sequential numbering) as a prototype. It does **not** perform government IRP e-invoicing, and all tax rates/rules must be verified by a Chartered Accountant (CA) before real-world business use.

---

## Key Capabilities

- **Real-Time Voice Gateway ([`backend/src/ledgerai/gateway/`](backend/src/ledgerai/gateway/)):** Bidirectional `16 kHz` PCM16 audio in / `24 kHz` PCM16 audio out over `/ws/voice` with live barge-in (`interrupted` audio queue flush), per-turn TTFA latency metering, noisy-counter VAD (`live_silence_duration_ms`, `pcm16_rms`, `is_speech_above_noise_floor`), and a deterministic local voice pipeline fallback (`LocalVoicePipelineTransport` + `multilingual_nlu.py`) when Gemini Live credentials are absent.
- **English-First + 7 Target Indian Languages & Code-Switching:** Supports English (`en`), Hindi (`hi`), Tamil (`ta`), Telugu (`te`), Kannada (`kn`), Marathi (`mr`), Bengali (`bn`), plus Hinglish and Tanglish—including native Indic digits/number words, spoken read-back number parity verification, and mid-flow / post-save corrections.
- **MCP Tool Server ([`backend/mcp_server/`](backend/mcp_server/)):** Official `mcp` Python SDK (`MCPServer`) exposing 13 typed domain tools (`resolve_party`, `create_party`, `resolve_items`, `check_stock`, `get_credit_status`, `list_recent_entries`, `propose_transaction`, `commit_transaction`, `request_owner_approval`, `reverse_transaction`, `draft_purchase_order`, `send_invoice`, `get_workflow_timeline`), shop resources, and prompts. Server-side `VoiceSessionCoordinator` strips and injects `shop_id`, `actor_user_id`, `session_id`, and `confirm_token` so the model can never spoof tenancy or confirmation tokens.
- **Hard Guardrails (`G1–G12`, [`docs/guardrails.md`](docs/guardrails.md)):**
  - **Two-phase commit (`G1`/`G2`):** HMAC-SHA256 single-use `confirm_token` minted only on explicit post-readback confirmation or UI tap.
  - **Strict owner-only credit-breach approval (`G4`):** Over-limit credit sales require a payload-hash-bound, single-use `ApprovalRecord` decided exclusively by a `Role.OWNER` user (in-app or via signed WhatsApp webhook). `commit_transaction` also re-checks live customer balance at commit time to prevent concurrent-sale limit bypasses, and `PATCH /api/shop` is owner-only.
  - **Integer-paise arithmetic & append-only ledger (`G5`/`G7`):** Floats rejected; post-save edits and cancellations append linked `REVERSAL` entries with stock restoration.
- **End-to-End GST Invoicing & Live WhatsApp Cloud API ([`backend/src/ledgerai/integrations/`](backend/src/ledgerai/integrations/), [`backend/src/ledgerai/api/webhooks.py`](backend/src/ledgerai/api/webhooks.py)):**
  - Computes intra-state CGST+SGST or inter-state IGST (using explicit `state_code` or 2-digit GSTIN prefix) and renders A4 GST Invoice & Statement PDFs with ReportLab.
  - ADK `InvoiceComposerAgent` ([`backoffice.py`](backend/src/ledgerai/agents/backoffice.py)) generates multilingual WhatsApp captions with deterministic fallback and timeout protection.
  - `WhatsAppCloudProvider` uploads invoice PDFs to Meta Graph API, falls back to pre-approved Meta templates (`WHATSAPP_INVOICE_TEMPLATE`, `WHATSAPP_APPROVAL_TEMPLATE`) outside the 24-hour window (`131047`/`131026`), verifies `X-Hub-Signature-256` on `POST /api/webhooks/whatsapp`, resolves approvals dynamically across shops, and persists delivery `statuses` (`sent` → `delivered` → `read` → `failed`) onto `InvoiceRecord`.
  - Direct invoice send/resend available via `POST /api/invoices/{entry_id}/send` and the Receipt screen.
- **Unit Economics (~₹0.94 / txn):** Modeled token, compute, Firestore, and WhatsApp utility costs documented in [`docs/unit-economics.md`](docs/unit-economics.md).

---

## Repository Structure

```text
backend/
  src/ledgerai/
    agents/          # Google ADK InvoiceComposerAgent, ReorderAgent, DigestAgent
    api/             # FastAPI REST routes, auth deps, WhatsApp webhooks
    auth/            # Firebase ID token verification & mock/onboarding auth
    domain/          # Integer-paise money, matching, policy engine, approvals, ledger
    gateway/         # Gemini Live session coordinator, local voice NLU, VAD, ConfirmationGate
    guardrails/      # HMAC confirm/onboarding tokens, injection sanitizer, redaction, sanity
    integrations/    # GST summary, ReportLab PDFs, WhatsApp Cloud API & mock provider
    repositories/    # InMemory, SQLite, and Firestore async repositories
    services/        # Authoritative LedgerToolRuntime
  mcp_server/        # MCPServer tools, resources, and prompts
  scripts/           # Demo seeder and headless WebSocket/MCP session verifier
  tests/             # Unit, property, security, MCP, and integration tests
frontend/            # Mobile-first React + TypeScript + Vite PWA
evals/               # 270-utterance multilingual datasets, WAV mixer, CI safety & quality evals
infra/               # Cloud Run service YAML, backend Dockerfile, Firestore rules & indexes
prompts/             # System and ADK agent prompts
docs/                # Architecture, guardrails, WhatsApp setup, demo script, unit economics
```

---

## Quickstart (Local Development)

### Prerequisites
- Python `3.11+` (tested on Python `3.12`/`3.14`)
- Node.js `20+` and `npm`

### 1. Environment Configuration
Use [`.env.example`](.env.example) as your reference (never commit `.env` or credential files):

```bash
cp .env.example .env
# Local dev works out of the box with:
#   REPO_BACKEND=memory (or sqlite)
#   AUTH_MODE=mock
#   MESSAGING_PROVIDER=mock
# Add GEMINI_API_KEY (or GOOGLE_CLOUD_PROJECT + ADC) for live Gemini voice.
```

### 2. Backend Setup & Run
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn ledgerai.main:app --reload --host 0.0.0.0 --port 8000
```

Health check: `GET http://localhost:8000/healthz`

### 3. Frontend PWA Setup & Run
```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173` in a mobile viewport (`360×800` or `390×844`).

### 4. Docker Compose (Local Full Stack with SQLite Persistence)
```bash
cp .env.example .env
docker compose up --build
```
- Backend runs on `http://localhost:8000` (`REPO_BACKEND=sqlite`, persisted to Docker volume `ledgerai_data`).
- Frontend runs on `http://localhost:5173`.

---

## Verification, Tests & Multilingual Evals

Run all backend, brand, headless, eval, and frontend checks:

```bash
# 1. Brand guard check
./scripts/check_brand.sh

# 2. Backend lint, strict typecheck, and pytest suite (unit, property, security, MCP, integration)
cd backend
.venv/bin/ruff check src mcp_server tests
.venv/bin/mypy src/ledgerai/domain src/ledgerai/guardrails
.venv/bin/pytest -q

# 3. Headless end-to-end voice + barge-in + owner approval + GST PDF session
.venv/bin/python scripts/run_headless_session.py

# 4. Multilingual x Noisy Mandi Eval Harness (270 utterances x 5 noise levels + 5 CI safety gates)
cd ..
backend/.venv/bin/python -m evals.runner.run_evals

# 5. Frontend TypeScript & Vite production build
cd frontend
npm run build && npx tsc --noEmit
```

Latest eval report: [`evals/reports/2026-12-06/report.md`](evals/reports/2026-12-06/report.md) — **45/45 language × noise cells PASS** and **5/5 CI hard safety gates PASS** across `en`, `hinglish`, `hi`, `tanglish`, `ta`, `te`, `kn`, `mr`, and `bn` (clean, `15dB`, `10dB`, `5dB`, `0dB`).

---

## Production Deployment Guide

### 1. Google Cloud Firestore & Auth Setup
1. Enable **Firestore** (Native mode) and **Firebase Authentication** (Phone OTP and/or Google Sign-In) in your GCP/Firebase project.
2. Deploy Firestore security rules and indexes from [`infra/`](infra/):
   ```bash
   firebase deploy --only firestore:rules,firestore:indexes
   ```
   > **Note:** `FirestoreLedgerRepository.find_approval_by_id` and `find_invoice_by_whatsapp_message_id` query across shops using collection group queries (`approvals` on `approval_id`, `invoices` on `whatsapp_message_id`). Ensure single-field `COLLECTION_GROUP` exemptions are enabled in Firestore if Meta webhook callbacks arrive without `?shop_id=...`.

### 2. Deploy Directly from Google Cloud (Cloud Run Single-Service: Backend + Frontend PWA)
The root [`Dockerfile`](Dockerfile) and [`infra/Dockerfile.backend`](infra/Dockerfile.backend) run a multi-stage build that compiles [`frontend/dist/`](frontend/) and serves the React PWA, FastAPI REST API, and `/ws/voice` WebSocket from **one single Cloud Run URL** (same-origin `/api` and `wss://.../ws/voice`, no CORS setup required).

#### Option A: Google Cloud Console (No Local Docker/CLI Required)
1. Open **Google Cloud Console → Cloud Run → Create Service**.
2. Select **Continuously deploy from a repository** → connect `mukulvyas/LedgerAI` (branch `redesign-friendly-voice-ui`) → build with **Dockerfile** (`/Dockerfile`).
3. Set **Container port** to `8080`, **Request timeout** to `3600` seconds (for live voice WebSockets), and **Authentication** to *Allow unauthenticated invocations* (Firebase Auth / Bearer tokens authenticate users in-app).
4. Add environment variables / Secret Manager references from [`.env.example`](.env.example):
   - Demo/Hackathon quick deploy: `APP_ENV=prod`, `REPO_BACKEND=memory` (or `firestore`), `AUTH_MODE=mock`, `MESSAGING_PROVIDER=mock`, `GEMINI_API_KEY` (or `GOOGLE_CLOUD_PROJECT`)
   - Production deploy: `APP_ENV=prod`, `REPO_BACKEND=firestore`, `AUTH_MODE=firebase`, `MESSAGING_PROVIDER=whatsapp_cloud`, `GOOGLE_CLOUD_PROJECT`, `FIREBASE_PROJECT_ID`, `CONFIRM_TOKEN_SECRET`, `APPROVAL_SIGNING_SECRET`, `WHATSAPP_*`

#### Option B: `gcloud` CLI (Cloud Build + Cloud Run)
```bash
export PROJECT_ID="your-gcp-project-id"
export REGION="asia-south1"

# Build & push container image in Cloud Build (no local Docker required)
gcloud builds submit --tag "gcr.io/${PROJECT_ID}/ledgerai-gateway:latest" .

# Deploy to Cloud Run (set secrets via Secret Manager in production)
gcloud run deploy ledgerai-gateway \
  --image "gcr.io/${PROJECT_ID}/ledgerai-gateway:latest" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --timeout 3600 \
  --memory 1Gi \
  --cpu 1 \
  --set-env-vars "APP_ENV=prod,REPO_BACKEND=firestore,AUTH_MODE=firebase,MESSAGING_PROVIDER=whatsapp_cloud,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},FIREBASE_PROJECT_ID=${PROJECT_ID}"
```

Configure sensitive variables via **Google Cloud Secret Manager** (`--set-secrets`):
- `GEMINI_API_KEY` (if using AI Studio; or use Cloud Run service account Vertex AI permissions with `GOOGLE_CLOUD_PROJECT`)
- `CONFIRM_TOKEN_SECRET` (strong random 32+ byte secret)
- `APPROVAL_SIGNING_SECRET` (strong random 32+ byte secret)
- `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`

Verify deployment: `curl https://<cloud-run-url>/healthz`

### 3. Deploy Frontend PWA
Build [`frontend/`](frontend/) with your production Cloud Run URLs and Firebase web config (see [`.env.example`](.env.example)):

```bash
cd frontend
export VITE_API_BASE_URL="https://<cloud-run-url>"
export VITE_WS_BASE_URL="wss://<cloud-run-url>"
export VITE_AUTH_MODE="firebase"
export VITE_FIREBASE_API_KEY="..."
export VITE_FIREBASE_AUTH_DOMAIN="..."
export VITE_FIREBASE_PROJECT_ID="..."
export VITE_FIREBASE_APP_ID="..."

npm ci
npm run build
```

Host `frontend/dist/` on **Firebase Hosting**, **Cloudflare Pages**, **Netlify**, or **Cloud Storage + Load Balancer** with SPA fallback routing (`/* -> /index.html`).

### 4. Connect Meta WhatsApp Business Cloud API
Follow [`docs/whatsapp-setup.md`](docs/whatsapp-setup.md):
1. Point your Meta App Webhook URL to `https://<cloud-run-url>/api/webhooks/whatsapp` with your `WHATSAPP_VERIFY_TOKEN`.
2. Subscribe to `messages` webhook events (covers both owner `Approve`/`Reject` interactive replies and customer invoice delivery `statuses`).
3. Submit and approve the `ledgerai_gst_invoice` and `ledgerai_owner_approval` templates in Meta Business Manager for out-of-window fallback.

---

## Documentation
- [Architecture](docs/architecture.md)
- [Guardrails (G1–G12)](docs/guardrails.md)
- [WhatsApp Cloud API Setup](docs/whatsapp-setup.md)
- [3-Minute Demo Script](docs/demo-script.md)
- [Unit Economics](docs/unit-economics.md)
- [Design System](design/DESIGN_SYSTEM.md) & [Screen Index](design/SCREEN_INDEX.md)
