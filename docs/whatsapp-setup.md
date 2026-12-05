# WhatsApp Business Cloud API Setup Guide

LedgerAI supports live end-to-end WhatsApp delivery via `WhatsAppCloudProvider` (`MESSAGING_PROVIDER=whatsapp_cloud`) and deterministic local testing via `MockMessagingProvider` (`MESSAGING_PROVIDER=mock`).

## 1. Meta App & Phone Number Setup
1. Create a Meta App (Business type) in the Meta Developer Portal and add the **WhatsApp** product.
2. Note your **Phone Number ID** (`WHATSAPP_PHONE_NUMBER_ID`), **Permanent System User Access Token** (`WHATSAPP_ACCESS_TOKEN`), and **App Secret** (`WHATSAPP_APP_SECRET`).
3. Choose a verify token (`WHATSAPP_VERIFY_TOKEN`) and configure your webhook URL to point to `https://<your-cloud-run-url>/api/webhooks/whatsapp`.

## 2. Submit Message Templates (Pre-Approved by Meta)
Because template review takes 24–48 hours, submit these two templates early:
1. **`ledgerai_owner_approval`** (Utility):
   - Body: `Credit limit approval needed for {{1}}. New entry: {{2}} (Over limit by {{3}}). Ref: {{4}}`
   - Interactive Quick Reply buttons: `Approve` (`APPROVE:<approval_id>`), `Reject` (`REJECT:<approval_id>`).
   - *Note:* Within a 24-hour customer service window, `WhatsAppCloudProvider` also sends native interactive button messages directly.
2. **`ledgerai_gst_invoice`** (Utility):
   - Header: `DOCUMENT` (PDF)
   - Body: `Hello {{1}}, please find your GST invoice #{{2}} for {{3}}. Credit balance due: {{4}}.`

## 3. Webhook Security
Every incoming `POST /api/webhooks/whatsapp` request is verified against `X-Hub-Signature-256` using `WHATSAPP_APP_SECRET`, and approval button replies are authorized **only** when the sender phone matches a `Role.OWNER` user in that shop.
