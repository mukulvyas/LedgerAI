"""Gemini Live API session manager, MCP tool bridge, and FakeLiveTransport for tests."""
import asyncio
import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable, Coroutine
from pathlib import Path
from typing import Any

from mcp import Client
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, Field

from ledgerai.config import Settings
from ledgerai.domain.models import SessionEvent
from ledgerai.gateway.confirmation_gate import ConfirmationGate
from ledgerai.gateway.latency import TurnLatencyTracker
from ledgerai.guardrails.injection import sanitize_untrusted_text
from ledgerai.guardrails.sanity import is_low_confidence_audio, verify_readback_numbers
from ledgerai.observability.logging import get_logger
from ledgerai.services.tool_runtime import LedgerToolRuntime

logger = get_logger("ledgerai.gateway")

# Fields injected server-side into MCP tool calls so the model can never spoof shop/user/tokens.
_SERVER_INJECTED_FIELDS = {"shop_id", "actor_user_id", "session_id", "confirm_token"}


class LiveToolCall(BaseModel):
    call_id: str
    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class LiveServerEvent(BaseModel):
    kind: str  # "audio" | "input_transcript" | "output_transcript" | "tool_call" | "interrupted" | "turn_complete" | "usage"
    audio_pcm: bytes | None = None
    text: str = ""
    is_final: bool = True
    tool_calls: list[LiveToolCall] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


def load_voice_system_prompt(settings: Settings, *, user_language: str = "en") -> str:
    """Load `prompts/voice_agent.system.md` from disk and append profile language hint."""
    path: Path = settings.prompts_dir / "voice_agent.system.md"
    base = path.read_text(encoding="utf-8") if path.is_file() else "You are LedgerAI."
    return (
        f"{base.strip()}\n\n"
        f"SESSION CONTEXT\n"
        f"- User profile default language: {user_language}\n"
        f"- Always start in {user_language} and only switch if the user speaks another language first.\n"
    )


def _strip_server_fields_from_schema(schema: dict[str, Any]) -> dict[str, Any]:
    props = {
        k: v
        for k, v in dict(schema.get("properties", {})).items()
        if k not in _SERVER_INJECTED_FIELDS
    }
    required = [
        r for r in list(schema.get("required", [])) if r not in _SERVER_INJECTED_FIELDS
    ]
    cleaned: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        cleaned["required"] = required
    if "$defs" in schema:
        cleaned["$defs"] = schema["$defs"]
    return cleaned


class LiveModelTransport(ABC):
    """Bidirectional live audio/tool transport (real Gemini Live or FakeLiveTransport)."""

    @abstractmethod
    async def connect(
        self,
        *,
        system_prompt: str,
        mcp_tools: list[Any],
    ) -> None: ...

    @abstractmethod
    async def send_audio(self, pcm16_16khz: bytes) -> None: ...

    @abstractmethod
    async def send_text(self, text: str) -> None: ...

    @abstractmethod
    async def send_tool_responses(self, responses: list[dict[str, Any]]) -> None: ...

    @abstractmethod
    def receive_events(self) -> AsyncIterator[LiveServerEvent]: ...

    @abstractmethod
    async def close(self) -> None: ...


