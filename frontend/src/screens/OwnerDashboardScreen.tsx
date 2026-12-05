import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { EntryFeedList } from "../components/EntryCards";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

export const OwnerDashboardScreen: React.FC = () => {
  const {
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
    startVoiceSession,
  } = useApp();
  const navigate = useNavigate();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [statusNote, setStatusNote] = useState<string | null>(null);

  const pendingApprovals = approvals.filter((a) => a.status === "pending");
  const pendingStockPos = poDrafts.filter((p) => p.status === "draft_pending_owner_approval");
  const totalMarketDue = parties.reduce((acc, p) => acc + Math.max(0, p.outstanding_paise), 0);
  const lowItems = items.filter((i) => Number(i.stock_qty) <= Number(i.reorder_level));

  const decideApproval = async (approvalId: string, approve: boolean) => {
    setBusyId(approvalId);
    setStatusNote(null);
    try {
      await apiFetch(`/api/approvals/${approvalId}/decide`, token, {
        method: "POST",
        body: JSON.stringify({ approve, note: approve ? "Approved from Owner Console" : "Rejected by Owner" }),
      });
      setStatusNote(approve ? "Approved! Ledger updated & GST invoice sent." : "Entry rejected.");
      await refreshDashboard();
    } catch (err) {
      setStatusNote(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <AppShell subtitle="Owner Command Center">
      {apiError && (
        <div className="mb-3 p-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
          Backend disconnected: {apiError}
        </div>
      )}

      {/* Owner Header Card */}
      <section className="bg-gradient-to-r from-[#2E3A87] to-[#2E3A87] text-white rounded-2xl p-4 shadow-md mb-4">
        <div className="flex items-center justify-between">
          <div>
            <span className="px-2 py-0.5 rounded-full bg-[#FDE8D7] text-[#9A3412] text-[10px] font-bold uppercase tracking-wider">
              Owner Controls
            </span>
            <h1 className="text-headline-md font-bold mt-1.5">
              Hello, {user?.name || "Suresh"}
            </h1>
            <p className="text-caption text-white/85">{shop?.name || "Sri Lakshmi Traders"}</p>
          </div>
          <button
            type="button"
            onClick={() => {
              void startVoiceSession();
              navigate("/listen");
            }}
            className="px-3.5 py-2.5 rounded-xl bg-white text-[#2E3A87] text-caption font-bold flex items-center gap-1.5 shadow-sm"
          >
            <span className="material-symbols-outlined text-[18px]">mic</span>
            <span>Voice Entry</span>
          </button>
        </div>

        <div className="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-white/20">
          <div>
            <span className="text-[11px] text-white/80">Market Due</span>
            <p className="text-label-md font-bold">{formatRupees(totalMarketDue)}</p>
          </div>
          <div>
            <span className="text-[11px] text-white/80">Today&apos;s Credit</span>
            <p className="text-label-md font-bold">{formatRupees(todaysCreditPaise)}</p>
          </div>
          <div>
            <span className="text-[11px] text-white/80">Low Stock</span>
            <p className="text-label-md font-bold text-[#FDE8D7]">{lowStockCount} items</p>
          </div>
        </div>
      </section>

      {statusNote && (
        <div className="mb-3 p-3 rounded-xl bg-[#E8EBF7] border border-[#6C7AC9] text-[#2E3A87] text-caption font-bold">
          {statusNote}
        </div>
      )}

      {/* Owner Approval Inbox */}
      <section className="mb-5">
        <div className="flex items-center justify-between mb-2.5">
          <h2 className="text-headline-md font-bold text-[#1F1B18] flex items-center gap-2">
            <span>Credit Approvals Inbox</span>
            <span className="px-2 py-0.5 rounded-full bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-xs font-bold">
              {pendingApprovals.length}
            </span>
          </h2>
          <button
            type="button"
            onClick={() => navigate("/owner/approvals")}
            className="text-caption font-bold text-[#2E3A87] flex items-center gap-1"
          >
            <span>All Notifications ({pendingApprovals.length + pendingStockPos.length})</span>
            <span>→</span>
          </button>
        </div>

        {pendingApprovals.length === 0 ? (
          <div className="p-4 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-caption text-[#6B6257] text-center">
            All credit-limit requests are cleared. No approvals pending.
          </div>
        ) : (
          <div className="space-y-3">
            {pendingApprovals.map((apr) => (
              <div
                key={apr.approval_id}
                className="bg-[#F9F3EA] rounded-2xl p-4 border-2 border-[#C2410C] shadow-sm space-y-3"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="px-2 py-0.5 rounded-full bg-[#FDE8D7] text-[#9A3412] text-[10px] font-bold uppercase">
                      Over Credit Limit (+{formatRupees(apr.over_limit_paise)})
                    </span>
                    <h3 className="text-bilingual-primary font-bold text-[#1F1B18] mt-1">
                      {apr.party_name}
                    </h3>
                    <p className="text-caption text-[#6B6257]">{apr.reason}</p>
                  </div>
                  <span className="text-headline-md font-bold text-[#2E3A87]">
                    {formatRupees(apr.amount_paise)}
                  </span>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    disabled={busyId === apr.approval_id}
                    onClick={() => void decideApproval(apr.approval_id, true)}
                    className="col-span-1 h-10 rounded-xl bg-[#2E3A87] text-white text-caption font-bold shadow-sm"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={busyId === apr.approval_id}
                    onClick={() => void decideApproval(apr.approval_id, false)}
                    className="col-span-1 h-10 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-bold"
                  >
                    Reject
                  </button>
                  <button
                    type="button"
                    onClick={() => navigate(`/approvals/${apr.approval_id}`)}
                    className="col-span-1 h-10 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] text-caption font-bold"
                  >
                    Details →
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Low Stock Reorder Supervision */}
      {lowItems.length > 0 && (
        <section className="mb-5 bg-[#F9F3EA] rounded-2xl p-4 border border-[#DFD9D1] shadow-sm">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-label-md font-bold text-[#9A3412]">Low Stock Alerts</h2>
            <button
              type="button"
              onClick={() => navigate("/stock")}
              className="text-caption font-bold text-[#2E3A87]"
            >
              Manage Stock →
            </button>
          </div>
          <div className="space-y-1.5">
            {lowItems.map((it) => (
              <div key={it.sku} className="flex justify-between text-caption">
                <span className="font-semibold text-[#1F1B18]">{it.name}</span>
                <span className="text-[#9A3412] font-bold">
                  {it.stock_qty} {it.unit} left (Min {it.reorder_level})
                </span>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Staff Counter Activity */}
      <section>
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-label-md font-bold text-on-surface">Counter Staff Activity</h2>
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            className="text-caption font-bold text-primary"
          >
            Full Ledger →
          </button>
        </div>
        <EntryFeedList entries={entries} approvals={approvals} maxVisible={5} />
      </section>
    </AppShell>
  );
};
