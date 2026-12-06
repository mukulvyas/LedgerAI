"""Local interactive voice pipeline implementing LiveModelTransport across all 7 Indian languages."""
import asyncio
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

from ledgerai.domain.matching import resolve_item_candidates, resolve_party_candidates
from ledgerai.domain.models import TransactionType
from ledgerai.domain.money import paise_to_rupees_str
from ledgerai.gateway.audio import generate_tone_pcm
from ledgerai.gateway.confirmation_gate import classify_confirmation_transcript
from ledgerai.gateway.live_session import (
    LiveModelTransport,
    LiveServerEvent,
    LiveToolCall,
)
from ledgerai.gateway.multilingual_nlu import (
    BALANCE_RE,
    CANCEL_INDIC_RE,
    CANCEL_LATIN_RE,
    CASH_RE,
    CREDIT_RE,
    DRAFT_CORRECTION_INDIC_RE,
    DRAFT_CORRECTION_LATIN_RE,
    GREETING_RE,
    LINE_PATTERN_ITEM_FIRST,
    LINE_PATTERN_QTY_FIRST,
    LOW_STOCK_RE,
    PAYMENT_RE,
    POST_SAVE_AMEND_INDIC_RE,
    POST_SAVE_AMEND_LATIN_RE,
    UNDO_INDIC_RE,
    UNDO_LATIN_RE,
    localized_phrase,
    normalize_multilingual_text,
    strip_wrong_old_clauses,
)
from ledgerai.services.tool_runtime import LedgerToolRuntime


