import React, { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

export const WaitingApprovalScreen: React.FC = () => {
  const { proposalId } = useParams();
  const { dict, activeProposal, waitingApproval, approvals, refreshDashboard } = useApp();
  const navigate = useNavigate();

  const apr =
    waitingApproval ||
    approvals.find((a) => a.proposal_id === proposalId) ||
    approvals.find((a) => a.status === "pending");

  return (
    <AppShell subtitle={dict.approval.waitingTitle}>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate("/")}
              className="w-10 h-10 rounded-full bg-surface-container-low flex items-center justify-center"
              aria-label="Go Back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-bilingual-primary font-semibold">{dict.approval.waitingTitle}</h1>
              <span className="text-caption text-on-surface-variant">
                {apr?.approval_id || proposalId}
              </span>
            </div>
          </div>

          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-secondary-container/20 text-on-secondary-fixed-variant">
            <span className="w-2 h-2 rounded-full bg-secondary animate-pulse" />
            <span className="text-caption font-semibold">{dict.approval.waitingBadge}</span>
          </div>
        </div>

        <div className="bg-secondary-fixed/30 rounded-xl p-4 shadow-sm flex items-start gap-3">
          <div className="w-10 h-10 rounded-full bg-secondary-container flex items-center justify-center text-on-secondary-container shrink-0">
            <span className="material-symbols-outlined text-[22px]">hourglass_top</span>
          </div>
          <div>
            <h2 className="text-headline-md font-bold text-on-secondary-fixed">
              {dict.approval.limitExceeded}
            </h2>
            <p className="text-body-md text-on-secondary-fixed-variant mt-1">
              {apr?.reason || activeProposal?.policy_reason || "Credit limit exceeded."}
            </p>
          </div>
        </div>

        <div className="bg-surface-container-lowest rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-bilingual-primary">{apr?.party_name || activeProposal?.party_name || "Ramesh Naidu"}</span>
            <span className="text-headline-md font-bold text-primary">
              {formatRupees(apr?.amount_paise ?? activeProposal?.total_paise ?? 112000)}
            </span>
          </div>
          <div className="flex items-center justify-between text-caption text-on-surface-variant">
            <span>{dict.approval.overLimitBy}</span>
            <span className="px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-bold">
              +{formatRupees(apr?.over_limit_paise ?? activeProposal?.over_limit_paise ?? 42000)}
            </span>
          </div>
        </div>

        {/* 3-Step Approval Progress */}
        <div className="bg-surface-container-lowest rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-center gap-3">
            <span className="w-6 h-6 rounded-full bg-primary text-on-primary flex items-center justify-center text-xs">
              ✓
            </span>
            <span className="text-label-md">Proposal Created & Validated</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="w-6 h-6 rounded-full bg-primary text-on-primary flex items-center justify-center text-xs">
              ✓
            </span>
            <span className="text-label-md">Owner Notified on WhatsApp</span>
          </div>
          <div className="flex items-center gap-3">
            <span className="w-6 h-6 rounded-full bg-secondary-fixed flex items-center justify-center">
              <span className="w-2.5 h-2.5 rounded-full bg-secondary animate-pulse" />
            </span>
            <span className="text-label-md text-on-secondary-fixed">
              Waiting for Owner Decision...
            </span>
          </div>
        </div>

        <div className="bg-primary-fixed/40 rounded-xl p-3.5 flex items-center gap-3">
          <span className="material-symbols-outlined text-primary">waving_hand</span>
          <div>
            <p className="text-label-md text-on-primary-fixed font-semibold">
              {dict.approval.keepServing}
            </p>
            <p className="text-bilingual-sub text-on-primary-fixed-variant">
              {dict.approval.keepServingSub}
            </p>
          </div>
        </div>

        <div className="space-y-2 pt-2">
          <button
            type="button"
            onClick={() => navigate("/listen")}
            className="w-full min-h-[52px] bg-primary text-on-primary rounded-xl text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
          >
            <span>{dict.approval.serveNext}</span>
            <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
          </button>
          <button
            type="button"
            onClick={() => {
              void refreshDashboard();
              navigate("/");
            }}
            className="w-full min-h-[48px] bg-surface-container-high text-on-surface rounded-xl text-label-md font-semibold"
          >
            {dict.approval.backHome}
          </button>
        </div>
      </div>
    </AppShell>
  );
};

