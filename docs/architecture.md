# LedgerAI Architecture

**Core Principle:** *The model proposes; the server decides.*

```
Browser PWA (AudioWorklet 16kHz PCM in / 24kHz PCM out, React UI)
   │  WebSocket (/ws/voice) + REST (/api/*), Firebase ID Token
   ▼
FastAPI Voice Gateway (ledgerai.main + gateway/live_session.py)
   ├── Holds Gemini Live API session (google-genai client.aio.live.connect)
   ├── Enforces ConfirmationGate (G2), latency metering, barge-in flush
   ▼
In-Process / Streamable MCP Client  ◄──MCP──►  LedgerAI MCP Server (mcp_server/server.py)
                                                   │
                                                   ▼
                              Domain & Policy Layer (domain/, guardrails/)
                                                   │
               ┌───────────────────────────────────┼────────────────────────────────┐
               ▼                                   ▼                                ▼
     Repositories (Firestore / SQLite / Memory)  WhatsApp + GST PDF      ADK Back-Office Agents
```

## Key Design Decisions
1. **API Key Isolation:** Gemini API keys and signing secrets never leave the backend.
2. **Server-Injected Tenancy:** `shop_id`, `actor_user_id`, `session_id`, and `confirm_token` are stripped from Gemini tool declarations and injected server-side in `VoiceSessionCoordinator._execute_tool_call`.
3. **Integer Paise Money:** All monetary amounts use `int` paise (`domain/money.py`); `float` inputs raise `TypeError`.
4. **Append-Only Ledger:** Corrections after commit append a linked `REVERSAL` entry (`reverse_transaction`) rather than mutating or deleting rows.