class LocalVoicePipelineTransport(LiveModelTransport):
    """Interactive multilingual voice/NLU transport driving real MCP tools."""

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
        self._pending_replaces_entry_id: str | None = None
        self._awaiting_disambiguation: bool = False
        self._disambig_mode: str = "sale"  # "sale" | "cancel_saved" | "amend_saved"
        self._pending_raw_correction_text: str = ""
        self._last_committed_id: str | None = None
        self._last_active_party_id: str | None = None
        self._audio_turn_emitted: bool = False

    def _next_call_id(self) -> str:
        self._call_seq += 1
        return f"local_call_{self._call_seq}"

    def _clear_draft(self) -> None:
        self._pending_party_id = None
        self._pending_party_name = None
        self._pending_lines = []
        self._pending_txn_type = "credit_sale"
        self._pending_payment_paise = 0
        self._pending_proposal_id = None
        self._pending_requires_approval = False
        self._pending_policy_reason = ""
        self._pending_replaces_entry_id = None
        self._awaiting_disambiguation = False
        self._disambig_mode = "sale"
        self._pending_raw_correction_text = ""

    async def connect(self, *, system_prompt: str, mcp_tools: list[Any]) -> None:
        await self._queue.put(
            LiveServerEvent(
                kind="output_transcript",
                text=localized_phrase(self._language, "ready"),
            )
        )

    async def send_audio(self, pcm16_16khz: bytes) -> None:
        if not self._audio_turn_emitted and len(pcm16_16khz) > 0:
            self._audio_turn_emitted = True

    async def send_text(self, text: str) -> None:
        cleaned = text.strip()
        if not cleaned:
            return
        await self._queue.put(LiveServerEvent(kind="input_transcript", text=cleaned, is_final=True))
        await self._handle_utterance(cleaned)

    async def _handle_utterance(self, text: str) -> None:
        normalized_text = normalize_multilingual_text(text)
        low = text.lower().strip()
        low_norm = normalized_text.lower().strip()

        parties = await self._runtime.repo.list_parties(self._shop_id)
        items = await self._runtime.repo.list_items(self._shop_id)

        has_new_values = bool(re.search(r"\d", low_norm)) or bool(
            CASH_RE.search(low_norm)
            or CREDIT_RE.search(low_norm)
            or re.search(r"\b(make\s+it|instead|change|add|remove|hata|rate|price)\b", low_norm)
            or bool(re.search(r"(माத்து|మార్చు|ಬದಲಿಸು|बदला|বদলাও)", text))
        )

        # 1. Pure cancel of active un-saved proposal
        is_pure_cancel_word = (
            bool(CANCEL_LATIN_RE.search(low) or CANCEL_INDIC_RE.search(text))
            or low in {"no", "nope", "nahi", "nahin", "mat", "नहीं", "नाही", "இல்லை", "కాదు", "ಬೇಡ", "না"}
        )
        if self._pending_proposal_id and is_pure_cancel_word and not has_new_values:
            self._clear_draft()
            await self._queue.put(LiveServerEvent(kind="proposal_cancelled"))
            await self._speak(localized_phrase(self._language, "cancelled_unsaved"))
            return

        # 2. Undo / Cancel ALREADY-SAVED entry
        is_saved_cancel = bool(UNDO_LATIN_RE.search(low) or UNDO_INDIC_RE.search(text)) or (
            bool(CANCEL_LATIN_RE.search(low) or CANCEL_INDIC_RE.search(text))
            and not self._pending_proposal_id
            and not has_new_values
        )
        if is_saved_cancel:
            await self._handle_cancel_saved_entry(normalized_text, parties)
            return

        # 3. Confirmation of active proposal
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

        # 4. Disambiguation reply
        if self._awaiting_disambiguation:
            stripped = re.sub(r"\b(i mean|wala|the|mr|ji|avaru|garu)\b", "", text, flags=re.I).strip()
            p_res = resolve_party_candidates(stripped or text, parties)
            if p_res.resolved_party_id:
                self._awaiting_disambiguation = False
                pid = p_res.resolved_party_id
                pname = p_res.candidates[0].name
                self._last_active_party_id = pid
                if self._disambig_mode == "cancel_saved":
                    self._disambig_mode = "sale"
                    await self._reverse_party_latest(pid, pname)
                    return
                if self._disambig_mode == "amend_saved":
                    self._disambig_mode = "sale"
                    saved_text = self._pending_raw_correction_text
                    self._pending_raw_correction_text = ""
                    await self._handle_amend_saved_entry(saved_text or text, parties, items, forced_party_id=pid)
                    return
                self._pending_party_id = pid
                self._pending_party_name = pname
                if self._pending_txn_type == "payment_received" and self._pending_payment_paise > 0:
                    await self._propose_payment(self._pending_payment_paise)
                    return
                if self._pending_lines:
                    await self._propose_current()
                else:
                    await self._speak(localized_phrase(self._language, "ask_items", party=pname))
                return

        # 5. Live pre-save corrections OR post-save entry amendments
        has_active_draft = bool(
            self._pending_proposal_id or self._pending_lines or self._pending_payment_paise > 0
        )
        if has_active_draft and (
            DRAFT_CORRECTION_LATIN_RE.search(low_norm) or DRAFT_CORRECTION_INDIC_RE.search(normalized_text)
        ):
            if await self._handle_draft_correction(normalized_text, parties, items):
                return
        elif not has_active_draft and (
            POST_SAVE_AMEND_LATIN_RE.search(low_norm) or POST_SAVE_AMEND_INDIC_RE.search(normalized_text)
        ):
            if await self._handle_amend_saved_entry(normalized_text, parties, items):
                return

        # 6. Natural shopkeeper Q&A across all languages
        if GREETING_RE.search(low_norm) and len(low_norm.split()) <= 4:
            await self._speak(localized_phrase(self._language, "namaste"))
            return

        if LOW_STOCK_RE.search(low_norm) and not re.search(r"\d", low_norm):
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

        if (
            BALANCE_RE.search(low_norm)
            and not re.search(r"\d", low_norm)
            and not PAYMENT_RE.search(low_norm)
            and not any(w in low_norm for w in ("add", "give", "sold"))
        ):
            matched_bal = self._match_party_in_text(normalized_text, parties)
            if matched_bal and matched_bal.resolved_party_id:
                p_obj = next(p for p in parties if p.party_id == matched_bal.resolved_party_id)
                await self._speak(
                    f"{p_obj.name} owes {paise_to_rupees_str(p_obj.outstanding_paise)} out of a {paise_to_rupees_str(p_obj.credit_limit_paise)} credit limit."
                )
                return
            total_due = sum(max(0, p.outstanding_paise) for p in parties)
            due_count = sum(1 for p in parties if p.outstanding_paise > 0)
            await self._speak(
                f"Total money to collect is {paise_to_rupees_str(total_due)} across {due_count} customers."
            )
            return

        # 7. Fresh entry parsing across all 7 languages
        self._pending_replaces_entry_id = None
        self._pending_txn_type = (
            "payment_received"
            if PAYMENT_RE.search(normalized_text)
            else ("cash_sale" if CASH_RE.search(normalized_text) else "credit_sale")
        )

        matched_party_res = self._match_party_in_text(normalized_text, parties)

        if self._pending_txn_type == "payment_received":
            amt_match = re.search(r"(\d[\d,]*)", low_norm)
            if amt_match:
                rupees = int(amt_match.group(1).replace(",", ""))
                self._pending_payment_paise = rupees * 100
                self._pending_lines = []
                if matched_party_res and matched_party_res.resolved_party_id:
                    self._pending_party_id = matched_party_res.resolved_party_id
                    self._pending_party_name = matched_party_res.candidates[0].name
                    self._last_active_party_id = self._pending_party_id
                    await self._propose_payment(self._pending_payment_paise)
                    return

        extracted_lines = self._extract_lines(normalized_text, items)
        rate_paise = self._extract_rate_paise(normalized_text)
        if extracted_lines:
            if rate_paise and len(extracted_lines) == 1:
                extracted_lines[0]["override_price_paise"] = rate_paise
            self._pending_lines = extracted_lines

        if matched_party_res is not None:
            if matched_party_res.ambiguous:
                self._awaiting_disambiguation = True
                self._disambig_mode = "sale"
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
                self._last_active_party_id = self._pending_party_id
            elif matched_party_res.query:
                new_party_name = self._clean_new_party_name(matched_party_res.query, items)
                if new_party_name:
                    phone_match = re.search(r"(\+?\d[\d\s\-]{8,14}\d)", text)
                    phone_val = re.sub(r"[\s\-]", "", phone_match.group(1)) if phone_match else ""
                    await self._queue.put(
                        LiveServerEvent(
                            kind="tool_call",
                            tool_calls=[
                                LiveToolCall(
                                    call_id=self._next_call_id(),
                                    name="create_party",
                                    args={
                                        "name": new_party_name,
                                        "phone": phone_val,
                                        "language": self._language,
                                    },
                                )
                            ],
                        )
                    )
                    return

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
            await self._speak(localized_phrase(self._language, "ask_party"))
        elif self._pending_party_id and not self._pending_lines:
            await self._speak(
                localized_phrase(self._language, "ask_items", party=self._pending_party_name or "")
            )
        else:
            await self._speak(localized_phrase(self._language, "ask_help"))

    def _match_party_in_text(self, text: str, parties: list[Any]) -> Any:
        low_norm = text.lower()
        # 1. Exact/substring match across canonical name AND all native-script aliases (supports Tamil/Telugu suffixes like முருகனுக்கு)
        for p in parties:
            first_tok = p.name.split()[0].lower()
            if p.name.lower() in low_norm or re.search(rf"\b{re.escape(first_tok)}\b", low_norm):
                return resolve_party_candidates(
                    p.name if p.name.lower() in low_norm else first_tok, parties
                )
            for alias in p.aliases:
                al = alias.lower()
                if len(al) >= 2 and al in low_norm:
                    return resolve_party_candidates(alias, parties)
        # 2. Fallback: postposition extraction across Latin prepositions ("for Ramesh", "Ramesh ko")
        m = re.search(r"\b(?:for|to|from|ko|se|ka|ki|ke)\s+([a-zA-Z\u0900-\u0DFF\s]{2,30})", text, re.I)
        if m:
            candidate = self._clean_new_party_name(m.group(1), [])
            if candidate:
                return resolve_party_candidates(candidate, parties)
        m_pre = re.search(
            r"(?:^|\b(?:add|create|new|customer|party)\s+)([a-zA-Z\u0900-\u0DFF][a-zA-Z\u0900-\u0DFF\s]{1,25}?)\s+(?:ko|ke\s+naam|ka|ki)\b",
            text,
            re.I,
        )
        if m_pre:
            candidate = self._clean_new_party_name(m_pre.group(1), [])
            if candidate:
                return resolve_party_candidates(candidate, parties)
        return None

    @staticmethod
    def _clean_new_party_name(raw: str, items: list[Any]) -> str | None:
        cleaned = re.split(
            r"\b(?:udhaar|udhar|credit|cash|nakad|khata|account|paid|payment|jama|on|with|and|or)\b",
            raw.strip(),
            maxsplit=1,
            flags=re.I,
        )[0].strip(" ,.")
        words = [w for w in cleaned.split() if len(w) >= 2]
        if not words:
            return None
        joined = " ".join(words[:3])
        if joined.lower() in {
            "bande",
            "this",
            "last",
            "customer",
            "party",
            "new",
            "entry",
            "stock",
            "balance",
            "kilos",
            "kilo",
            "kg",
            "litre",
            "litres",
        }:
            return None
        item_tokens = {tok.lower() for it in items for tok in it.name.split() if len(tok) >= 3}
        if all(w.lower() in item_tokens for w in words):
            return None
        return " ".join(w.capitalize() if w.isascii() else w for w in words[:3])

    async def _staff_window_expired_msg(self, entry: Any, verb: str) -> str | None:
        actor = await self._runtime.repo.get_user(self._actor_user_id)
        undo_secs = self._runtime.settings.undo_window_seconds
        if actor is not None and actor.role.value != "owner":
            if datetime.now(UTC) > entry.created_at + timedelta(seconds=undo_secs):
                window_label = (
                    f"{undo_secs // 60}-minute"
                    if undo_secs >= 60 and undo_secs % 60 == 0
                    else f"{undo_secs}-second"
                )
                return (
                    f"The {window_label} staff {verb} window has passed. "
                    f"Please ask or switch to the Owner to {verb} saved entries."
                )
        return None

    async def _reverse_party_latest(self, party_id: str, party_name: str) -> None:
        entries = await self._runtime.repo.list_ledger_entries(self._shop_id, party_id=party_id, limit=15)
        active = [
            e for e in entries if e.txn_type != TransactionType.REVERSAL and e.reversed_by_entry_id is None
        ]
        if not active:
            if any(e.reversed_by_entry_id is not None for e in entries):
                await self._speak(localized_phrase(self._language, "already_cancelled", party=party_name))
            else:
                await self._speak(localized_phrase(self._language, "no_active_cancel", party=party_name))
            return
        blocked_msg = await self._staff_window_expired_msg(active[0], "cancel")
        if blocked_msg:
            await self._speak(blocked_msg)
            return
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="reverse_transaction",
                        args={"txn_id": active[0].entry_id, "reason": "User requested cancel/undo by voice"},
                    )
                ],
            )
        )

    async def _handle_cancel_saved_entry(self, normalized_text: str, parties: list[Any]) -> None:
        matched = self._match_party_in_text(normalized_text, parties)
        if matched is not None:
            if matched.ambiguous:
                self._awaiting_disambiguation = True
                self._disambig_mode = "cancel_saved"
                await self._queue.put(
                    LiveServerEvent(
                        kind="tool_call",
                        tool_calls=[
                            LiveToolCall(
                                call_id=self._next_call_id(),
                                name="resolve_party",
                                args={"query": matched.query},
                            )
                        ],
                    )
                )
                return
            if matched.resolved_party_id:
                await self._reverse_party_latest(matched.resolved_party_id, matched.candidates[0].name)
                return

        entries = await self._runtime.repo.list_ledger_entries(self._shop_id, limit=15)
        if self._last_committed_id:
            by_id = next((e for e in entries if e.entry_id == self._last_committed_id), None)
            if by_id:
                if by_id.reversed_by_entry_id is not None:
                    await self._speak(
                        localized_phrase(self._language, "already_cancelled", party=by_id.party_name)
                    )
                    return
                blocked_msg = await self._staff_window_expired_msg(by_id, "cancel")
                if blocked_msg:
                    await self._speak(blocked_msg)
                    return
                await self._queue.put(
                    LiveServerEvent(
                        kind="tool_call",
                        tool_calls=[
                            LiveToolCall(
                                call_id=self._next_call_id(),
                                name="reverse_transaction",
                                args={"txn_id": by_id.entry_id, "reason": "User requested undo by voice"},
                            )
                        ],
                    )
                )
                return

        active = [
            e for e in entries if e.txn_type != TransactionType.REVERSAL and e.reversed_by_entry_id is None
        ]
        if not active:
            await self._speak(localized_phrase(self._language, "no_saved_to_cancel"))
            return
        blocked_msg = await self._staff_window_expired_msg(active[0], "cancel")
        if blocked_msg:
            await self._speak(blocked_msg)
            return
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="reverse_transaction",
                        args={"txn_id": active[0].entry_id, "reason": "User requested undo by voice"},
                    )
                ],
            )
        )

    async def _handle_draft_correction(
        self, normalized_text: str, parties: list[Any], items: list[Any]
    ) -> bool:
        low = normalized_text.lower()
        cleaned = strip_wrong_old_clauses(normalized_text)

        if self._pending_replaces_entry_id is None:
            new_party = self._match_party_in_text(normalized_text, parties)
            if new_party is not None and new_party.resolved_party_id:
                self._pending_party_id = new_party.resolved_party_id
                self._pending_party_name = new_party.candidates[0].name

        if CASH_RE.search(normalized_text) and self._pending_txn_type != "payment_received":
            self._pending_txn_type = "cash_sale"
        elif CREDIT_RE.search(normalized_text) and self._pending_txn_type != "payment_received":
            self._pending_txn_type = "credit_sale"

        if self._pending_txn_type == "payment_received" and not self._pending_lines:
            amt = self._extract_target_number(cleaned)
            if amt and amt > 0 and self._pending_party_id:
                self._pending_payment_paise = int(round(amt * 100))
                await self._propose_payment(self._pending_payment_paise)
                return True

        if re.search(r"(?:\b(?:remove|hata|without)\b|(?:हटा|பண்ணு\s*வேண்டாம்|వద్దు|ಬೇಡ|बाद))", normalized_text, re.I):
            rem_q = re.sub(r"\b(remove|hata\s*do|hata|without|do|please)\b", " ", cleaned, flags=re.I).strip()
            rem_res = resolve_item_candidates(rem_q, items)
            if rem_res.resolved_sku:
                self._pending_lines = [
                    line for line in self._pending_lines if line["sku"] != rem_res.resolved_sku
                ]
                if self._pending_lines and self._pending_party_id:
                    await self._propose_current()
                else:
                    await self._speak(localized_phrase(self._language, "ask_items", party=self._pending_party_name or ""))
                return True

        updated = self._apply_line_modifications(
            cleaned_text=cleaned,
            raw_lower=low,
            current_lines=self._pending_lines,
            items=items,
        )
        if updated is not None:
            self._pending_lines = updated
            if self._pending_party_id:
                await self._propose_current()
                return True
        return False

    async def _handle_amend_saved_entry(
        self,
        normalized_text: str,
        parties: list[Any],
        items: list[Any],
        forced_party_id: str | None = None,
    ) -> bool:
        low = normalized_text.lower()
        target_party_id = forced_party_id

        if target_party_id is None:
            matched = self._match_party_in_text(normalized_text, parties)
            if matched is not None:
                if matched.ambiguous:
                    if any(c.party_id == self._last_active_party_id for c in matched.candidates):
                        target_party_id = self._last_active_party_id
                    else:
                        self._awaiting_disambiguation = True
                        self._disambig_mode = "amend_saved"
                        self._pending_raw_correction_text = normalized_text
                        await self._queue.put(
                            LiveServerEvent(
                                kind="tool_call",
                                tool_calls=[
                                    LiveToolCall(
                                        call_id=self._next_call_id(),
                                        name="resolve_party",
                                        args={"query": matched.query},
                                    )
                                ],
                            )
                        )
                        return True
                elif matched.resolved_party_id:
                    target_party_id = matched.resolved_party_id

        entries = await self._runtime.repo.list_ledger_entries(
            self._shop_id, party_id=target_party_id, limit=15
        )
        target_entry = None
        if target_party_id is None and self._last_committed_id:
            target_entry = next(
                (
                    e
                    for e in entries
                    if e.entry_id == self._last_committed_id
                    and e.txn_type != TransactionType.REVERSAL
                    and e.reversed_by_entry_id is None
                ),
                None,
            )
        if target_entry is None:
            target_entry = next(
                (
                    e
                    for e in entries
                    if e.txn_type != TransactionType.REVERSAL and e.reversed_by_entry_id is None
                ),
                None,
            )

        if target_entry is None:
            await self._speak(localized_phrase(self._language, "no_saved_to_amend"))
            return True

        blocked_msg = await self._staff_window_expired_msg(target_entry, "edit")
        if blocked_msg:
            await self._speak(blocked_msg)
            return True

        cleaned = strip_wrong_old_clauses(normalized_text)
        base_type = target_entry.txn_type.value
        if CASH_RE.search(normalized_text) and base_type != "payment_received":
            base_type = "cash_sale"
        elif CREDIT_RE.search(normalized_text) and base_type != "payment_received":
            base_type = "credit_sale"

        self._pending_party_id = target_entry.party_id
        self._pending_party_name = target_entry.party_name
        self._pending_txn_type = base_type
        self._pending_replaces_entry_id = target_entry.entry_id

        if base_type == "payment_received":
            amt = self._extract_target_number(cleaned)
            if amt and amt > 0:
                self._pending_lines = []
                await self._propose_payment(int(round(amt * 100)), replaces_entry_id=target_entry.entry_id)
                return True
            self._clear_draft()
            await self._speak(
                localized_phrase(self._language, "ask_items", party=target_entry.party_name)
            )
            return True

        existing_lines: list[dict[str, Any]] = [
            {
                "sku": ln.sku,
                "qty": float(ln.qty),
                **({"override_price_paise": ln.unit_price_paise} if ln.unit_price_paise else {}),
            }
            for ln in target_entry.lines
        ]
        items_by_sku = {i.sku: i for i in items}
        for line in existing_lines:
            cat = items_by_sku.get(line["sku"])
            if cat and line.get("override_price_paise") == cat.price_paise:
                line.pop("override_price_paise", None)

        updated = self._apply_line_modifications(
            cleaned_text=cleaned,
            raw_lower=low,
            current_lines=existing_lines,
            items=items,
        )
        if updated is not None:
            self._pending_lines = updated
            await self._propose_current()
            return True

        self._clear_draft()
        await self._speak(localized_phrase(self._language, "ask_items", party=target_entry.party_name))
        return True

    def _apply_line_modifications(
        self,
        *,
        cleaned_text: str,
        raw_lower: str,
        current_lines: list[dict[str, Any]],
        items: list[Any],
    ) -> list[dict[str, Any]] | None:
        working = [dict(line) for line in current_lines]
        rate_paise = self._extract_rate_paise(cleaned_text)
        extracted = self._extract_lines(cleaned_text, items)
        changed = False

        if extracted:
            new_by_sku = {line["sku"]: line for line in extracted}
            merged: list[dict[str, Any]] = []
            for old in working:
                if old["sku"] in new_by_sku:
                    nxt = dict(new_by_sku[old["sku"]])
                    if rate_paise:
                        nxt["override_price_paise"] = rate_paise
                    elif "override_price_paise" in old:
                        nxt["override_price_paise"] = old["override_price_paise"]
                    merged.append(nxt)
                else:
                    merged.append(old)
            for sku, line in new_by_sku.items():
                if all(m["sku"] != sku for m in merged):
                    nxt = dict(line)
                    if rate_paise:
                        nxt["override_price_paise"] = rate_paise
                    merged.append(nxt)
            working = merged
            changed = True

        if not changed:
            bare_qty = self._extract_target_number(cleaned_text)
            if bare_qty and bare_qty > 0 and rate_paise is None and working:
                if len(working) == 1:
                    working[0]["qty"] = bare_qty
                    changed = True
                else:
                    unit_match = re.search(
                        r"(?:\b(?:kilos?|kgs?|litres?|liters?|l)\b|किलो|लीटर|लिटर|கிலோ|லிட்டர்|కిలో|లీటర్|ಕೆಜಿ|ಲೀಟರ್|কেজি|লিটার)",
                        cleaned_text,
                        re.I,
                    )
                    if unit_match:
                        u = unit_match.group(0).lower()
                        want_litre = u.startswith("l") or any(
                            tok in u for tok in ("लीटर", "लिटर", "லிட்டர்", "లీటర్", "ಲೀಟರ್", "লিটার")
                        )
                        items_by_sku = {i.sku: i for i in items}
                        matching_idx = [
                            idx
                            for idx, ln in enumerate(working)
                            if items_by_sku.get(ln["sku"])
                            and (("litre" in items_by_sku[ln["sku"]].unit.lower()) == want_litre)
                        ]
                        if len(matching_idx) == 1:
                            working[matching_idx[0]]["qty"] = bare_qty
                            changed = True

        if rate_paise and working:
            if not extracted and len(working) == 1:
                working[0]["override_price_paise"] = rate_paise
                changed = True
            elif not extracted:
                for it in items:
                    tok = it.name.split()[0].lower()
                    if any(cand.lower() in raw_lower for cand in [it.name, *it.aliases]) or re.search(
                        rf"\b{re.escape(tok)}\b", raw_lower
                    ):
                        for ln in working:
                            if ln["sku"] == it.sku:
                                ln["override_price_paise"] = rate_paise
                                changed = True

        return working if changed else None

    def _extract_rate_paise(self, text: str) -> int | None:
        m = re.search(
            r"(?:rate|price|bhav|रेट|भाव|விலை|రేటు|ಬೆಲೆ|দাম|@)\s*(?:of|is|at|rs\.?|inr|₹)?\s*(\d+(?:\.\d+)?)|"
            r"(?:₹|rs\.?)\s*(\d+(?:\.\d+)?)\s*(?:per\s*(?:kg|kilo|litre|liter|l|bag|packet)|ka\s*rate|ke\s*hisab)",
            text,
            re.I,
        )
        if not m:
            return None
        raw = m.group(1) or m.group(2)
        if not raw:
            return None
        val = float(raw)
        return int(round(val * 100)) if val > 0 else None

    def _extract_target_number(self, text: str) -> float | None:
        m = re.search(
            r"(?:make\s+it|change\s+(?:it\s+)?to|update\s+to|set\s+to|\bto)\s*(\d+(?:\.\d+)?)|"
            r"(\d+(?:\.\d+)?)\s*(?:kilos?|kgs?|litres?|liters?|l|rupees|rs|किलो|लीटर|லிட்டர்|లీటర్|ಲೀಟರ್|লিটার)?\s*(?:kar\s*do|kardo|karo|hona\s+tha|करो|மாத்து|మార్చు|ಮಾಡು|করো)",
            text,
            re.I,
        )
        if m:
            raw = m.group(1) or m.group(2)
            if raw:
                return float(raw)
        all_nums = re.findall(r"\d+(?:\.\d+)?", text)
        return float(all_nums[-1]) if all_nums else None

    def _extract_lines(self, text: str, items: list[Any]) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        seen_skus: set[str] = set()
        non_item_words = {
            "to",
            "for",
            "of",
            "the",
            "in",
            "on",
            "at",
            "by",
            "from",
            "with",
            "it",
            "is",
            "make",
            "change",
            "set",
            "update",
            "rupees",
            "rs",
            "inr",
            "rate",
            "price",
            "kg",
            "kgs",
            "kilo",
            "litre",
            "liter",
            "par",
            "ko",
            "se",
            "ka",
            "ki",
            "ke",
        }

        for m in LINE_PATTERN_QTY_FIRST.finditer(text):
            qty_val = float(m.group(1))
            unit_hint = m.group(2)
            item_phrase = m.group(3).strip()
            min_len = 2 if not item_phrase.isascii() else 3
            if not item_phrase or item_phrase.lower() in non_item_words or len(item_phrase) < min_len:
                continue
            res = resolve_item_candidates(item_phrase, items, unit_hint=unit_hint)
            if res.resolved_sku and res.resolved_sku not in seen_skus:
                seen_skus.add(res.resolved_sku)
                found.append({"sku": res.resolved_sku, "qty": qty_val})

        if not found:
            for m in LINE_PATTERN_ITEM_FIRST.finditer(text):
                item_phrase = m.group(1).strip()
                min_len = 2 if not item_phrase.isascii() else 3
                if not item_phrase or item_phrase.lower() in non_item_words or len(item_phrase) < min_len:
                    continue
                qty_val = float(m.group(2))
                unit_hint = m.group(3)
                res = resolve_item_candidates(item_phrase, items, unit_hint=unit_hint)
                if res.resolved_sku and res.resolved_sku not in seen_skus:
                    seen_skus.add(res.resolved_sku)
                    found.append({"sku": res.resolved_sku, "qty": qty_val})

        return found

    async def _propose_payment(
        self, amount_paise: int, replaces_entry_id: str | None = None
    ) -> None:
        assert self._pending_party_id is not None
        self._pending_payment_paise = amount_paise
        args: dict[str, Any] = {
            "party_id": self._pending_party_id,
            "lines": [],
            "type": "payment_received",
            "payment_amount_paise": amount_paise,
            "language": self._language,
        }
        if replaces_entry_id:
            args["replaces_entry_id"] = replaces_entry_id
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="propose_transaction",
                        args=args,
                    )
                ],
            )
        )

    async def _propose_current(self) -> None:
        assert self._pending_party_id is not None
        args: dict[str, Any] = {
            "party_id": self._pending_party_id,
            "lines": self._pending_lines,
            "type": self._pending_txn_type,
            "language": self._language,
        }
        if self._pending_replaces_entry_id:
            args["replaces_entry_id"] = self._pending_replaces_entry_id
        await self._queue.put(
            LiveServerEvent(
                kind="tool_call",
                tool_calls=[
                    LiveToolCall(
                        call_id=self._next_call_id(),
                        name="propose_transaction",
                        args=args,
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
                if name == "propose_transaction":
                    self._clear_draft()
                await self._speak(str(payload["error"]))
                continue

            if name == "resolve_party" and payload.get("ambiguous"):
                names = [c["name"] for c in payload.get("candidates", [])[:2]]
                await self._speak(f"I found {' and '.join(names)}. Which one?")
            elif name == "create_party":
                self._pending_party_id = payload.get("party_id")
                self._pending_party_name = payload.get("name")
                self._last_active_party_id = self._pending_party_id
                if self._pending_txn_type == "payment_received" and self._pending_payment_paise > 0:
                    await self._propose_payment(self._pending_payment_paise)
                elif self._pending_lines:
                    await self._propose_current()
                else:
                    await self._speak(
                        localized_phrase(
                            self._language, "ask_items", party=str(self._pending_party_name or "")
                        )
                    )
            elif name == "propose_transaction":
                policy_status = str(payload.get("policy_status", ""))
                if policy_status in {"blocked_out_of_stock", "blocked_duplicate", "invalid"}:
                    self._pending_proposal_id = None
                    await self._speak(str(payload.get("policy_reason", "Cannot process this entry.")))
                    continue

                self._pending_proposal_id = payload.get("proposal_id")
                self._pending_requires_approval = bool(payload.get("requires_owner_approval"))
                self._pending_policy_reason = str(payload.get("policy_reason", ""))
                readback = str(payload.get("readback_text", ""))
                prefix = (
                    localized_phrase(self._language, "updating_prefix")
                    if payload.get("replaces_entry_id")
                    else ""
                )
                if self._pending_requires_approval:
                    await self._speak(
                        f"{prefix}{readback} Note: This is over the credit limit, so I've sent it to the owner for approval. You can keep serving other customers."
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
                    await self._speak(f"{prefix}{readback}")
            elif name == "commit_transaction":
                self._last_committed_id = payload.get("entry_id")
                if self._pending_party_id:
                    self._last_active_party_id = self._pending_party_id
                replaced = self._pending_replaces_entry_id is not None
                self._clear_draft()
                wa_status = payload.get("whatsapp_status")
                party_name = str(payload.get("party_name", ""))
                inv = str(payload.get("invoice_number", ""))
                if wa_status != "delivered":
                    action_word = "updated" if replaced else "saved"
                    await self._speak(
                        f"Entry {action_word} for {party_name}. Invoice {inv} generated."
                    )
                else:
                    key = "entry_updated" if replaced else "entry_saved"
                    await self._speak(
                        localized_phrase(
                            self._language,
                            key,
                            party=party_name,
                            inv=inv,
                        )
                    )
            elif name == "reverse_transaction":
                if self._last_committed_id == payload.get("original_entry_id"):
                    self._last_committed_id = None
                self._clear_draft()
                await self._speak(
                    localized_phrase(
                        self._language,
                        "entry_reversed",
                        party=str(payload.get("party_name", "")),
                        balance=str(payload.get("balance_after_display", "")),
                    )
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