export const OwnerApprovalScreen: React.FC = () => {
  const { approvalId } = useParams();
  const { dict, token, user, approvals, setToken, refreshDashboard } = useApp();
  const navigate = useNavigate();
  const [note, setNote] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const apr = approvals.find((a) => a.approval_id === approvalId) || approvals[0];

  const handleDecision = async (approve: boolean) => {
    if (!apr) return;
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await apiFetch<{ committed?: { entry_id: string } }>(
        `/api/approvals/${apr.approval_id}/decide`,
        token,
        {
          method: "POST",
          body: JSON.stringify({ approve, note }),
        }
      );
      await refreshDashboard();
      if (approve && res.committed?.entry_id) {
        navigate(`/success/${res.committed.entry_id}`);
      } else {
        navigate("/");
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell subtitle={dict.approval.neededTitle}>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-10 h-10 rounded-full bg-surface-container flex items-center justify-center"
              aria-label="Go back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md text-on-surface">{dict.approval.neededTitle}</h1>
              <p className="text-caption text-on-surface-variant">
                {apr?.approval_id || "No pending approval"}
              </p>
            </div>
          </div>
          {user?.role !== "owner" && (
            <button
              type="button"
              onClick={() => setToken("mock:user_owner_suresh")}
              className="px-3 py-1 rounded-full bg-primary-fixed text-primary text-caption font-semibold"
            >
              Switch to Owner
            </button>
          )}
        </div>

        {apr ? (
          <>
            <div className="bg-surface-container-lowest rounded-[20px] p-5 shadow-sm space-y-3">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-full bg-primary-fixed text-on-primary-fixed font-headline-md flex items-center justify-center">
                  {apr.party_name.slice(0, 2).toUpperCase()}
                </div>
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-bilingual-primary text-on-surface">{apr.party_name}</span>
                    <span className="material-symbols-outlined material-symbols-filled text-primary text-[18px]">
                      verified
                    </span>
                  </div>
                  <p className="text-caption text-on-surface-variant">Submitted from Counter 1</p>
                </div>
              </div>

              <div className="bg-secondary-fixed/50 rounded-xl p-3 flex items-start gap-2.5 text-on-secondary-fixed">
                <span className="material-symbols-outlined material-symbols-filled text-secondary text-[20px]">
                  warning
                </span>
                <div>
                  <p className="text-label-md">{dict.approval.limitExceeded}</p>
                  <p className="text-caption text-on-secondary-fixed-variant">{apr.reason}</p>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                <span className="text-body-md">New Credit Amount</span>
                <span className="text-headline-md font-bold text-primary">
                  {formatRupees(apr.amount_paise)}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-caption text-on-surface-variant">
                  {dict.approval.overLimitBy}
                </span>
                <span className="px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container text-label-md">
                  +{formatRupees(apr.over_limit_paise)}
                </span>
              </div>
            </div>

            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={dict.approval.optionalNote}
              className="w-full h-12 px-4 rounded-xl bg-surface-container-lowest shadow-sm text-body-md"
            />

            {errorMsg && (
              <div className="p-3 rounded-xl bg-error-container text-on-error-container text-caption font-semibold">
                {errorMsg}
              </div>
            )}

            <div className="space-y-2.5 pt-1">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleDecision(true)}
                className="w-full min-h-[56px] rounded-2xl bg-primary-container text-on-primary flex items-center justify-center gap-2 text-bilingual-primary shadow-md"
              >
                <span className="material-symbols-outlined">check_circle</span>
                <span>{dict.approval.approveBtn}</span>
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleDecision(false)}
                className="w-full min-h-[50px] rounded-2xl bg-error-container text-on-error-container flex items-center justify-center gap-2 text-label-md"
              >
                <span className="material-symbols-outlined">cancel</span>
                <span>{dict.approval.rejectBtn}</span>
              </button>
            </div>
          </>
        ) : (
          <div className="p-6 rounded-xl bg-surface-container-lowest text-center text-caption text-on-surface-variant">
            No pending owner approvals right now.
          </div>
        )}
      </div>
    </AppShell>
  );
};
