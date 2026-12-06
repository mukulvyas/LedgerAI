import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { AppShell } from "../components/AppShell";
import { CountUpRupees } from "../components/CountUpAmount";
import { EntryFeedList } from "../components/EntryCards";
import { AllClearIllustration } from "../components/Illustrations";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

/**
 * Owner Home (/owner):
 * Warm shop-assistant overview starting with plain "₹X to collect" summary,
 * big Approve/Reject cards, Running low items, Staff activity, and a cheerful All clear state.
 */
export const OwnerDashboardScreen: React.FC = () => {
  const {
    dict,
    token,
    user,
    shop,
    apiError,
    parties,
    items,
    entries,
    approvals,
    poDrafts,
    todaysCreditPaise,
    lowStockCount,
    refreshDashboard,
    setVoiceSheetOpen,
    startVoiceSession,
  } = useApp();
  const navigate = useNavigate();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState<{ text: string; tone: "good" | "bad" } | null>(null);
  const [digest, setDigest] = useState<{
    summary: string;
    highlight_action: string;
    used_llm: boolean;
  } | null>(null);

  useEffect(() => {
    let active = true;
    apiFetch<{ summary: string; highlight_action: string; used_llm: boolean }>("/api/owner/digest", token)
      .then((res) => {
        if (active) setDigest(res);
      })
      .catch(() => {
        // Non-blocking when offline or switching roles
      });
    return () => {
      active = false;
    };
  }, [token, entries.length, approvals.length]);

  const pendingApprovals = approvals.filter((a) => a.status === "pending");
  const pendingStockPos = poDrafts.filter((p) => p.status === "draft_pending_owner_approval");
  const totalPendingCount = pendingApprovals.length + pendingStockPos.length;
  const totalMarketDue = parties.reduce((acc, p) => acc + Math.max(0, p.outstanding_paise), 0);
  const dueCustomersCount = parties.filter((p) => p.outstanding_paise > 0).length;
  const lowItems = items.filter((i) => Number(i.stock_qty) <= Number(i.reorder_level));
  const firstName = (user?.name || "Suresh").trim().split(" ")[0];
  const lowStockLabel = `${lowStockCount} ${lowStockCount === 1 ? "item" : "items"}`;

  const decideApproval = async (approvalId: string, approve: boolean) => {
    setBusyId(approvalId);
    setStatusNote(null);
    try {
      await apiFetch(`/api/approvals/${approvalId}/decide`, token, {
        method: "POST",
        body: JSON.stringify({
          approve,
          note: approve ? "Approved by Owner" : "Rejected by Owner",
        }),
      });
      setStatusNote({
        text: approve ? "Approved! Ledger updated and receipt ready." : "Credit request rejected.",
        tone: approve ? "good" : "bad",
      });
      await refreshDashboard();
    } catch (err) {
      setStatusNote({
        text: err instanceof Error ? err.message : "Action failed",
        tone: "bad",
      });
    } finally {
      setBusyId(null);
    }
  };

  const decideStockPo = async (poId: string, approve: boolean) => {
    setBusyId(poId);
    setStatusNote(null);
    try {
      await apiFetch(`/api/purchase-orders/${poId}/decide`, token, {
        method: "POST",
        body: JSON.stringify({ approve }),
      });
      setStatusNote({
        text: approve ? "Reorder approved and sent to supplier." : "Reorder request rejected.",
        tone: approve ? "good" : "bad",
      });
      await refreshDashboard();
    } catch (err) {
      setStatusNote({
        text: err instanceof Error ? err.message : "Action failed",
        tone: "bad",
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleOpenVoice = async () => {
    setVoiceSheetOpen(true);
    await startVoiceSession();
  };

  return (
    <AppShell>
      {apiError && (
        <div className="mb-3 p-3 rounded-xl bg-coral-soft border border-coral-border text-coral-deep text-caption font-semibold">
          Backend disconnected: {apiError}
        </div>
      )}

      {/* 1. Short Greeting & Quick Voice */}
      <section className="flex items-center justify-between gap-3 mb-4">
        <div className="min-w-0">
          <h1 className="text-headline-lg font-bold text-on-surface leading-tight whitespace-nowrap">
            Hi, {firstName}
          </h1>
          <p className="text-caption text-on-surface-variant font-medium mt-0.5 truncate">
            {shop?.name || "Sri Lakshmi Traders"}
          </p>
        </div>

        <motion.button
          whileTap={{ scale: 0.96 }}
          type="button"
          onClick={() => void handleOpenVoice()}
          className="shrink-0 min-h-[48px] px-4 rounded-full bg-primary text-on-primary text-caption font-bold flex items-center gap-1.5 shadow-sm"
        >
          <span className="material-symbols-outlined text-[18px]">mic</span>
          <span>Speak</span>
        </motion.button>
      </section>

      {/* 2. Plain Summary Card ("₹16,300 to collect") */}
      <section className="bg-surface-container-lowest border border-surface-dim rounded-[24px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] mb-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
              <CountUpRupees
                paise={totalMarketDue}
                className="text-display-currency text-primary font-bold tracking-tight"
              />
              <span className="text-body-lg font-bold text-on-surface">to collect</span>
            </div>
            <p className="text-caption text-on-surface-variant font-medium mt-1">
              From {dueCustomersCount} {dueCustomersCount === 1 ? "customer" : "customers"}
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            aria-label="Open ledger"
            className="min-h-[48px] min-w-[48px] rounded-2xl bg-primary-fixed text-primary flex items-center justify-center shrink-0 active:scale-95 transition-transform"
          >
            <span className="material-symbols-outlined text-[24px]">menu_book</span>
          </button>
        </div>

        <div className="grid grid-cols-3 gap-2.5 mt-4">
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            className="min-h-[76px] p-3 rounded-[18px] bg-primary-fixed border border-primary-fixed-dim text-left flex flex-col justify-between active:scale-[0.97] transition-transform"
          >
            <span className="text-[11px] font-bold text-primary leading-tight">
              {dict.home.todaysCredit}
            </span>
            <CountUpRupees
              paise={todaysCreditPaise}
              className="text-label-md font-bold text-primary mt-1.5"
            />
          </button>

          <button
            type="button"
            onClick={() => navigate("/stock")}
            className="min-h-[76px] p-3 rounded-[18px] bg-marigold-soft border border-marigold text-left flex flex-col justify-between active:scale-[0.97] transition-transform"
          >
            <span className="text-[11px] font-bold text-marigold-deep leading-tight">
              Running low
            </span>
            <span className="text-label-md font-bold text-marigold-deep mt-1.5">
              {lowStockLabel}
            </span>
          </button>

          <button
            type="button"
            onClick={() => navigate("/owner/approvals")}
            className={`min-h-[76px] p-3 rounded-[18px] border text-left flex flex-col justify-between active:scale-[0.97] transition-transform ${totalPendingCount > 0
              ? "bg-coral-soft border-coral-border text-coral-deep"
              : "bg-money-soft border-money-border text-money"
              }`}
          >
            <span className="text-[11px] font-bold leading-tight">Needs check</span>
            <span className="text-label-md font-bold mt-1.5">
              {totalPendingCount} {totalPendingCount === 1 ? "item" : "items"}
            </span>
          </button>
        </div>
      </section>

      {digest && (
        <section className="mb-5 p-4 rounded-[20px] bg-primary-fixed/70 border border-primary-fixed-dim flex items-start gap-3">
          <div className="w-10 h-10 rounded-full bg-primary text-on-primary flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-[20px]">auto_awesome</span>
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center justify-between gap-2">
              <span className="text-caption font-bold text-primary uppercase tracking-wider">
                Shop Assistant Tip
              </span>
              {digest.used_llm && (
                <span className="px-2 py-0.5 rounded-full bg-surface-container-lowest text-primary text-[10px] font-bold">
                  Gemini
                </span>
              )}
            </div>
            <p className="text-caption text-on-surface font-medium mt-1 leading-snug">
              {digest.highlight_action}
            </p>
          </div>
        </section>
      )}

      {statusNote && (
        <div
          className={`mb-4 p-3.5 rounded-2xl border text-caption font-bold flex items-center gap-2 ${statusNote.tone === "good"
            ? "bg-money-soft border-money-border text-money"
            : "bg-coral-soft border-coral-border text-coral-deep"
            }`}
        >
          <span className="material-symbols-outlined text-[18px]">
            {statusNote.tone === "good" ? "check_circle" : "info"}
          </span>
          <span>{statusNote.text}</span>
        </div>
      )}

      {/* 3. Approvals (Big Approve / Reject Cards or Cheerful All Clear Empty State) */}
      <section className="mb-6">
        <div className="flex items-center justify-between mb-2.5">
          <div className="flex items-center gap-2">
            <h2 className="text-headline-md font-bold text-on-surface">Needs approval</h2>
            {totalPendingCount > 0 && (
              <span className="px-2.5 py-0.5 rounded-full bg-coral-soft border border-coral-border text-coral-deep text-caption font-bold">
                {totalPendingCount}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => navigate("/owner/approvals")}
            className="min-h-[48px] px-2 text-caption font-bold text-primary flex items-center gap-1"
          >
            <span>See all</span>
            <span className="material-symbols-outlined text-[18px]">chevron_right</span>
          </button>
        </div>

        {totalPendingCount === 0 ? (
          <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-6 text-center shadow-[0_4px_18px_rgba(37,49,133,0.06)] space-y-2">
            <AllClearIllustration />
            <p className="text-body-md font-bold text-on-surface">All clear!</p>
            <p className="text-caption text-on-surface-variant">
              No credit or stock approvals waiting right now.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {pendingApprovals.map((apr) => (
              <div
                key={apr.approval_id}
                className="bg-surface-container-lowest rounded-[20px] p-4 border-2 border-coral-border shadow-[0_4px_18px_rgba(37,49,133,0.06)] space-y-3.5"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-coral-soft text-coral-deep text-[11px] font-bold">
                      <span className="material-symbols-outlined text-[13px]">warning</span>
                      <span>Over limit by {formatRupees(apr.over_limit_paise)}</span>
                    </span>
                    <h3 className="text-body-lg font-bold text-on-surface mt-1.5 truncate">
                      {apr.party_name}
                    </h3>
                    <p className="text-caption text-on-surface-variant mt-0.5">{apr.reason}</p>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="text-headline-md font-bold text-on-surface">
                      {formatRupees(apr.amount_paise)}
                    </span>
                    <div>
                      <button
                        type="button"
                        onClick={() => navigate(`/approvals/${apr.approval_id}`)}
                        className="text-caption font-bold text-primary underline underline-offset-2 mt-1"
                      >
                        Details
                      </button>
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <motion.button
                    whileTap={{ scale: 0.97 }}
                    type="button"
                    disabled={busyId === apr.approval_id}
                    onClick={() => void decideApproval(apr.approval_id, true)}
                    className="min-h-[48px] rounded-2xl bg-money text-white text-label-md font-bold flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-60"
                  >
                    <span className="material-symbols-outlined text-[20px]">check_circle</span>
                    <span>Approve</span>
                  </motion.button>
                  <motion.button
                    whileTap={{ scale: 0.97 }}
                    type="button"
                    disabled={busyId === apr.approval_id}
                    onClick={() => void decideApproval(apr.approval_id, false)}
                    className="min-h-[48px] rounded-2xl bg-coral-soft border border-coral-border text-coral-deep text-label-md font-bold flex items-center justify-center gap-1.5 disabled:opacity-60"
                  >
                    <span className="material-symbols-outlined text-[20px]">cancel</span>
                    <span>Reject</span>
                  </motion.button>
                </div>
              </div>
            ))}

            {pendingStockPos.map((po) => (
              <div
                key={po.po_id}
                className="bg-surface-container-lowest rounded-[20px] p-4 border-2 border-marigold shadow-[0_4px_18px_rgba(37,49,133,0.06)] space-y-3.5"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-marigold-soft text-marigold-deep text-[11px] font-bold">
                      <span className="material-symbols-outlined text-[13px]">inventory_2</span>
                      <span>Stock reorder</span>
                    </span>
                    <h3 className="text-body-lg font-bold text-on-surface mt-1.5 truncate">
                      {po.item_name}
                    </h3>
                    <p className="text-caption text-on-surface-variant mt-0.5">
                      Order {po.qty} {po.unit} · {po.supplier_name}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <motion.button
                    whileTap={{ scale: 0.97 }}
                    type="button"
                    disabled={busyId === po.po_id}
                    onClick={() => void decideStockPo(po.po_id, true)}
                    className="min-h-[48px] rounded-2xl bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-1.5 shadow-sm disabled:opacity-60"
                  >
                    <span className="material-symbols-outlined text-[20px]">check_circle</span>
                    <span>Approve</span>
                  </motion.button>
                  <motion.button
                    whileTap={{ scale: 0.97 }}
                    type="button"
                    disabled={busyId === po.po_id}
                    onClick={() => void decideStockPo(po.po_id, false)}
                    className="min-h-[48px] rounded-2xl bg-coral-soft border border-coral-border text-coral-deep text-label-md font-bold flex items-center justify-center gap-1.5 disabled:opacity-60"
                  >
                    <span className="material-symbols-outlined text-[20px]">cancel</span>
                    <span>Reject</span>
                  </motion.button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 4. Running low */}
      {lowItems.length > 0 && (
        <section className="mb-6 bg-surface-container-lowest rounded-[20px] p-4 border border-surface-dim shadow-[0_4px_18px_rgba(37,49,133,0.06)]">
          <div className="flex items-center justify-between mb-2.5">
            <div className="flex items-center gap-2">
              <span className="w-8 h-8 rounded-full bg-marigold-soft text-marigold-deep flex items-center justify-center">
                <span className="material-symbols-outlined text-[18px]">inventory_2</span>
              </span>
              <div>
                <h2 className="text-label-md font-bold text-on-surface">Running low</h2>
                <p className="text-caption text-on-surface-variant">
                  {lowItems.length} {lowItems.length === 1 ? "item needs" : "items need"} restocking
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => navigate("/stock")}
              className="min-h-[48px] px-3 rounded-full bg-primary-fixed text-primary text-caption font-bold flex items-center"
            >
              Manage stock →
            </button>
          </div>
          <div className="divide-y divide-surface-dim">
            {lowItems.map((it) => (
              <div key={it.sku} className="py-2.5 flex items-center justify-between gap-2 text-caption">
                <span className="font-semibold text-on-surface truncate">{it.name}</span>
                <span className="px-2.5 py-0.5 rounded-full bg-marigold-soft text-marigold-deep font-bold shrink-0">
                  {it.stock_qty} {it.unit} left (min {it.reorder_level})
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 5. Staff activity */}
      <section>
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-headline-md font-bold text-on-surface">Staff activity</h2>
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            className="min-h-[48px] px-2 text-caption font-bold text-primary flex items-center"
          >
            <span>See all</span>
            <span className="material-symbols-outlined text-[18px]">chevron_right</span>
          </button>
        </div>
        <EntryFeedList entries={entries} approvals={approvals} maxVisible={5} />
      </section>
    </AppShell>
  );
};
