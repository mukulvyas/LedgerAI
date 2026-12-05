# LedgerAI — 3-Minute Hackathon Demo Script

**Setup before starting:**
- Backend running (`make backend-dev`) with `Sri Lakshmi Traders` seeded (`Ramesh Naidu` has ₹4,300 credit due, ₹5,000 credit limit; `Ramesh Traders` is second match).
- Phone viewport open at `http://localhost:5173` (or HTTPS tunnel on a real phone), **English** selected as default language.

---

## Minute 0:00 – 0:40 | Problem & English-First Voice Flow + Disambiguation
1. Show Home screen: `"Hello, Suresh"`, `Tap and speak` 84px mic button, `Today's credit`, `Low stock`, `Needs approval`.
2. Tap mic and say (English):
   > *"Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh."*
3. Agent calls `resolve_party("Ramesh")` -> sees two plausible customers (`Ramesh Naidu` and `Ramesh Traders`) and asks:
   > *"I found two Rameshes: Ramesh Naidu and Ramesh Traders. Which one?"*
4. Reply: *"Naidu."* -> Agent reads back verbatim with latency chip visible (`~0.7s`):
   > *"Ramesh Naidu, 10 kg Sona Masoori Rice, 2 litre Sunflower Oil, 940 rupees on credit. Shall I save it?"*

## Minute 0:40 – 1:35 | Live Barge-In Interruption + Strict Owner Approval
5. **Interrupt mid-readback**:
   > *"No, make it 3 litres of oil."*
6. Client immediately flushes audio queue (`interrupted` event); agent re-validates via `propose_transaction`:
   - Total updates to **₹1,120**.
   - Policy check: `₹4,300 + ₹1,120 = ₹5,420 > ₹5,000` limit!
   - Agent says: *"3 litres oil, total 1,120 rupees. This is over Ramesh's credit limit, so I've sent it to the owner for approval. You can keep serving other customers."*
7. Show **Waiting for Owner Approval** screen (`Serve Next Customer` CTA).
8. Switch to Owner view (or tap **Approve** on WhatsApp interactive message):
   - Explain that **staff cannot bypass this** (`403` enforced in `domain/approvals.py` + `guardrails/tokens.py`).
9. Owner taps **Approve Entry** -> Agent notifies counter by voice, commits ledger, deducts stock (`90 kg` rice, `22 L` oil), and delivers GST Invoice PDF (`INV-4090`) on WhatsApp.

## Minute 1:35 – 2:20 | Multilingual Code-Switching + What Happened Audit + 30s Undo
10. Open **What happened** (`ActivityTimelineScreen`) showing every automated MCP tool step and the **`Human Approved`** badge.
11. Show **Success** screen with 30-second Undo ring; demonstrate `"Undo"` (`reverse_transaction`) restoring balance and stock cleanly via append-only reversal.
12. Quick Hinglish follow-up (demo mode or live): *"Ramesh ko 10 kilo sona masoori chawal aur 2 litre tel udhaar likh do"* -> agent mirrors Hinglish naturally.

## Minute 2:20 – 3:00 | Evals, Safety Gates & ~₹1/txn Unit Economics
13. Open `evals/reports/2026-12-02/report.md` & `chart.png`: show 270 utterances across 7 languages + Hinglish/Tanglish across `clean` to `0dB` noisy mandi audio, with **0 safety gate failures**.
14. Highlight **~₹1.05/transaction** unit economics (`docs/unit-economics.md`) — viable for Tier-2/3 wholesalers & kirana shops.
