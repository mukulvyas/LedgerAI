import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Pcm24Player } from "../audio/player";
import { Pcm16Recorder } from "../audio/recorder";
import { VoiceWsClient, VoiceWsEvent } from "../audio/wsClient";
import { DEFAULT_LANGUAGE } from "../config/brand";
import { getDict, TranslationDict } from "../i18n";
import {
  ApiShop,
  ApiUser,
  ApprovalItem,
  ItemRecord,
  LedgerEntryRecord,
  PartyRecord,
  PurchaseOrderItem,
  SessionEventItem,
  apiFetch,
  buildWsUrl,
} from "./api";

export interface ProposalView {
  proposal_id: string;
  party_id: string;
  party_name: string;
  txn_type: string;
  total_paise: number;
  total_display: string;
  previous_outstanding_paise: number;
  projected_outstanding_paise: number;
  credit_limit_paise: number;
  over_limit_paise: number;
  policy_status: string;
  policy_reason: string;
  readback_text: string;
  requires_owner_approval: boolean;
  replaces_entry_id?: string | null;
}

export interface CommittedView {
  entry_id: string;
  proposal_id: string;
  party_id: string;
  party_name: string;
  total_paise: number;
  total_display: string;
  balance_after_paise: number;
  balance_after_display: string;
  invoice_id?: string | null;
  invoice_number?: string | null;
  whatsapp_status?: string | null;
}

interface SpeechRecInstance {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

interface AppContextValue {
  token: string;
  setToken: (tok: string) => void;
  user: ApiUser | null;
  shop: ApiShop | null;
  language: string;
  setLanguage: (lang: string) => Promise<void>;
  dict: TranslationDict;
  isOffline: boolean;
  apiError: string | null;
  parties: PartyRecord[];
  items: ItemRecord[];
  entries: LedgerEntryRecord[];
  approvals: ApprovalItem[];
  poDrafts: PurchaseOrderItem[];
  todaysCreditPaise: number;
  lowStockCount: number;
  pendingApprovalsCount: number;
  pendingStockApprovalsCount: number;
  totalNotificationsCount: number;
  refreshDashboard: (overrideToken?: string) => Promise<void>;

  // Live voice state
  isListening: boolean;
  voiceMode: "connecting" | "gemini_live" | "local_voice" | "disconnected";
  wsError: string | null;
  liveTranscript: string;
  agentTranscript: string;
  lastLatencyMs: number | null;
  latencyHistory: Array<{
    ttfa_ms?: number | null;
    total_ms?: number | null;
    tool_latencies_ms?: Record<string, number>;
  }>;
  activeProposal: ProposalView | null;
  setActiveProposal: (p: ProposalView | null) => void;
  disambiguationCandidates: Array<{ party_id: string; name: string; outstanding_paise: number }>;
  waitingApproval: ApprovalItem | null;
  lastCommitted: CommittedView | null;
  timelineEvents: SessionEventItem[];
  activeSessionId: string;
  lowConfidenceMsg: string | null;

