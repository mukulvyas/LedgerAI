import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApp } from "../state/AppContext";
import { formatRupees } from "../state/api";
import { ConfirmEntrySheet } from "./ConfirmEntrySheet";

const QUICK_PHRASES = [
  "Add 10 kilos of Sona Masoori rice and 2 litres of oil on credit for Ramesh",
  "Naidu",
  "No, make it 3 litres of oil",
  "Yes, save it",
];

export const ListeningScreen: React.FC = () => {
  const {
    dict,
    language,
    voiceMode,
    wsError,
    liveTranscript,
    agentTranscript,
    lastLatencyMs,
    activeProposal,
    disambiguationCandidates,
    waitingApproval,
    lastCommitted,
    lowConfidenceMsg,
    sendVoiceText,
    stopVoiceSession,
    startVoiceSession,
    selectDisambiguatedParty,
    clearVoiceResult,
  } = useApp();
  const navigate = useNavigate();
  const [manualInput, setManualInput] = useState("");

  useEffect(() => {
    if (voiceMode === "disconnected") {
      void startVoiceSession();
    }
  }, [voiceMode, startVoiceSession]);

  useEffect(() => {
    if (waitingApproval) {
      const pid = waitingApproval.proposal_id;
      clearVoiceResult();
      navigate(`/approvals/waiting/${pid}`);
    }
  }, [waitingApproval, navigate, clearVoiceResult]);

  useEffect(() => {
    if (lastCommitted) {
      const eid = lastCommitted.entry_id;
      navigate(`/success/${eid}`);
    }
  }, [lastCommitted, navigate]);

  const handleClose = async () => {
    await stopVoiceSession();
    navigate(-1);
  };

  const handleSendManual = (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualInput.trim()) return;
    sendVoiceText(manualInput.trim());
    setManualInput("");
  };

  return (
    <div className="bg-[#EFE6D8] min-h-screen flex justify-center">
      <div className="bg-[#FFF9EF] text-[#1F1B18] min-h-screen flex flex-col w-full max-w-md border-x border-[#DFD9D1] shadow-xl px-4 py-4 relative">
        {/* Top Bar */}
        <div className="flex items-center justify-between mb-4">
          <button
            type="button"
            onClick={() => void handleClose()}
            aria-label="Close listening"
            className="w-11 h-11 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] flex items-center justify-center shadow-sm"
          >
            <span className="material-symbols-outlined text-[22px]">close</span>
          </button>

          <div
            className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border text-caption font-bold ${
              wsError
                ? "bg-[#FDE8D7] border-[#C2410C] text-[#9A3412]"
                : "bg-[#E8EBF7] border-[#6C7AC9] text-[#2E3A87]"
            }`}
          >
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                wsError ? "bg-[#C2410C]" : "bg-[#2E3A87] animate-pulse"
              }`}
            />
            <span>
              {wsError
                ? "Disconnected"
                : voiceMode === "gemini_live"
                  ? `Gemini Live • ${language.toUpperCase()}`
                  : `Local Voice • ${language.toUpperCase()}`}
            </span>
          </div>
        </div>

        {wsError && (
          <div className="mb-3 p-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
            {wsError}
          </div>
        )}

        {/* Pulsing Listening Visualizer */}
        <div className="flex flex-col items-center justify-center my-2">
          <div className="relative flex items-center justify-center w-40 h-40">
            <div className="absolute inset-0 rounded-full bg-[#D6DCF2] animate-ping opacity-50 pointer-events-none" />
            <div className="absolute w-32 h-32 rounded-full bg-[#E8EBF7] pointer-events-none" />
            <div className="relative z-10 w-20 h-20 rounded-full bg-[#2E3A87] text-white flex items-center justify-center shadow-lg">
              <span className="material-symbols-outlined text-[34px]">mic</span>
            </div>
          </div>
          <h2 className="text-headline-md font-bold text-[#1F1B18] mt-1">
            {dict.listen.listening}
          </h2>
          <p className="text-bilingual-sub text-[#6B6257]">{dict.listen.speakNaturally}</p>
        </div>

        {/* Live Transcript Card */}
        <div className="w-full bg-[#F9F3EA] border border-[#DFD9D1] rounded-2xl p-4 shadow-sm mt-2">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-caption font-bold text-[#6B6257] uppercase tracking-wider">
              {dict.listen.transcriptLabel}
            </span>
            <span className="inline-flex items-center gap-1 text-[#2E3A87] text-caption font-bold">
              <span className="material-symbols-outlined text-[14px]">graphic_eq</span>
              {lastLatencyMs !== null ? `${(lastLatencyMs / 1000).toFixed(2)}s` : "Live"}
            </span>
          </div>
          <p className="text-bilingual-primary text-[#1F1B18] min-h-[44px]">
            {liveTranscript ? `“${liveTranscript}”` : "Speak into your mic or type below..."}
          </p>

          {agentTranscript && (
            <div className="mt-3 pt-3 border-t border-[#DFD9D1]">
              <p className="text-body-md text-[#2E3A87] font-semibold">{agentTranscript}</p>
            </div>
          )}
        </div>

        {/* Customer Disambiguation Cards */}
        {disambiguationCandidates.length > 0 && (
          <div className="w-full mt-3 bg-white border-2 border-[#2E3A87] rounded-2xl p-4 shadow-sm space-y-2">
            <p className="text-label-md font-bold text-[#2E3A87]">
              {dict.confirm.disambiguateTitle}
            </p>
            <div className="grid grid-cols-1 gap-2">
              {disambiguationCandidates.map((c) => (
                <button
                  key={c.party_id}
                  type="button"
                  onClick={() => selectDisambiguatedParty(c.party_id, c.name)}
                  className="flex items-center justify-between p-3 rounded-xl bg-[#E8EBF7] border border-[#6C7AC9] text-left"
                >
                  <span className="text-bilingual-primary font-bold text-[#2E3A87]">{c.name}</span>
                  <span className="text-caption font-semibold text-[#2E3A87]">
                    Due: {formatRupees(c.outstanding_paise)}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Low-Confidence Fallback */}
        {lowConfidenceMsg && (
          <div className="w-full mt-3 px-4 py-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
            {lowConfidenceMsg}
          </div>
        )}

        {/* Always-Visible Voice/Text Command Bar + Quick Utterance Chips */}
        <div className="mt-4 space-y-2">
          <form onSubmit={handleSendManual} className="flex gap-2">
            <input
              type="text"
              value={manualInput}
              onChange={(e) => setManualInput(e.target.value)}
              placeholder="Speak or type: Add 10 kg rice and 2L oil for Ramesh..."
              className="flex-1 h-12 px-3.5 rounded-xl bg-white border border-[#C8BFB3] text-body-md text-[#1F1B18] outline-none focus:border-[#2E3A87]"
            />
            <button
              type="submit"
              className="px-4 h-12 rounded-xl bg-[#2E3A87] text-white text-label-md font-bold shadow-sm"
            >
              {dict.listen.sendText}
            </button>
          </form>

          <div className="flex flex-wrap gap-1.5">
            {QUICK_PHRASES.map((phrase) => (
              <button
                key={phrase}
                type="button"
                onClick={() => sendVoiceText(phrase)}
                className="px-2.5 py-1 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-[11px] font-semibold text-[#2E3A87] hover:bg-[#E8EBF7]"
              >
                “{phrase.length > 36 ? phrase.slice(0, 36) + "…" : phrase}”
              </button>
            ))}
          </div>
        </div>

        {/* Bottom Stop Action */}
        <div className="mt-auto pt-4">
          <button
            type="button"
            onClick={() => void handleClose()}
            className="w-full h-13 py-3.5 rounded-full bg-[#2E3A87] text-white flex items-center justify-center gap-2 shadow-md font-bold"
          >
            <span className="material-symbols-outlined material-symbols-filled text-[20px]">
              stop
            </span>
            <span>{dict.listen.stopAndReview}</span>
          </button>
        </div>

        {activeProposal && <ConfirmEntrySheet />}
      </div>
    </div>
  );
};
