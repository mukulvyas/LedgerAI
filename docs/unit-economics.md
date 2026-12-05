# LedgerAI Unit Economics (~₹1 / Transaction)

Target merchant segment: Indian Tier-2/3 kirana & wholesale traders averaging 40–100 credit/billing transactions per day.

## Per-Transaction Cost Estimate (USD → INR at ₹85/$)

| Component | Usage per Typical 3-Turn Voice Entry | Estimated Cost (INR) |
|---|---|---:|
| **Gemini Live Audio Input** (~12 s user speech @ 16 kHz / ~300 tokens) | ~300 audio input tokens + ~900 prompt/tool context tokens | ₹0.28 |
| **Gemini Live Audio Output** (~10 s spoken read-back + confirmation) | ~350 audio output tokens | ₹0.42 |
| **ADK Back-Office Agents** (`InvoiceComposerAgent` / `ReorderAgent` on Flash) | ~450 text tokens (post-commit only) | ₹0.04 |
| **Firestore Reads/Writes** | ~6 reads, ~5 atomic writes | ₹0.03 |
| **Cloud Run Gateway** (amortized WebSocket compute) | ~20 s active connection | ₹0.05 |
| **WhatsApp Utility Template** (India utility conversation / PDF) | 1 utility message | ₹0.12 |
| **Total Estimated Cost per Voice Transaction** | | **~₹0.94 / txn** |

*Note:* Token/audio estimates are modeled from typical 3-turn session sizes (`~1,200` input tokens, `~350` output tokens per committed entry) and `evals/runner/run_evals.py` usage budgets; measure exact billed usage in Cloud Billing once live production traffic is enabled.
