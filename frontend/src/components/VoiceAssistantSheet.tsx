import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

const SAMPLE_PHRASES_BY_LANG: Record<string, string[]> = {
  en: [
    "Add 10 kg rice and 2L oil on credit for Ramesh",
    "Ramesh paid ₹1,000 by UPI",
    "Undo last entry",
  ],
  hi: [
    "मुरुगन को 5 लीटर तेल उधार लिख दो",
    "रमेश नायडू ने 1000 रुपये जमा किए",
    "आखिरी एंट्री वापस लो",
  ],
  ta: [
    "முருகனுக்கு 5 லிட்டர் எண்ணெய் கடன் எழுது",
    "ரமேஷ் நாயுடு 1000 ரூபாய் வரவு",
    "கடைசி பதிவை ரத்து செய்",
  ],
  te: [
    "మురుగన్ కు 5 లీటర్ నూనె అప్పు రాయి",
    "రమేష్ నాయుడు 1000 రూపాయలు జమ",
    "చివరి ఎంట్రీ రద్దు చేయి",
  ],
  kn: [
    "ಮುರುಗನ್ ಗೆ 5 ಲೀಟರ್ ಎಣ್ಣೆ ಉದ್ರಿ ಬರೆ",
    "ರಮೇಶ್ ನಾಯ್ಡು 1000 ರೂಪಾಯಿ ಜಮಾ",
    "ಕೊನೆಯ ನಮೂದು ರದ್ದು ಮಾಡು",
  ],
  mr: [
    "मुरुगन साठी 5 लिटर तेल उधार लिहा",
    "रमेश नायडू ने 1000 रुपये जमा दिले",
    "शेवटची नोंद रद्द करा",
  ],
  bn: [
    "মুরুগান কে 5 লিটার তেল বাকি লিখে দাও",
    "রমেশ নাইডু 1000 টাকা জমা দিয়েছে",
    "শেষ এন্ট্রি বাতিল করো",
  ],
};

type SheetPhase = "listening" | "thinking" | "confirm" | "saved";

/**
 * Floating-mic Bottom Sheet Voice Assistant
 * States: listening (live waveform), thinking, confirm (receipt card + Confirm/Edit/Cancel),
 * saved (animated tick + Undo button). Reuses existing live WebSocket & MCP pipeline.
 */
