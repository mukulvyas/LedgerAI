"""Local interactive voice pipeline implementing LiveModelTransport when GEMINI_API_KEY is unset."""
import asyncio
import re
from collections.abc import AsyncIterator
from typing import Any

from ledgerai.domain.matching import resolve_item_candidates, resolve_party_candidates
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.gateway.audio import generate_tone_pcm
from ledgerai.gateway.confirmation_gate import classify_confirmation_transcript
from ledgerai.gateway.live_session import (
    LiveModelTransport,
    LiveServerEvent,
    LiveToolCall,
)
from ledgerai.services.tool_runtime import LedgerToolRuntime


class LocalVoicePipelineTransport(LiveModelTransport):
    """Interactive local voice/NLU transport that drives real MCP tools via VoiceSessionCoordinator."""

    def __init__(
        self,
        *,
        runtime: LedgerToolRuntime,
        shop_id: str,
        actor_user_id: str,
        language: str = "en",
    ) -> None:
        self._runtime = runtime
        self._shop_id = shop_id
        self._actor_user_id = actor_user_id
        self._language = language
        self._queue: asyncio.Queue[LiveServerEvent | None] = asyncio.Queue()
        self._call_seq = 0
        self._pending_party_id: str | None = None
        self._pending_party_name: str | None = None
        self._pending_lines: list[dict[str, Any]] = []
        self._pending_txn_type: str = "credit_sale"
        self._pending_payment_paise: int = 0
        self._pending_proposal_id: str | None = None
        self._pending_requires_approval: bool = False
        self._pending_policy_reason: str = ""
        self._awaiting_disambiguation: bool = False
        self._last_committed_id: str | None = None
        self._audio_turn_emitted: bool = False

    def _next_call_id(self) -> str:
        self._call_seq += 1
        return f"local_call_{self._call_seq}"

    async def connect(self, *, system_prompt: str, mcp_tools: list[Any]) -> None:
        await self._queue.put(
            LiveServerEvent(
                kind="output_transcript",
                text="Ready. Tap and speak your ledger entry, payment, or stock check.",
            )
        )

    async def send_audio(self, pcm16_16khz: bytes) -> None:
        # AudioWorklet streams 16kHz PCM16; browser SpeechRecognition or text submits finalized speech.
        if not self._audio_turn_emitted and len(pcm16_16khz) > 0:
            self._audio_turn_emitted = True

    async def send_text(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        await self._queue.put(LiveServerEvent(kind="input_transcript", text=cleaned, is_final=True))
        await self._handle_utterance(cleaned)

    async def _handle_utterance(self, text: str) -> None:
        low = text.lower()

        # 1. Undo / reverse last entry
        if any(w in low for w in ("undo", "cancel last", "reverse", "wapas")):
            entries = await self._runtime.repo.list_ledger_entries(self._shop_id, limit=1)
            target_id = self._last_committed_id or (entries[0].entry_id if entries else "")
            if not target_id:
                await self._speak("There is no recent entry to undo.")
                return
            await self._queue.put(
                LiveServerEvent(
                    kind="tool_call",
                    tool_calls=[
                        LiveToolCall(
                            call_id=self._next_call_id(),
                            name="reverse_transaction",
                            args={"txn_id": target_id, "reason": "User requested undo by voice"},
                        )
                    ],
                )
            )
            return

        parties = await self._runtime.repo.list_parties(self._shop_id)
        items = await self._runtime.repo.list_items(self._shop_id)

        # 1b. Natural shopkeeper Q&A: greetings, total dues, low stock, pending approvals, customer balance
        if any(w in low for w in ("hello", "hi ", "namaste", "hey")) and len(low.split()) <= 4:
            await self._speak(
                "Namaste! Tell me a sale, payment received, customer balance, or low stock question."
            )
            return

        if any(w in low for w in ("low stock", "running low", "reorder", "kam hai", "stock check")) and not re.search(r"\d", low):
            low_items = [it for it in items if it.stock_qty <= it.reorder_level]
            if not low_items:
                await self._speak("All items are well stocked right now.")
            else:
                summary = ", ".join(f"{it.name} ({it.stock_qty} {it.unit})" for it in low_items[:3])
                await self._speak(f"Running low on {len(low_items)} item(s): {summary}.")
            return

        if any(w in low for w in ("pending", "approval", "waiting")) and not self._pending_proposal_id:
            approvals = await self._runtime.repo.list_approvals(self._shop_id)
            pend = [a for a in approvals if a.status.value == "pending"]
            if not pend:
                await self._speak("No credit approvals are waiting right now.")
            else:
                first = pend[0]
                await self._speak(
                    f"{len(pend)} approval pending: {first.party_name} for {paise_to_rupees_str(first.amount_paise)}."
                )
            return

        if any(w in low for w in ("balance", "owe", "due", "khata", "baaki", "hisaab", "collect")) and not any(
            w in low for w in ("add", "credit", "paid", "payment", "jama", "give", "sold")
        ):
            for p in parties:
                if p.name.lower() in low or p.name.split()[0].lower() in low:
                    await self._speak(
                        f"{p.name} owes {paise_to_rupees_str(p.outstanding_paise)} out of a {paise_to_rupees_str(p.credit_limit_paise)} credit limit."
                    )
                    return
            total_due = sum(max(0, p.outstanding_paise) for p in parties)
            due_count = sum(1 for p in parties if p.outstanding_paise > 0)
            await self._speak(
                f"Total money to collect is {paise_to_rupees_str(total_due)} across {due_count} customers."
            )
            return

        # 2. Confirmation of an active proposal
        if self._pending_proposal_id and classify_confirmation_transcript(text) == "YES":
            if self._pending_requires_approval:
                await self._queue.put(
                    LiveServerEvent(
                        kind="tool_call",
                        tool_calls=[
                            LiveToolCall(
                                call_id=self._next_call_id(),
                                name="request_owner_approval",
                                args={
                                    "proposal_id": self._pending_proposal_id,
                                    "reason": self._pending_policy_reason or "Credit limit exceeded",
                                },
                            )
                        ],
                    )
                )
            else:
                await self._queue.put(
                    LiveServerEvent(
                        kind="tool_call",
                        tool_calls=[
                            LiveToolCall(
                                call_id=self._next_call_id(),
                                name="commit_transaction",
                                args={"proposal_id": self._pending_proposal_id},
                            )
                        ],
                    )
                )
            return

        # 3. Correction (e.g., "No, make it 3 litres of oil")
        if self._pending_lines and any(w in low for w in ("make it", "change", "nahi", "no,", "instead")):
            items = await self._runtime.repo.list_items(self._shop_id)
            updated = self._extract_lines(text, items)
            if updated and self._pending_party_id:
                new_by_sku = {line["sku"]: line for line in updated}
                merged = [new_by_sku.get(old["sku"], old) for old in self._pending_lines]
                for sku, line in new_by_sku.items():
                    if all(m["sku"] != sku for m in merged):
                        merged.append(line)
                self._pending_lines = merged
                await self._propose_current()
                return

        # 4. Disambiguation reply (e.g., "Naidu" or "I mean Ramesh Naidu")
        if self._awaiting_disambiguation:
            stripped = re.sub(r"\b(i mean|wala|the|mr|ji)\b", "", text, flags=re.I).strip()
            p_res = resolve_party_candidates(stripped or text, parties)
            if p_res.resolved_party_id:
                self._awaiting_disambiguation = False
                self._pending_party_id = p_res.resolved_party_id
                self._pending_party_name = p_res.candidates[0].name
                if self._pending_txn_type == "payment_received" and self._pending_payment_paise > 0:
                    await self._propose_payment(self._pending_payment_paise)
                    return
                if self._pending_lines:
                    await self._propose_current()
                else:
                    await self._speak(f"Got it, {self._pending_party_name}. What items or amount?")
                return

        # 5. Parse fresh utterance (party + items + txn_type)
        # Convert common spoken Hindi/English number words to digits before parsing
        word_nums = {
            "one": "1", "ek": "1",
            "two": "2", "do": "2",
            "three": "3", "teen": "3",
            "four": "4", "char": "4",
            "five": "5", "paanch": "5", "panch": "5",
            "ten": "10", "das": "10",
            "twenty": "20", "bees": "20",
        }
        normalized_text = text
        for word, digit in word_nums.items():
            normalized_text = re.sub(rf"\b{word}\b", digit, normalized_text, flags=re.I)
        low_norm = normalized_text.lower()

        self._pending_txn_type = (
            "payment_received"
            if any(w in low_norm for w in ("paid", "payment", "received", "jama", "gave"))
            else ("cash_sale" if "cash" in low_norm else "credit_sale")
        )

        # Find party mention
        matched_party_res = None
        for p in parties:
            first_tok = p.name.split()[0].lower()
            if p.name.lower() in low_norm or first_tok in low_norm:
                matched_party_res = resolve_party_candidates(
                    p.name if p.name.lower() in low_norm else first_tok, parties
                )
                break
        if matched_party_res is None:
            # Try words after "for" / "to" / "from"
            m = re.search(r"\b(?:for|to|from|ko|se)\s+([a-zA-Z\u0900-\u0DFF\s]{2,30})", normalized_text, re.I)
            if m:
                matched_party_res = resolve_party_candidates(m.group(1).strip(), parties)

        # Payment received flow
        if self._pending_txn_type == "payment_received":
            amt_match = re.search(r"(\d[\d,]*)", low_norm)
            if amt_match:
                rupees = int(amt_match.group(1).replace(",", ""))
                self._pending_payment_paise = rupees * 100
                self._pending_lines = []
                if matched_party_res and matched_party_res.resolved_party_id:
                    self._pending_party_id = matched_party_res.resolved_party_id
                    self._pending_party_name = matched_party_res.candidates[0].name
                    await self._propose_payment(self._pending_payment_paise)
                    return

        # Item extraction
        extracted_lines = self._extract_lines(normalized_text, items)
        if extracted_lines:
            self._pending_lines = extracted_lines

        if matched_party_res is not None:
            if matched_party_res.ambiguous:
                self._awaiting_disambiguation = True
                await self._queue.put(
                    LiveServerEvent(
                        kind="tool_call",
                        tool_calls=[
                            LiveToolCall(
                                call_id=self._next_call_id(),
                                name="resolve_party",
                                args={"query": matched_party_res.query},
                            )
                        ],
                    )
                )
                return
            if matched_party_res.resolved_party_id:
                self._pending_party_id = matched_party_res.resolved_party_id
                self._pending_party_name = matched_party_res.candidates[0].name

        if self._pending_party_id and self._pending_lines:
            await self._propose_current()
        elif "stock" in low and self._pending_lines:
            await self._queue.put(
                LiveServerEvent(
                    kind="tool_call",
                    tool_calls=[
                        LiveToolCall(
                            call_id=self._next_call_id(),
                            name="check_stock",
                            args={
                                "sku": self._pending_lines[0]["sku"],
                                "qty": self._pending_lines[0]["qty"],
                            },
                        )
                    ],
                )
            )
        elif self._pending_lines and not self._pending_party_id:
            await self._speak("Got the items. Which customer is this for?")
        elif self._pending_party_id and not self._pending_lines:
            await self._speak(
                f"Got it, {self._pending_party_name}. How much or which items would you like to add?"
            )
        else:
            await self._speak(
                "Please tell me the customer name, items or amount—for example: 10 kg rice for Ramesh, or check low stock."
            )

    def _extract_lines(self, text: str, items: list[Any]) -> list[dict[str, Any]]:
        # Match patterns like "10 kilos of Sona Masoori rice", "2 litres oil", "3L oil"
        pattern = re.compile(
            r"(\d+(?:\.\d+)?)\s*(kilos?|kgs?|litres?|liters?|l|bags?|bori|packets?)?\s*(?:of\s+)?([a-zA-Z\u0900-\u0DFF\s]{2,35}?)(?=\s+(?:and|aur|on|for|to|credit|cash|udhaar|$)|[,.]|$)",
            re.I,
        )
        found: list[dict[str, Any]] = []
        for m in pattern.finditer(text):
            qty_val = float(m.group(1))
            unit_hint = m.group(2)
            item_phrase = m.group(3).strip()
            if not item_phrase or item_phrase.lower() in {"rupees", "rs", "inr"}:
                continue
            res = resolve_item_candidates(item_phrase, items, unit_hint=unit_hint)
            if res.resolved_sku:
                found.append({"sku": res.resolved_sku, "qty": qty_val})
        return found

    async def _propose_payment(self, amount_paise: int) -> None:
        assert self._pending_party_id is not None
        self._pending_payment_paise = 0
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="propose_transaction",
                        args={
                            "party_id": self._pending_party_id,
                            "lines": [],
                            "type": "payment_received",
                            "payment_amount_paise": amount_paise,
                            "language": self._language,
                        },
                    )
                ],
            )
        )

    async def _propose_current(self) -> None:
        assert self._pending_party_id is not None
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="propose_transaction",
                        args={
                            "party_id": self._pending_party_id,
                            "lines": self._pending_lines,
                            "type": self._pending_txn_type,
                            "language": self._language,
                        },
                    )
                ],
            )
        )

    async def _speak(self, message: str) -> None:
        await self._queue.put(LiveServerEvent(kind="output_transcript", text=message))
        await self._queue.put(LiveServerEvent(kind="audio", audio_pcm=generate_tone_pcm(duration_ms=80)))
        await self._queue.put(LiveServerEvent(kind="turn_complete"))

    async def send_tool_responses(self, responses: list[dict[str, Any]]) -> None:
        for resp in responses:
            name = resp.get("name")
            payload = resp.get("response", {})
            if "error" in payload:
                await self._speak(str(payload["error"]))
                continue

            if name == "resolve_party" and payload.get("ambiguous"):
                names = [c["name"] for c in payload.get("candidates", [])[:2]]
                await self._speak(f"I found {' and '.join(names)}. Which one?")
            elif name == "propose_transaction":
                self._pending_proposal_id = payload.get("proposal_id")
                self._pending_requires_approval = bool(payload.get("requires_owner_approval"))
                self._pending_policy_reason = str(payload.get("policy_reason", ""))
                readback = str(payload.get("readback_text", ""))
                if self._pending_requires_approval:
                    # Automatically send owner approval request when limit is exceeded
                    await self._speak(
                        f"{readback} Note: This is over the credit limit, so I've sent it to the owner for approval. You can keep serving other customers."
                    )
                    await self._queue.put(
                        LiveServerEvent(
                            kind="tool_call",
                            tool_calls=[
                                LiveToolCall(
                                    call_id=self._next_call_id(),
                                    name="request_owner_approval",
                                    args={
                                        "proposal_id": self._pending_proposal_id,
                                        "reason": self._pending_policy_reason,
                                    },
                                )
                            ],
                        )
                    )
                else:
                    await self._speak(readback)
            elif name == "commit_transaction":
                self._last_committed_id = payload.get("entry_id")
                self._pending_proposal_id = None
                self._pending_lines = []
                await self._speak(
                    f"Entry saved for {payload.get('party_name')}. "
                    f"Invoice {payload.get('invoice_number', '')} sent on WhatsApp."
                )
            elif name == "reverse_transaction":
                await self._speak(
                    f"Undone. {payload.get('party_name')} balance is now {payload.get('balance_after_display')}."
                )
            elif name == "check_stock":
                await self._speak(
                    f"{payload.get('item_name')}: {payload.get('available_qty')} remaining in stock."
                )

    async def receive_events(self) -> AsyncIterator[LiveServerEvent]:
        while True:
            item = await self._queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        await self._queue.put(None)