  startVoiceSession: () => Promise<void>;
  stopVoiceSession: () => Promise<void>;
  sendVoiceText: (text: string) => void;
  confirmActiveProposal: () => void;
  cancelActiveProposal: () => void;
  selectDisambiguatedParty: (partyId: string, name: string) => void;
  clearVoiceResult: () => void;
  devModeOpen: boolean;
  setDevModeOpen: (v: boolean) => void;
  demoModeOpen: boolean;
  setDemoModeOpen: (v: boolean) => void;
  voiceSheetOpen: boolean;
  setVoiceSheetOpen: (v: boolean) => void;
  runScriptedDemo: (flow: string) => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

const SPEECH_LANG_MAP: Record<string, string> = {
  en: "en-IN",
  hi: "hi-IN",
  hinglish: "hi-IN",
  ta: "ta-IN",
  tanglish: "ta-IN",
  te: "te-IN",
  kn: "kn-IN",
  mr: "mr-IN",
  bn: "bn-IN",
};

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setTokenState] = useState<string>(
    () => localStorage.getItem("ledgerai_token") || ""
  );
  const [user, setUser] = useState<ApiUser | null>(null);
  const [shop, setShop] = useState<ApiShop | null>(null);
  const [language, setLanguageState] = useState<string>(
    () => localStorage.getItem("ledgerai_lang") || DEFAULT_LANGUAGE
  );
  const [isOffline, setIsOffline] = useState<boolean>(!navigator.onLine);
  const [apiError, setApiError] = useState<string | null>(null);
  const [parties, setParties] = useState<PartyRecord[]>([]);
  const [items, setItems] = useState<ItemRecord[]>([]);
  const [entries, setEntries] = useState<LedgerEntryRecord[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [poDrafts, setPoDrafts] = useState<PurchaseOrderItem[]>([]);
  const [todaysCreditPaise, setTodaysCreditPaise] = useState(0);
  const [lowStockCount, setLowStockCount] = useState(0);
  const [pendingApprovalsCount, setPendingApprovalsCount] = useState(0);
  const [pendingStockApprovalsCount, setPendingStockApprovalsCount] = useState(0);

  const [isListening, setIsListening] = useState(false);
  const [voiceMode, setVoiceMode] = useState<
    "connecting" | "gemini_live" | "local_voice" | "disconnected"
  >("disconnected");
  const [wsError, setWsError] = useState<string | null>(null);
  const [liveTranscript, setLiveTranscript] = useState("");
  const [agentTranscript, setAgentTranscript] = useState("");
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [latencyHistory, setLatencyHistory] = useState<
    Array<{
      ttfa_ms?: number | null;
      total_ms?: number | null;
      tool_latencies_ms?: Record<string, number>;
    }>
  >([]);
  const [activeProposal, setActiveProposal] = useState<ProposalView | null>(null);
  const [disambiguationCandidates, setDisambiguationCandidates] = useState<
    Array<{ party_id: string; name: string; outstanding_paise: number }>
  >([]);
  const [waitingApproval, setWaitingApproval] = useState<ApprovalItem | null>(null);
  const [lastCommitted, setLastCommitted] = useState<CommittedView | null>(null);
  const [timelineEvents, setTimelineEvents] = useState<SessionEventItem[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>("sess_live");
  const [lowConfidenceMsg, setLowConfidenceMsg] = useState<string | null>(null);
  const [devModeOpen, setDevModeOpen] = useState(false);
  const [demoModeOpen, setDemoModeOpen] = useState(false);
  const [voiceSheetOpen, setVoiceSheetOpen] = useState(false);

  const wsRef = useRef<VoiceWsClient | null>(null);
  const recorderRef = useRef<Pcm16Recorder | null>(null);
  const playerRef = useRef<Pcm24Player | null>(null);
  const speechRecRef = useRef<SpeechRecInstance | null>(null);
  const voiceModeRef = useRef<string>("disconnected");
  const isListeningRef = useRef<boolean>(false);
  const isSpeakingRef = useRef<boolean>(false);
  const hasUserSpokenRef = useRef<boolean>(false);

  const setToken = useCallback((tok: string) => {
    if (!tok) {
      localStorage.removeItem("ledgerai_token");
      setTokenState("");
      setUser(null);
      setShop(null);
      setParties([]);
      setItems([]);
      setEntries([]);
      setApprovals([]);
      setPoDrafts([]);
      return;
    }
    localStorage.setItem("ledgerai_token", tok);
    setTokenState(tok);
  }, []);

  useEffect(() => {
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  const refreshDashboard = useCallback(
    async (overrideToken?: string) => {
      const activeTok = overrideToken ?? token;
      if (!activeTok) {
        return;
      }
      try {
        const [meRes, partyRes, itemRes, ledgerRes, aprRes, poRes] = await Promise.all([
          apiFetch<{ user: ApiUser; shop: ApiShop }>("/api/me", activeTok),
          apiFetch<{ parties: PartyRecord[] }>("/api/parties", activeTok),
          apiFetch<{ items: ItemRecord[] }>("/api/items", activeTok),
          apiFetch<{
            entries: LedgerEntryRecord[];
            todays_credit_paise: number;
            low_stock_count: number;
            pending_approvals_count: number;
            pending_stock_approvals_count?: number;
          }>("/api/ledger", activeTok),
          apiFetch<{ approvals: ApprovalItem[] }>("/api/approvals", activeTok),
          apiFetch<{ purchase_orders: PurchaseOrderItem[] }>("/api/purchase-orders", activeTok),
        ]);
      setApiError(null);
      setUser(meRes.user);
      setShop(meRes.shop);
      setParties(partyRes.parties);
      setItems(itemRes.items);
      setEntries(ledgerRes.entries);
      setTodaysCreditPaise(ledgerRes.todays_credit_paise);
      setLowStockCount(ledgerRes.low_stock_count);
      setPendingApprovalsCount(ledgerRes.pending_approvals_count);
      const stockPend =
        ledgerRes.pending_stock_approvals_count ??
        poRes.purchase_orders.filter((p) => p.status === "draft_pending_owner_approval").length;
      setPendingStockApprovalsCount(stockPend);
      setApprovals(aprRes.approvals);
      setPoDrafts(poRes.purchase_orders);
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Unable to connect to backend API");
    }
  }, [token]);

  useEffect(() => {
    void refreshDashboard();
  }, [refreshDashboard]);

  const setLanguage = useCallback(
    async (lang: string) => {
      localStorage.setItem("ledgerai_lang", lang);
      setLanguageState(lang);
      try {
        await apiFetch("/api/me/language", token, {
          method: "PATCH",
          body: JSON.stringify({ language: lang }),
        });
      } catch {
        // ignore if offline
      }
    },
    [token]
  );

  const speakOutLocal = useCallback(
    (text: string) => {
      if (voiceModeRef.current !== "local_voice" || !text) return;
      // Do not speak the initial idle greeting aloud before user talks (prevents auto-talking & mic echo)
      if (!hasUserSpokenRef.current) return;
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = SPEECH_LANG_MAP[language] || "en-IN";
        isSpeakingRef.current = true;
        utter.onend = () => {
          setTimeout(() => {
            isSpeakingRef.current = false;
          }, 250);
        };
        utter.onerror = () => {
          isSpeakingRef.current = false;
        };
        window.speechSynthesis.speak(utter);
      }
    },
    [language]
  );

  const startSpeechRecognition = useCallback(
    (ws: VoiceWsClient | null) => {
      if (!ws || voiceModeRef.current === "gemini_live") return;
      const win = window as unknown as {
        SpeechRecognition?: new () => SpeechRecInstance;
        webkitSpeechRecognition?: new () => SpeechRecInstance;
      };
      const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (!SpeechRec) return;
      try {
        speechRecRef.current?.stop();
      } catch {
        // ignore
      }
      try {
        const rec = new SpeechRec();
        rec.lang = SPEECH_LANG_MAP[language] || "en-IN";
        rec.continuous = true;
        rec.interimResults = true;
        rec.onresult = (ev) => {
          if (isSpeakingRef.current || voiceModeRef.current === "gemini_live") return;
          const last = ev.results[ev.results.length - 1];
          const text = last?.[0]?.transcript?.trim() || "";
          if (!text) return;
          setLiveTranscript(text);
          if (last.isFinal) {
            hasUserSpokenRef.current = true;
            ws.sendJson({ type: "text", text });
          }
        };
        rec.onend = () => {
          if (isListeningRef.current && voiceModeRef.current === "local_voice") {
            try {
              rec.start();
            } catch {
              // ignore restart error if already active
            }
          }
        };
        rec.onerror = () => {
          // Non-fatal: user can still type or tap voice chips
        };
        rec.start();
        speechRecRef.current = rec;
      } catch {
        // Browser blocked SpeechRecognition
      }
    },
    [language]
  );

  const handleWsEvent = useCallback(
    (ev: VoiceWsEvent) => {
      switch (ev.type) {
        case "session_ready": {
          if (typeof ev.session_id === "string") setActiveSessionId(ev.session_id);
          const mode = ev.voice_mode === "gemini_live" ? "gemini_live" : "local_voice";
          voiceModeRef.current = mode;
          setVoiceMode(mode);
          setWsError(null);
          if (mode === "gemini_live") {
            // Gemini Live uses native 16 kHz audio streaming; stop duplicate browser SpeechRecognition
            try {
              speechRecRef.current?.stop();
            } catch {
              // ignore
            }
            speechRecRef.current = null;
          } else {
            startSpeechRecognition(wsRef.current);
          }
          break;
        }
        case "error":
          setWsError(String(ev.message || "Voice connection error"));
          break;
        case "interrupted":
          playerRef.current?.flush();
          if ("speechSynthesis" in window) window.speechSynthesis.cancel();
          break;
        case "latency":
          if (typeof ev.ttfa_ms === "number") setLastLatencyMs(ev.ttfa_ms);
          break;
        case "turn_complete":
          setLatencyHistory((prev) => [
            ...prev.slice(-9),
            {
              ttfa_ms: ev.ttfa_ms as number | null,
              total_ms: ev.total_ms as number | null,
              tool_latencies_ms: (ev.tool_latencies_ms as Record<string, number>) || {},
            },
          ]);
          break;
        case "input_transcript":
          setLowConfidenceMsg(null);
          setLiveTranscript(String(ev.text || ""));
          break;
        case "output_transcript": {
          const msg = String(ev.text || "");
          setAgentTranscript(msg);
          speakOutLocal(msg);
          break;
        }
        case "low_confidence":
          setLowConfidenceMsg(String(ev.message || "Please repeat clearly."));
          break;
        case "disambiguation":
          setLastCommitted(null);
          setActiveProposal(null);
          setDisambiguationCandidates(
            (ev.candidates as Array<{ party_id: string; name: string; outstanding_paise: number }>) || []
          );
          break;
        case "proposal":
          setLastCommitted(null);
          setDisambiguationCandidates([]);
          setActiveProposal(ev.proposal as ProposalView);
          break;
        case "proposal_cancelled":
          setActiveProposal(null);
          setDisambiguationCandidates([]);
          setWaitingApproval(null);
          break;
        case "waiting_approval":
          setWaitingApproval(ev.approval as ApprovalItem);
          void refreshDashboard();
          break;
        case "owner_decision":
          if (ev.committed) {
            setLastCommitted(ev.committed as CommittedView);
            setWaitingApproval(null);
            setActiveProposal(null);
          }
          void refreshDashboard();
          break;
        case "committed":
          setLastCommitted(ev.data as CommittedView);
          setActiveProposal(null);
          void refreshDashboard();
          break;
        case "reversed":
          setActiveProposal(null);
          setLastCommitted(null);
          setDisambiguationCandidates([]);
          void refreshDashboard();
          break;
        case "timeline":
          setTimelineEvents((ev.events as SessionEventItem[]) || []);
          break;
      }
    },
    [refreshDashboard, speakOutLocal, startSpeechRecognition]
  );

  const startVoiceSession = useCallback(async () => {
    setLowConfidenceMsg(null);
    setWsError(null);
    setLiveTranscript("");
    setAgentTranscript("");
    setActiveProposal(null);
    setDisambiguationCandidates([]);
    setWaitingApproval(null);
    setLastCommitted(null);
    hasUserSpokenRef.current = false;
    isSpeakingRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();

    const ws = new VoiceWsClient();
    const player = new Pcm24Player();
    const recorder = new Pcm16Recorder();
    wsRef.current = ws;
    playerRef.current = player;
    recorderRef.current = recorder;
    setVoiceMode("connecting");
    voiceModeRef.current = "connecting";

    ws.connect(buildWsUrl(token, language), {
      onAudio: (pcm) => {
        if (voiceModeRef.current === "gemini_live") {
          player.enqueue(pcm);
        }
      },
      onEvent: handleWsEvent,
      onClose: () => {
        isListeningRef.current = false;
        setIsListening(false);
        setVoiceMode("disconnected");
        voiceModeRef.current = "disconnected";
      },
      onError: () => {
        isListeningRef.current = false;
        setWsError("Could not connect to voice server on port 8000.");
        setVoiceMode("disconnected");
        voiceModeRef.current = "disconnected";
      },
    });
    isListeningRef.current = true;
    setIsListening(true);

    try {
      await recorder.start((pcm16) => ws.sendAudio(pcm16));
    } catch {
      // Mic permission denied or unavailable; text + SpeechRecognition fallback remain active
    }
  }, [handleWsEvent, language, token]);

  const stopVoiceSession = useCallback(async () => {
    isListeningRef.current = false;
    isSpeakingRef.current = false;
    hasUserSpokenRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    try {
      speechRecRef.current?.stop();
    } catch {
      // ignore
    }
    speechRecRef.current = null;
    await recorderRef.current?.stop();
    await playerRef.current?.close();
    wsRef.current?.close();
    setIsListening(false);
    setVoiceMode("disconnected");
    voiceModeRef.current = "disconnected";
  }, []);

  const sendVoiceText = useCallback((text: string) => {
    hasUserSpokenRef.current = true;
    isSpeakingRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    playerRef.current?.flush();
    setLiveTranscript(text);
    wsRef.current?.sendJson({ type: "text", text });
  }, []);

  const confirmActiveProposal = useCallback(() => {
    if (!activeProposal) return;
    isSpeakingRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    wsRef.current?.sendJson({ type: "ui_confirm", proposal_id: activeProposal.proposal_id });
  }, [activeProposal]);

  const cancelActiveProposal = useCallback(() => {
    isSpeakingRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    playerRef.current?.flush();
    setActiveProposal(null);
    setDisambiguationCandidates([]);
    setWaitingApproval(null);
    wsRef.current?.sendJson({ type: "ui_cancel" });
  }, []);

  const selectDisambiguatedParty = useCallback((partyId: string, name: string) => {
    setDisambiguationCandidates([]);
    wsRef.current?.sendJson({ type: "select_party", party_id: partyId, party_name: name });
  }, []);

  const clearVoiceResult = useCallback(() => {
    setActiveProposal(null);
    setWaitingApproval(null);
    setLastCommitted(null);
    hasUserSpokenRef.current = false;
    isSpeakingRef.current = false;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setDisambiguationCandidates([]);
  }, []);

  const runScriptedDemo = useCallback(
    async (flow: string) => {
      const nowIso = new Date().toISOString();
      if (flow === "english_interruption") {
        setLiveTranscript(
          "Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh."
        );
        setDisambiguationCandidates([
          { party_id: "party_ramesh_naidu", name: "Ramesh Naidu", outstanding_paise: 430000 },
          { party_id: "party_ramesh_traders", name: "Ramesh Traders", outstanding_paise: 800000 },
        ]);
        setLastLatencyMs(680);
        setAgentTranscript("I found two Rameshes: Ramesh Naidu and Ramesh Traders. Which one?");
      } else if (flow === "confirm_overlimit") {
        setDisambiguationCandidates([]);
        setLiveTranscript("Naidu. No, make it 3 litres of oil.");
        setLastLatencyMs(720);
        setAgentTranscript(
          "3 litres oil, total 1,120 rupees. This is over Ramesh's credit limit, so I've sent it to the owner for approval."
        );
        setActiveProposal({
          proposal_id: "prop_demo_overlimit",
          party_id: "party_ramesh_naidu",
          party_name: "Ramesh Naidu",
          txn_type: "credit_sale",
          total_paise: 112000,
          total_display: "₹1,120",
          previous_outstanding_paise: 430000,
          projected_outstanding_paise: 542000,
          credit_limit_paise: 500000,
          over_limit_paise: 42000,
          policy_status: "needs_owner_approval",
          policy_reason: "Credit limit exceeded by ₹420.",
          readback_text:
            "Ramesh Naidu, 10 kg Sona Masoori Rice, 3 litre Sunflower Oil, 1,120 rupees on credit. Shall I save it?",
          requires_owner_approval: true,
        });
        setTimelineEvents([
          {
            event_id: "e1",
            session_id: "demo",
            step_type: "resolve_party",
            title: "Matched customer",
            detail: "Disambiguated Ramesh -> Ramesh Naidu",
            actor: "agent",
            human_approved: false,
            latency_ms: 680,
            created_at: nowIso,
          },
          {
            event_id: "e2",
            session_id: "demo",
            step_type: "propose_transaction",
            title: "Checked credit limit",
            detail: "Projected ₹5,420 exceeds ₹5,000 limit by ₹420",
            actor: "system",
            human_approved: false,
            created_at: nowIso,
          },
        ]);
      } else if (flow === "noisy_retry") {
        setLiveTranscript("[noisy audio]");
        setLowConfidenceMsg(getDict(language).listen.unclearHint);
      } else if (flow === "hinglish") {
        setLiveTranscript("Ramesh ko 10 kilo sona masoori chawal aur 2 litre tel udhaar likh do");
        setAgentTranscript("Ramesh Naidu, 10 kg rice, 2 litre oil, 940 rupaye udhaar. Likh doon?");
        setLastLatencyMs(740);
      } else if (flow === "tanglish") {
        setLiveTranscript("Murugan ku 5 kilo arisi kadan ezhudhu");
        setAgentTranscript("Murugan, 5 kg Sona Masoori Rice, 290 rubai kadan. Pathivu seyyalama?");
        setLastLatencyMs(790);
      }
      setDemoModeOpen(false);
    },
    [language]
  );

  const dict = getDict(language);

  return (
    <AppContext.Provider
      value={{
        token,
        setToken,
        user,
        shop,
        language,
        setLanguage,
        dict,
        isOffline,
        apiError,
        parties,
        items,
        entries,
        approvals,
        poDrafts,
        todaysCreditPaise,
        lowStockCount,
        pendingApprovalsCount,
        pendingStockApprovalsCount,
        totalNotificationsCount: pendingApprovalsCount + pendingStockApprovalsCount,
        refreshDashboard,
        isListening,
        voiceMode,
        wsError,
        liveTranscript,
        agentTranscript,
        lastLatencyMs,
        latencyHistory,
        activeProposal,
        setActiveProposal,
        disambiguationCandidates,
        waitingApproval,
        lastCommitted,
        timelineEvents,
        activeSessionId,
        lowConfidenceMsg,
        startVoiceSession,
        stopVoiceSession,
        sendVoiceText,
        confirmActiveProposal,
        cancelActiveProposal,
        selectDisambiguatedParty,
        clearVoiceResult,
        devModeOpen,
        setDevModeOpen,
        demoModeOpen,
        setDemoModeOpen,
        voiceSheetOpen,
        setVoiceSheetOpen,
        runScriptedDemo,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
