import React from "react";
import { useNavigate } from "react-router-dom";
import { useApp } from "../state/AppContext";
import { formatRupees } from "../state/api";

export const ConfirmEntrySheet: React.FC = () => {
  const {
    dict,
    activeProposal,
    setActiveProposal,
    confirmActiveProposal,
    sendVoiceText,
  } = useApp();
  const navigate = useNavigate();

  if (!activeProposal) return null;

  const handleHearAgain = () => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(activeProposal.readback_text);
      utter.lang = "en-IN";
      window.speechSynthesis.speak(utter);
    }
  };

  const handleConfirm = () => {
    if (activeProposal.requires_owner_approval) {
      const pid = activeProposal.proposal_id;
      setActiveProposal(null);
      navigate(`/approvals/waiting/${pid}`);
      return;
    }
    confirmActiveProposal();
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#1F1B18]/65 flex items-end justify-center">
      <div className="w-full max-w-md bg-white border-t-2 border-[#2E3A87] rounded-t-[28px] shadow-2xl pt-3 pb-8 px-5 space-y-4">
        <div className="w-12 h-1.5 bg-[#DFD9D1] rounded-full mx-auto" />

        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-headline-lg font-bold text-[#1F1B18]">{dict.confirm.title}</h2>
            <p className="text-bilingual-sub text-[#6B6257]">{dict.confirm.subtitle}</p>
          </div>
          <button
            type="button"
            onClick={handleHearAgain}
            className="h-10 px-4 rounded-full bg-[#E8EBF7] border border-[#6C7AC9] text-[#2E3A87] flex items-center gap-1.5 font-bold"
          >
            <span className="material-symbols-outlined text-[18px]">volume_up</span>
            <span className="text-label-md">{dict.confirm.hearAgain}</span>
          </button>
        </div>

        <div className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-xl p-3 text-caption italic text-[#1F1B18] font-medium">
          “{activeProposal.readback_text}”
        </div>

        <div className="bg-[#FFFFFF] border border-[#DFD9D1] rounded-2xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-caption uppercase tracking-wider text-[#6B6257] font-bold">
              {dict.confirm.customer}
            </span>
            <span className="text-label-md font-bold text-[#2E3A87]">
              {activeProposal.party_name}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-caption text-[#6B6257]">
              Previous due: {formatRupees(activeProposal.previous_outstanding_paise)}
            </span>
            <span className="text-caption font-bold text-[#C2410C]">
              Projected: {formatRupees(activeProposal.projected_outstanding_paise)}
            </span>
          </div>
        </div>

        {activeProposal.requires_owner_approval && (
          <div className="bg-[#FDE8D7] border border-[#C2410C] rounded-xl p-3 text-caption text-[#9A3412] font-bold flex items-center gap-2">
            <span className="material-symbols-outlined text-[#C2410C] text-[18px]">warning</span>
            <span>{dict.approval.limitExceeded}</span>
          </div>
        )}

        <div className="bg-[#E8EBF7] border border-[#B9C2E8] rounded-2xl p-4 text-center">
          <span className="text-caption uppercase tracking-wider text-[#2E3A87] font-bold">
            {dict.confirm.totalAmount}
          </span>
          <div className="text-display-currency-mobile text-[#2E3A87] font-extrabold my-1">
            {activeProposal.total_display}
          </div>
          <p className="text-caption text-[#2E3A87]">{dict.confirm.stockNotice}</p>
        </div>

        <div className="space-y-2">
          <button
            type="button"
            onClick={handleConfirm}
            className="w-full min-h-[56px] rounded-2xl bg-[#2E3A87] text-white flex items-center justify-center gap-2 text-body-lg font-bold shadow-md"
          >
            <span>
              {activeProposal.requires_owner_approval
                ? dict.approval.waitingTitle
                : dict.confirm.yesSave}
            </span>
            <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
          </button>

          <button
            type="button"
            onClick={() => {
              sendVoiceText("Change");
              setActiveProposal(null);
            }}
            className="w-full min-h-[48px] rounded-2xl bg-[#F9F3EA] border border-[#DFD9D1] text-[#2E3A87] flex items-center justify-center gap-1.5 text-label-md font-bold"
          >
            <span className="material-symbols-outlined text-[18px]">edit_note</span>
            <span>{dict.confirm.change}</span>
          </button>
        </div>
      </div>
    </div>
  );
};