export const VoiceAssistantSheet: React.FC<{
  open: boolean;
  onClose: () => void;
}> = ({ open, onClose }) => {
  const {
    token,
    language,
    liveTranscript,
    agentTranscript,
    wsError,
    lowConfidenceMsg,
    activeProposal,
    disambiguationCandidates,
    waitingApproval,
    lastCommitted,
    voiceMode,
    startVoiceSession,
    stopVoiceSession,
    sendVoiceText,
    confirmActiveProposal,
    cancelActiveProposal,
    selectDisambiguatedParty,
    clearVoiceResult,
    refreshDashboard,
  } = useApp();

  const navigate = useNavigate();
  const [textInput, setTextInput] = useState("");
  const [editingMode, setEditingMode] = useState(false);
  const [thinkingLocal, setThinkingLocal] = useState(false);
  const [undone, setUndone] = useState(false);

  // Determine active state cleanly so live updates/proposals override stale saved banner
  let phase: SheetPhase = "listening";
  if (activeProposal) {
    phase = "confirm";
  } else if (lastCommitted) {
    phase = "saved";
  } else if (thinkingLocal || disambiguationCandidates.length > 0) {
    phase = "thinking";
  }

  useEffect(() => {
    if (
      activeProposal ||
      lastCommitted ||
      lowConfidenceMsg ||
      wsError ||
      disambiguationCandidates.length > 0 ||
      agentTranscript
    ) {
      setThinkingLocal(false);
    }
  }, [
    activeProposal,
    lastCommitted,
    lowConfidenceMsg,
    wsError,
    disambiguationCandidates.length,
    agentTranscript,
  ]);

  useEffect(() => {
    if (open && voiceMode === "disconnected") {
      setUndone(false);
      setEditingMode(false);
      void startVoiceSession();
    }
  }, [open, voiceMode, startVoiceSession]);

  // If over credit limit was sent for owner approval, take user cleanly to Waiting screen
  useEffect(() => {
    if (open && waitingApproval) {
      onClose();
      navigate(`/approvals/waiting/${waitingApproval.proposal_id}`);
    }
  }, [open, waitingApproval, navigate, onClose]);

  if (!open) return null;

  const handleClose = () => {
    setEditingMode(false);
    setThinkingLocal(false);
    void stopVoiceSession();
    onClose();
  };

  const handleSubmitText = (phrase: string) => {
    const trimmed = phrase.trim();
    if (!trimmed) return;
    setThinkingLocal(true);
    setEditingMode(false);
    setUndone(false);
    sendVoiceText(trimmed);
    setTextInput("");
  };

  const handleUndo = async () => {
    if (!lastCommitted || undone) return;
    await apiFetch(`/api/ledger/${lastCommitted.entry_id}/reverse`, token, {
      method: "POST",
      body: JSON.stringify({ reason: "User tapped Undo in voice sheet" }),
    });
    setUndone(true);
    await refreshDashboard();
  };

  const txnLabel =
    activeProposal?.txn_type === "payment_received"
      ? "Payment received"
      : activeProposal?.txn_type === "cash_sale"
        ? "Cash sale"
        : "Credit given";

  const samplePhrases =
    SAMPLE_PHRASES_BY_LANG[language === "hinglish" ? "hi" : language === "tanglish" ? "ta" : language] ||
    SAMPLE_PHRASES_BY_LANG.en;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-on-surface/45 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label="Voice Assistant"
    >
      <div className="w-full max-w-md bg-surface rounded-t-[28px] border-t border-surface-dim shadow-2xl p-5 pb-7 max-h-[88vh] overflow-y-auto space-y-4">
        {/* Drag Handle + Header */}
        <div className="flex flex-col items-center">
          <div className="w-12 h-1.5 rounded-full bg-surface-dim mb-3" />
          <div className="w-full flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="w-10 h-10 rounded-full bg-primary text-on-primary flex items-center justify-center shadow-sm">
                <span className="material-symbols-outlined text-[20px]">mic</span>
              </div>
              <div>
                <h2 className="text-headline-md font-bold text-on-surface leading-tight">
                  Speak. It&apos;s done.
                </h2>
                <p className="text-caption text-on-surface-variant">
                  {voiceMode === "gemini_live"
                    ? "Gemini Live Native Audio active"
                    : voiceMode === "connecting"
                      ? "Connecting voice assistant..."
                      : "Smart Offline Mode (Add GEMINI_API_KEY in .env for Gemini Live)"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleClose}
              aria-label="Close voice sheet"
              className="w-12 h-12 rounded-full bg-surface-container-low border border-surface-dim flex items-center justify-center text-on-surface"
            >
              <span className="material-symbols-outlined text-[22px]">close</span>
            </button>
          </div>
        </div>

        {/* STATE 1: LISTENING (Live Waveform + Tappable Example Chips) */}
        {(phase === "listening" || editingMode) && (
          <div className="space-y-4">
            <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl p-5 text-center space-y-3 shadow-sm">
              {/* Live Waveform */}
              <div className="flex items-center justify-center gap-1.5 h-12" aria-hidden="true">
                {[0, 0.15, 0.3, 0.1, 0.25, 0.05, 0.2].map((delay, idx) => (
                  <span
                    key={idx}
                    style={{ animationDelay: `${delay}s` }}
                    className="w-1.5 h-10 rounded-full bg-primary animate-wave-bar"
                  />
                ))}
              </div>
              <p className="text-body-lg font-bold text-primary">
                {editingMode ? "Tell me what to change..." : "Listening... speak naturally"}
              </p>
              {liveTranscript && (
                <p className="text-body-md text-on-surface bg-surface-container-low rounded-xl px-3 py-2">
                  You: “{liveTranscript}”
                </p>
              )}
              {agentTranscript && (
                <p className="text-body-md font-semibold text-primary bg-primary-fixed/60 border border-primary-fixed-dim rounded-xl px-3 py-2.5 text-left">
                  LedgerAI: {agentTranscript}
                </p>
              )}
              {lowConfidenceMsg && (
                <p className="text-caption font-semibold text-coral-deep bg-coral-soft px-3 py-2 rounded-xl">
                  {lowConfidenceMsg}
                </p>
              )}
              {wsError && (
                <p className="text-caption font-semibold text-coral-deep bg-coral-soft px-3 py-2 rounded-xl">
                  {wsError}
                </p>
              )}
            </div>

            {/* Type or speak input fallback */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSubmitText(textInput);
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder={
                  editingMode
                    ? "e.g. make it 10 litre, rate 140, or cancel"
                    : "Or type what you want to record..."
                }
                className="flex-1 min-h-[48px] px-4 rounded-xl bg-surface-container-lowest border border-surface-dim text-body-md text-on-surface focus:outline-none focus:border-primary"
              />
              <button
                type="submit"
                className="min-h-[48px] px-5 rounded-xl bg-primary text-on-primary text-label-md font-bold"
              >
                Send
              </button>
            </form>

            {/* Tappable Example Phrases */}
            <div className="space-y-2">
              <p className="text-caption font-bold uppercase tracking-wider text-on-surface-variant">
                Try tapping a phrase:
              </p>
              <div className="flex flex-wrap gap-2">
                {samplePhrases.map((phrase) => (
                  <button
                    key={phrase}
                    type="button"
                    onClick={() => handleSubmitText(phrase)}
                    className="min-h-[44px] px-3.5 py-2 rounded-xl bg-surface-container-low border border-surface-dim text-caption font-semibold text-primary text-left active:scale-[0.98]"
                  >
                    “{phrase}”
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* STATE 2: THINKING + DISAMBIGUATION */}
        {phase === "thinking" && !editingMode && (
          <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl p-5 space-y-4 shadow-sm">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-marigold-soft text-marigold-deep flex items-center justify-center animate-pulse">
                <span className="material-symbols-outlined text-[22px]">psychology</span>
              </div>
              <div>
                <p className="text-body-lg font-bold text-on-surface">
                  {disambiguationCandidates.length > 0
                    ? "Which customer did you mean?"
                    : "Checking items & customer ledger..."}
                </p>
                {liveTranscript && (
                  <p className="text-caption text-on-surface-variant">Heard: “{liveTranscript}”</p>
                )}
              </div>
            </div>

            {disambiguationCandidates.length > 0 && (
              <div className="space-y-2">
                {disambiguationCandidates.map((c) => (
                  <button
                    key={c.party_id}
                    type="button"
                    onClick={() => {
                      setThinkingLocal(true);
                      selectDisambiguatedParty(c.party_id, c.name);
                    }}
                    className="w-full min-h-[52px] px-4 rounded-xl bg-primary-fixed border border-primary/25 flex items-center justify-between text-left"
                  >
                    <span className="text-bilingual-primary font-bold text-primary">{c.name}</span>
                    <span className="text-caption font-semibold text-on-surface-variant">
                      Due: {formatRupees(c.outstanding_paise)}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {/* STATE 3: CONFIRM (Receipt-style Card with Confirm, Edit, Cancel) */}
        {phase === "confirm" && activeProposal && !editingMode && (
          <div className="space-y-4">
            <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl overflow-hidden shadow-md">
              <div className="bg-primary px-4 py-3 flex items-center justify-between text-on-primary">
                <span className="text-caption font-bold uppercase tracking-wider">
                  {activeProposal.replaces_entry_id ? "Update Saved Entry" : "Check Before Saving"}
                </span>
                <span className="px-2.5 py-0.5 rounded-full bg-marigold text-on-surface text-[11px] font-bold">
                  {txnLabel}
                </span>
              </div>

              {activeProposal.replaces_entry_id && (
                <div className="px-4 py-2 bg-marigold-soft border-b border-marigold text-marigold-deep text-caption font-bold flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-[16px]">swap_horiz</span>
                  <span>Cancels earlier entry and saves this updated version</span>
                </div>
              )}

              <div className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-caption text-on-surface-variant">Customer</p>
                    <p className="text-headline-md font-bold text-on-surface">
                      {activeProposal.party_name}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-caption text-on-surface-variant">Amount</p>
                    <p className="text-display-currency-mobile font-bold text-primary">
                      {activeProposal.total_display}
                    </p>
                  </div>
                </div>

                {/* Dotted Receipt Divider */}
                <div className="border-t border-dashed border-surface-dim my-1" />

                <div>
                  <p className="text-caption text-on-surface-variant mb-1">Entry Summary</p>
                  <p className="text-body-md font-medium text-on-surface bg-surface-container-low rounded-xl p-3">
                    {activeProposal.readback_text}
                  </p>
                </div>

                {activeProposal.requires_owner_approval && (
                  <div className="p-3 rounded-xl bg-coral-soft border border-coral-border text-coral-deep text-caption font-semibold flex items-center gap-2">
                    <span className="material-symbols-outlined text-[18px]">warning</span>
                    <span>
                      Over credit limit ({formatRupees(activeProposal.over_limit_paise)} extra) —
                      sending to Owner for approval.
                    </span>
                  </div>
                )}
              </div>
            </div>

            <div className="space-y-2.5">
              <motion.button
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={confirmActiveProposal}
                className="w-full min-h-[52px] rounded-full bg-money text-white text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
              >
                <span className="material-symbols-outlined text-[20px]">check_circle</span>
                <span>
                  {activeProposal.requires_owner_approval ? "Confirm & Send to Owner" : "Confirm & Save"}
                </span>
              </motion.button>

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setEditingMode(true)}
                  className="min-h-[48px] rounded-full bg-marigold-soft border border-marigold text-marigold-deep text-label-md font-bold flex items-center justify-center gap-1.5"
                >
                  <span className="material-symbols-outlined text-[18px]">edit</span>
                  <span>Edit</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEditingMode(false);
                    cancelActiveProposal();
                  }}
                  className="min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-on-surface text-label-md font-bold"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}

        {/* STATE 4: SAVED (Animated Tick + Undo Button) */}
        {phase === "saved" && lastCommitted && (
          <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl p-5 text-center space-y-4 shadow-sm">
            <div className="w-20 h-20 rounded-full bg-money-soft mx-auto flex items-center justify-center">
              <svg className="w-12 h-12 text-money" fill="none" viewBox="0 0 52 52">
                <path
                  d="M14 27L22 35L38 18"
                  stroke="currentColor"
                  strokeWidth="5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="animate-draw-check"
                />
              </svg>
            </div>

            <div>
              <h3 className="text-headline-lg font-bold text-on-surface">
                {undone ? "Entry Undone" : "Saved! Speak. It's done."}
              </h3>
              <p className="text-body-md text-on-surface-variant mt-1">
                {lastCommitted.party_name} •{" "}
                <strong className="text-money">{lastCommitted.total_display}</strong>
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button
                type="button"
                disabled={undone}
                onClick={() => void handleUndo()}
                className="min-h-[48px] rounded-full bg-coral-soft border border-coral-border text-coral-deep text-label-md font-bold flex items-center justify-center gap-1.5 disabled:opacity-45"
              >
                <span className="material-symbols-outlined text-[18px]">undo</span>
                <span>{undone ? "Undone" : "Undo"}</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  const id = lastCommitted.entry_id;
                  clearVoiceResult();
                  onClose();
                  navigate(`/receipt/${id}`);
                }}
                className="min-h-[48px] rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-1.5"
              >
                <span className="material-symbols-outlined text-[18px]">receipt_long</span>
                <span>Receipt</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => {
                clearVoiceResult();
                setUndone(false);
              }}
              className="w-full min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-primary text-label-md font-bold"
            >
              Speak Another Entry
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