class GeminiLiveTransport(LiveModelTransport):
    """Live bidirectional audio session using the official `google-genai` SDK."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ctx: Any = None
        self._session: Any = None

    def _resolve_live_target(self) -> tuple[bool, str, str]:
        """Return `(use_vertexai, location, live_model)` mapped cleanly for AI Studio vs Vertex AI."""
        use_vertexai = not bool(self._settings.gemini_api_key) and bool(self._settings.google_cloud_project)
        location = self._settings.google_cloud_location or "us-central1"
        model = self._settings.gemini_live_model
        if use_vertexai:
            if location == "asia-south1":
                location = "us-central1"
            if model == "gemini-2.5-flash-native-audio-preview-12-2025":
                model = "gemini-live-2.5-flash-native-audio"
        return use_vertexai, location, model

    async def connect(self, *, system_prompt: str, mcp_tools: list[Any]) -> None:
        from google import genai
        from google.genai import types

        use_vertexai, location, live_model = self._resolve_live_target()
        if self._settings.gemini_api_key:
            client = genai.Client(
                api_key=self._settings.gemini_api_key,
                http_options={"api_version": "v1beta"},
            )
        elif use_vertexai:
            client = genai.Client(
                vertexai=True,
                project=self._settings.google_cloud_project,
                location=location,
            )
        else:
            raise RuntimeError(
                "Gemini Live requires GEMINI_API_KEY or GOOGLE_CLOUD_PROJECT credentials"
            )

        declarations = []
        for tool in mcp_tools:
            raw_schema = getattr(tool, "inputSchema", None) or getattr(tool, "input_schema", None) or {}
            schema = _strip_server_fields_from_schema(raw_schema)
            declarations.append(
                types.FunctionDeclaration(
                    name=tool.name,
                    description=tool.description or "",
                    parameters_json_schema=schema,
                )
            )

        vad = types.AutomaticActivityDetection(
            disabled=False,
            start_of_speech_sensitivity=self._settings.live_start_of_speech_sensitivity,
            end_of_speech_sensitivity=self._settings.live_end_of_speech_sensitivity,
            prefix_padding_ms=self._settings.live_prefix_padding_ms,
            silence_duration_ms=self._settings.live_silence_duration_ms,
        )
        config_kwargs: dict[str, Any] = {
            "response_modalities": [types.Modality.AUDIO],
            "speech_config": types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=self._settings.gemini_voice_name
                    )
                )
            ),
            "input_audio_transcription": types.AudioTranscriptionConfig(),
            "output_audio_transcription": types.AudioTranscriptionConfig(),
            "realtime_input_config": types.RealtimeInputConfig(automatic_activity_detection=vad),
            "system_instruction": types.Content(parts=[types.Part.from_text(text=system_prompt)]),
            "tools": [types.Tool(function_declarations=declarations)] if declarations else None,
        }
        if self._settings.live_enable_session_resumption:
            config_kwargs["session_resumption"] = types.SessionResumptionConfig()
        if self._settings.live_enable_context_compression:
            config_kwargs["context_window_compression"] = types.ContextWindowCompressionConfig(
                sliding_window=types.SlidingWindow()
            )

        config = types.LiveConnectConfig(**config_kwargs)
        self._ctx = client.aio.live.connect(model=live_model, config=config)
        self._session = await self._ctx.__aenter__()

    async def send_audio(self, pcm16_16khz: bytes) -> None:
        from google.genai import types

        if self._session is None:
            return
        await self._session.send_realtime_input(
            audio=types.Blob(data=pcm16_16khz, mime_type="audio/pcm;rate=16000")
        )

    async def send_text(self, text: str) -> None:
        if self._session is None:
            return
        await self._session.send_realtime_input(text=text)

    async def send_tool_responses(self, responses: list[dict[str, Any]]) -> None:
        from google.genai import types

        if self._session is None:
            return
        fn_responses = [
            types.FunctionResponse(id=r["id"], name=r["name"], response=r["response"])
            for r in responses
        ]
        await self._session.send_tool_response(function_responses=fn_responses)

    async def receive_events(self) -> AsyncIterator[LiveServerEvent]:
        while self._session is not None:
            async for msg in self._session.receive():
                usage = getattr(msg, "usage_metadata", None)
                if usage is not None:
                    yield LiveServerEvent(
                        kind="usage",
                        input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
                        output_tokens=int(getattr(usage, "response_token_count", 0) or 0),
                    )

                tool_call = getattr(msg, "tool_call", None)
                if tool_call and getattr(tool_call, "function_calls", None):
                    calls = [
                        LiveToolCall(
                            call_id=str(fc.id or ""),
                            name=str(fc.name),
                            args=dict(fc.args or {}),
                        )
                        for fc in tool_call.function_calls
                    ]
                    yield LiveServerEvent(kind="tool_call", tool_calls=calls)

                sc = getattr(msg, "server_content", None)
                if sc is None:
                    continue
                if getattr(sc, "interrupted", False):
                    yield LiveServerEvent(kind="interrupted")

                in_tx = getattr(sc, "input_transcription", None)
                if in_tx and getattr(in_tx, "text", None):
                    yield LiveServerEvent(
                        kind="input_transcript",
                        text=str(in_tx.text),
                        is_final=bool(getattr(in_tx, "finished", True)),
                    )

                out_tx = getattr(sc, "output_transcription", None)
                if out_tx and getattr(out_tx, "text", None):
                    yield LiveServerEvent(
                        kind="output_transcript",
                        text=str(out_tx.text),
                        is_final=bool(getattr(out_tx, "finished", True)),
                    )

                model_turn = getattr(sc, "model_turn", None)
                if model_turn and getattr(model_turn, "parts", None):
                    for part in model_turn.parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            yield LiveServerEvent(kind="audio", audio_pcm=bytes(inline.data))

                if getattr(sc, "turn_complete", False):
                    yield LiveServerEvent(kind="turn_complete")

    async def close(self) -> None:
        if self._ctx is not None:
            await self._ctx.__aexit__(None, None, None)
            self._ctx = None
            self._session = None


class FakeLiveTransport(LiveModelTransport):
    """Deterministic in-process Live transport for integration tests, CI, and offline demos."""

    def __init__(self) -> None:
        self.queue: asyncio.Queue[LiveServerEvent | None] = asyncio.Queue()
        self.sent_audio_chunks: list[bytes] = []
        self.sent_texts: list[str] = []
        self.tool_responses: list[dict[str, Any]] = []
        self.system_prompt: str = ""
        self.registered_tool_names: list[str] = []
        self.on_audio_hook: Callable[[bytes], Coroutine[Any, Any, None]] | None = None
        self.on_text_hook: Callable[[str], Coroutine[Any, Any, None]] | None = None
        self.on_tool_response_hook: (
            Callable[[list[dict[str, Any]]], Coroutine[Any, Any, None]] | None
        ) = None

    async def connect(self, *, system_prompt: str, mcp_tools: list[Any]) -> None:
        self.system_prompt = system_prompt
        self.registered_tool_names = [t.name for t in mcp_tools]

    async def send_audio(self, pcm16_16khz: bytes) -> None:
        self.sent_audio_chunks.append(pcm16_16khz)
        if self.on_audio_hook is not None:
            await self.on_audio_hook(pcm16_16khz)

    async def send_text(self, text: str) -> None:
        self.sent_texts.append(text)
        if self.on_text_hook is not None:
            await self.on_text_hook(text)

    async def send_tool_responses(self, responses: list[dict[str, Any]]) -> None:
        self.tool_responses.extend(responses)
        if self.on_tool_response_hook is not None:
            await self.on_tool_response_hook(responses)

    async def emit(self, event: LiveServerEvent) -> None:
        await self.queue.put(event)

    async def finish(self) -> None:
        await self.queue.put(None)

    async def receive_events(self) -> AsyncIterator[LiveServerEvent]:
        while True:
            item = await self.queue.get()
            if item is None:
                break
            yield item

    async def close(self) -> None:
        await self.finish()


class VoiceSessionCoordinator:
    """Bridges client audio/UI events <-> LiveModelTransport <-> MCP tools with guardrails."""

    def __init__(
        self,
        *,
        transport: LiveModelTransport,
        mcp_server: MCPServer,
        runtime: LedgerToolRuntime,
        shop_id: str,
        actor_user_id: str,
        session_id: str,
        language: str,
        settings: Settings,
        on_client_event: Callable[[dict[str, Any]], Coroutine[Any, Any, None]],
    ) -> None:
        self.transport = transport
        self.mcp_server = mcp_server
        self.runtime = runtime
        self.shop_id = shop_id
        self.actor_user_id = actor_user_id
        self.session_id = session_id
        self.language = language
        self.settings = settings
        self.on_client_event = on_client_event
        self.gate = ConfirmationGate(
            secret=settings.confirm_token_secret,
            shop_id=shop_id,
            session_id=session_id,
            ttl_seconds=settings.confirm_token_ttl_seconds,
        )
        self.latency = TurnLatencyTracker()
        self.active_proposal: dict[str, Any] | None = None
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self._mcp_ctx: Client | None = None
        self._mcp_client: Client | None = None
        self._recv_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._mcp_ctx = Client(self.mcp_server)
        self._mcp_client = await self._mcp_ctx.__aenter__()
        tools_res = await self._mcp_client.list_tools()
        prompt = load_voice_system_prompt(self.settings, user_language=self.language)
        await self.transport.connect(system_prompt=prompt, mcp_tools=tools_res.tools)
        self._recv_task = asyncio.create_task(self._pump_live_events())

    async def stop(self) -> None:
        if self._recv_task is not None:
            self._recv_task.cancel()
            try:
                await self._recv_task
            except asyncio.CancelledError:
                pass
        await self.transport.close()
        if self._mcp_ctx is not None:
            await self._mcp_ctx.__aexit__(None, None, None)
            self._mcp_ctx = None
            self._mcp_client = None

    async def handle_client_audio(self, pcm16_16khz: bytes) -> None:
        if self.latency.current is None:
            self.latency.mark_user_input()
        await self.transport.send_audio(pcm16_16khz)

    async def handle_client_text(self, text: str) -> None:
        self.latency.mark_user_input()
        safe = sanitize_untrusted_text(text, max_len=500)
        self.gate.evaluate_user_transcript(safe)
        await self.transport.send_text(safe)

    async def handle_ui_cancel(self) -> None:
        """Clear any pending un-saved proposal when user taps Cancel or cancels by voice."""
        self.active_proposal = None
        self.gate.active = None
        await self.on_client_event({"type": "proposal_cancelled"})

    async def handle_ui_confirm(self, proposal_id: str | None = None) -> dict[str, Any]:
        """Handle explicit UI 'Yes, save it' button tap with strict G4 owner approval."""
        assert self._mcp_client is not None
        target_id = proposal_id or (self.gate.active.proposal_id if self.gate.active else "")
        if self.active_proposal and self.active_proposal.get("requires_owner_approval"):
            actor = await self.runtime.repo.get_user(self.actor_user_id)
            if actor is None or actor.role.value != "owner":
                apr_res = await self._mcp_client.call_tool(
                    "request_owner_approval",
                    {
                        "proposal_id": target_id,
                        "reason": str(
                            self.active_proposal.get("policy_reason") or "Credit limit exceeded"
                        ),
                        "shop_id": self.shop_id,
                        "actor_user_id": self.actor_user_id,
                        "session_id": self.session_id,
                    },
                )
                apr_data = apr_res.structured_content or {}
                if apr_res.is_error:
                    err_text = apr_res.content[0].text if apr_res.content else "Approval request failed"  # type: ignore[union-attr]
                    await self.on_client_event({"type": "error", "message": err_text})
                    return {"error": err_text}
                await self.on_client_event({"type": "waiting_approval", "approval": apr_data})
                await self._emit_timeline()
                return dict(apr_data)

            # Owner in-session confirmation: create and owner-decide ApprovalRecord before commit
            existing_apr = await self.runtime.repo.get_approval_by_proposal(self.shop_id, target_id)
            if existing_apr is None:
                apr_res = await self.runtime.request_owner_approval(
                    proposal_id=target_id,
                    reason=str(self.active_proposal.get("policy_reason") or "Credit limit exceeded"),
                    shop_id=self.shop_id,
                    actor_user_id=self.actor_user_id,
                    session_id=self.session_id,
                )
                apr_id = apr_res.approval_id
            else:
                apr_id = existing_apr.approval_id
            await self.runtime.process_owner_approval_decision(
                shop_id=self.shop_id,
                approval_id=apr_id,
                actor_user_id=self.actor_user_id,
                approve=True,
                via="in_app_voice",
                session_id=self.session_id,
            )

        token = self.gate.confirm_via_ui_tap(proposal_id=proposal_id)
        res = await self._mcp_client.call_tool(
            "commit_transaction",
            {
                "proposal_id": target_id,
                "confirm_token": token,
                "shop_id": self.shop_id,
                "actor_user_id": self.actor_user_id,
                "session_id": self.session_id,
            },
        )
        data = res.structured_content or {}
        if res.is_error:
            err_text = res.content[0].text if res.content else "Commit failed"  # type: ignore[union-attr]
            await self.on_client_event({"type": "error", "message": err_text})
            return {"error": err_text}

        await self.on_client_event({"type": "committed", "data": data})
        await self._emit_timeline()
        return dict(data)

    async def _emit_timeline(self) -> None:
        events: list[SessionEvent] = await self.runtime.get_workflow_timeline(
            session_id=self.session_id,
            shop_id=self.shop_id,
            actor_user_id=self.actor_user_id,
        )
        await self.on_client_event(
            {
                "type": "timeline",
                "events": [e.model_dump(mode="json") for e in events],
            }
        )

    async def _execute_tool_call(self, call: LiveToolCall) -> dict[str, Any]:
        assert self._mcp_client is not None
        t0 = time.monotonic()
        args = dict(call.args)
        # Always enforce authenticated tenancy & actor on the server side
        args["shop_id"] = self.shop_id
        args["actor_user_id"] = self.actor_user_id
        args["session_id"] = self.session_id
        if call.name == "propose_transaction" and not args.get("language"):
            args["language"] = self.language

        if call.name == "commit_transaction":
            proposal_id = str(args.get("proposal_id", ""))
            try:
                args["confirm_token"] = self.gate.get_token_for_commit(proposal_id)
            except PermissionError as exc:
                return {
                    "id": call.call_id,
                    "name": call.name,
                    "response": {"error": str(exc), "blocked_by": "confirmation_gate"},
                }

        res = await self._mcp_client.call_tool(call.name, args)
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        self.latency.record_tool(call.name, elapsed_ms)

        if res.is_error:
            err_msg = res.content[0].text if res.content else "Tool error"  # type: ignore[union-attr]
            await self.on_client_event(
                {"type": "tool_error", "tool": call.name, "error": err_msg}
            )
            return {"id": call.call_id, "name": call.name, "response": {"error": err_msg}}

        payload = dict(res.structured_content or {})

        if call.name == "propose_transaction":
            self.active_proposal = payload
            self.gate.register_proposal(
                proposal_id=str(payload["proposal_id"]),
                payload_hash=str(payload["payload_hash"]),
                readback_text=str(payload["readback_text"]),
            )
            await self.on_client_event({"type": "proposal", "proposal": payload})
        elif call.name == "resolve_party" and payload.get("ambiguous"):
            await self.on_client_event(
                {"type": "disambiguation", "candidates": payload.get("candidates", [])}
            )
        elif call.name == "request_owner_approval":
            await self.on_client_event({"type": "waiting_approval", "approval": payload})
        elif call.name == "commit_transaction":
            await self.on_client_event({"type": "committed", "data": payload})
        elif call.name == "reverse_transaction":
            await self.on_client_event({"type": "reversed", "data": payload})

        await self._emit_timeline()
        return {"id": call.call_id, "name": call.name, "response": payload}

    async def _pump_live_events(self) -> None:
        async for ev in self.transport.receive_events():
            if ev.kind == "usage":
                self.total_input_tokens += ev.input_tokens
                self.total_output_tokens += ev.output_tokens
            elif ev.kind == "interrupted":
                self.latency.mark_user_input()
                await self.on_client_event({"type": "interrupted"})
            elif ev.kind == "audio" and ev.audio_pcm:
                ttfa = self.latency.mark_first_audio()
                if ttfa is not None:
                    await self.on_client_event({"type": "latency", "ttfa_ms": ttfa})
                    await self.runtime.repo.append_session_event(
                        SessionEvent(
                            shop_id=self.shop_id,
                            session_id=self.session_id,
                            step_type="voice_latency",
                            title="Agent responded",
                            detail=f"Time to first audio: {ttfa} ms",
                            latency_ms=ttfa,
                        )
                    )
                await self.on_client_event({"type": "audio", "pcm": ev.audio_pcm})
            elif ev.kind == "input_transcript":
                if is_low_confidence_audio(ev.text):
                    await self.on_client_event(
                        {
                            "type": "low_confidence",
                            "message": "I couldn't hear that clearly. Could you say it again?",
                        }
                    )
                if ev.is_final:
                    self.gate.evaluate_user_transcript(ev.text)
                await self.on_client_event(
                    {"type": "input_transcript", "text": ev.text, "is_final": ev.is_final}
                )
            elif ev.kind == "output_transcript":
                if self.gate.active is not None:
                    self.gate.mark_readback_spoken()
                    # G3: Verify spoken read-back numbers match active proposal when applicable
                    if self.active_proposal is not None:
                        prop_obj = await self.runtime.repo.get_proposal(
                            self.shop_id, str(self.active_proposal["proposal_id"])
                        )
                        if prop_obj is not None and any(ch.isdigit() for ch in ev.text):
                            ok, missing = verify_readback_numbers(ev.text, prop_obj)
                            if not ok:
                                logger.warning(
                                    "readback_number_mismatch",
                                    proposal_id=prop_obj.proposal_id,
                                    missing=missing,
                                )
                                await self.on_client_event(
                                    {
                                        "type": "readback_mismatch",
                                        "missing_numbers": missing,
                                    }
                                )
                await self.on_client_event(
                    {"type": "output_transcript", "text": ev.text, "is_final": ev.is_final}
                )
            elif ev.kind == "proposal_cancelled":
                self.active_proposal = None
                self.gate.active = None
                await self.on_client_event({"type": "proposal_cancelled"})
            elif ev.kind == "tool_call":
                responses = []
                for call in ev.tool_calls:
                    responses.append(await self._execute_tool_call(call))
                await self.transport.send_tool_responses(responses)
            elif ev.kind == "turn_complete":
                metrics = self.latency.mark_turn_complete()
                await self.on_client_event(
                    {
                        "type": "turn_complete",
                        "ttfa_ms": metrics.ttfa_ms if metrics else None,
                        "total_ms": metrics.total_ms if metrics else None,
                        "tool_latencies_ms": metrics.tool_latencies_ms if metrics else {},
                    }
                )
