import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

/**
 * Owner Notification & Approvals Hub (/owner/approvals)
 * Combines Ledger credit-limit approvals and Stock reorder purchase-order approvals
 * on one page, with dedicated All / Ledger Approvals / Stock Approvals separation.
 */
export const OwnerApprovalsHubScreen: React.FC = () => {
  const { token, user, approvals, poDrafts, refreshDashboard } = useApp();
  const navigate = useNavigate();
  const [tab, setTab] = useState<"all" | "ledger" | "stock">("all");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const pendingLedger = approvals.filter((a) => a.status === "pending");
  const resolvedLedger = approvals.filter((a) => a.status !== "pending");
  const pendingStock = poDrafts.filter((p) => p.status === "draft_pending_owner_approval");
  const resolvedStock = poDrafts.filter((p) => p.status !== "draft_pending_owner_approval");
  const totalPending = pendingLedger.length + pendingStock.length;

  const decideLedger = async (approvalId: string, approve: boolean) => {
    setBusyId(approvalId);
    setBanner(null);
    try {
      await apiFetch(`/api/approvals/${approvalId}/decide`, token, {
        method: "POST",
        body: JSON.stringify({
          approve,
          note: approve ? "Approved in Owner Notification Center" : "Rejected by Owner",
        }),
      });
      setBanner(
        approve
          ? "Ledger entry approved! Balance updated and GST invoice PDF generated."
          : "Ledger credit request rejected."
      );
      await refreshDashboard();
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Could not process ledger approval");
    } finally {
      setBusyId(null);
    }
  };

  const decideStockPo = async (poId: string, approve: boolean) => {
    setBusyId(poId);
    setBanner(null);
    try {
      await apiFetch(`/api/purchase-orders/${poId}/decide`, token, {
        method: "POST",
        body: JSON.stringify({
          approve,
          note: approve ? "Approved stock reorder" : "Rejected stock order",
        }),
      });
      setBanner(
        approve
          ? "Stock Purchase Order approved and marked ready for supplier dispatch."
          : "Stock Purchase Order rejected."
      );
      await refreshDashboard();
    } catch (err) {
      setBanner(err instanceof Error ? err.message : "Could not process stock approval");
    } finally {
      setBusyId(null);
    }
  };

  const showLedger = tab === "all" || tab === "ledger";
  const showStock = tab === "all" || tab === "stock";

  return (
    <AppShell subtitle="Owner Notifications & Approvals">
      <div className="space-y-4">
        {/* Top Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => navigate("/owner")}
              className="w-10 h-10 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] flex items-center justify-center shadow-sm"
              aria-label="Back to Owner Console"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md font-bold text-[#1F1B18]">Approvals Inbox</h1>
              <p className="text-caption text-[#6B6257]">
                Ledger &amp; Stock approvals requiring Owner decision
              </p>
            </div>
          </div>
          <span className="px-3 py-1 rounded-full bg-[#C2410C] text-white text-caption font-bold">
            {totalPending} Pending
          </span>
        </div>

        {user?.role !== "owner" && (
          <div className="p-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
            Viewing as Staff. Switch to <strong>Owner</strong> in the top bar to Approve or Reject.
          </div>
        )}

        {/* Filter Tabs: All vs Ledger Approval List vs Stock Approval List */}
        <div className="grid grid-cols-3 gap-2 bg-[#F9F3EA] p-1.5 rounded-2xl border border-[#DFD9D1] shadow-sm">
          <button
            type="button"
            onClick={() => setTab("all")}
            className={`h-10 rounded-xl text-caption font-bold transition-colors ${
              tab === "all" ? "bg-[#2E3A87] text-white" : "text-[#4A433B] hover:bg-[#F9F3EA]"
            }`}
          >
            All ({totalPending})
          </button>
          <button
            type="button"
            onClick={() => setTab("ledger")}
            className={`h-10 rounded-xl text-caption font-bold transition-colors ${
              tab === "ledger" ? "bg-[#2E3A87] text-white" : "text-[#4A433B] hover:bg-[#F9F3EA]"
            }`}
          >
            Ledger ({pendingLedger.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("stock")}
            className={`h-10 rounded-xl text-caption font-bold transition-colors ${
              tab === "stock" ? "bg-[#C2410C] text-white" : "text-[#4A433B] hover:bg-[#F9F3EA]"
            }`}
          >
            Stock ({pendingStock.length})
          </button>
        </div>

        {banner && (
          <div className="p-3 rounded-xl bg-[#E8EBF7] border border-[#6C7AC9] text-[#2E3A87] text-caption font-bold">
            {banner}
          </div>
        )}

        {/* LEDGER APPROVAL LIST */}
        {showLedger && (
          <section className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-label-md font-bold text-[#2E3A87] uppercase tracking-wider flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[18px]">menu_book</span>
                <span>Ledger Approval List</span>
              </h2>
              <span className="px-2 py-0.5 rounded-full bg-[#E8EBF7] text-[#2E3A87] text-[11px] font-bold">
                {pendingLedger.length} pending
              </span>
            </div>

            {pendingLedger.length === 0 ? (
              <div className="p-4 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-caption text-[#6B6257] text-center">
                No pending credit-limit ledger approvals.
              </div>
            ) : (
              pendingLedger.map((apr) => (
                <div
                  key={apr.approval_id}
                  className="bg-[#F9F3EA] rounded-2xl p-4 border-2 border-[#C2410C] shadow-sm space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="px-2 py-0.5 rounded-full bg-[#FDE8D7] text-[#9A3412] text-[10px] font-bold uppercase">
                        Ledger Over Limit (+{formatRupees(apr.over_limit_paise)})
                      </span>
                      <h3 className="text-bilingual-primary font-bold text-[#1F1B18] mt-1">
                        {apr.party_name}
                      </h3>
                      <p className="text-caption text-[#6B6257]">{apr.reason}</p>
                    </div>
                    <span className="text-headline-md font-bold text-[#2E3A87] shrink-0">
                      {formatRupees(apr.amount_paise)}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2">
                    <button
                      type="button"
                      disabled={busyId === apr.approval_id}
                      onClick={() => void decideLedger(apr.approval_id, true)}
                      className="h-10 rounded-xl bg-[#2E3A87] text-white text-caption font-bold"
                    >
                      Approve
                    </button>
                    <button
                      type="button"
                      disabled={busyId === apr.approval_id}
                      onClick={() => void decideLedger(apr.approval_id, false)}
                      className="h-10 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-bold"
                    >
                      Reject
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate(`/approvals/${apr.approval_id}`)}
                      className="h-10 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] text-caption font-bold"
                    >
                      Details →
                    </button>
                  </div>
                </div>
              ))
            )}
          </section>
        )}

        {/* STOCK APPROVAL LIST */}
        {showStock && (
          <section className="space-y-2.5 pt-1">
            <div className="flex items-center justify-between">
              <h2 className="text-label-md font-bold text-[#9A3412] uppercase tracking-wider flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[18px]">inventory_2</span>
                <span>Stock Approval List</span>
              </h2>
              <span className="px-2 py-0.5 rounded-full bg-[#FDE8D7] text-[#9A3412] text-[11px] font-bold">
                {pendingStock.length} pending
              </span>
            </div>

            {pendingStock.length === 0 ? (
              <div className="p-4 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-caption text-[#6B6257] text-center">
                No pending stock purchase-order approvals.
              </div>
            ) : (
              pendingStock.map((po) => (
                <div
                  key={po.po_id}
                  className="bg-[#F9F3EA] rounded-2xl p-4 border-2 border-[#2E3A87] shadow-sm space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="px-2 py-0.5 rounded-full bg-[#E8EBF7] text-[#2E3A87] text-[10px] font-bold uppercase">
                        Stock Purchase Order
                      </span>
                      <h3 className="text-bilingual-primary font-bold text-[#1F1B18] mt-1">
                        {po.item_name}
                      </h3>
                      <p className="text-caption text-[#6B6257]">
                        Supplier: <strong>{po.supplier_name}</strong>
                      </p>
                      <p className="text-[11px] text-[#6B6257] mt-0.5">{po.message_text}</p>
                    </div>
                    <span className="px-2.5 py-1 rounded-xl bg-[#E8EBF7] text-[#2E3A87] text-caption font-bold shrink-0">
                      {po.qty} {po.unit}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      disabled={busyId === po.po_id}
                      onClick={() => void decideStockPo(po.po_id, true)}
                      className="h-10 rounded-xl bg-[#2E3A87] text-white text-caption font-bold"
                    >
                      Approve Stock Order
                    </button>
                    <button
                      type="button"
                      disabled={busyId === po.po_id}
                      onClick={() => void decideStockPo(po.po_id, false)}
                      className="h-10 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-bold"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))
            )}
          </section>
        )}

        {/* Recent Decision History */}
        {(resolvedLedger.length > 0 || resolvedStock.length > 0) && (
          <section className="space-y-2 pt-2">
            <h2 className="text-caption font-bold uppercase tracking-wider text-[#6B6257]">
              Recent Decisions
            </h2>
            {showLedger &&
              resolvedLedger.slice(0, 4).map((a) => (
                <div
                  key={a.approval_id}
                  className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-xl p-3 flex items-center justify-between"
                >
                  <div>
                    <p className="text-caption font-bold text-[#1F1B18]">
                      Ledger: {a.party_name} ({formatRupees(a.amount_paise)})
                    </p>
                    <p className="text-[11px] text-[#6B6257]">{a.decision_note || a.reason}</p>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                      a.status === "approved"
                        ? "bg-[#E8EBF7] text-[#2E3A87]"
                        : "bg-[#FDE8D7] text-[#9A3412]"
                    }`}
                  >
                    {a.status}
                  </span>
                </div>
              ))}
            {showStock &&
              resolvedStock.slice(0, 4).map((po) => (
                <div
                  key={po.po_id}
                  className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-xl p-3 flex items-center justify-between"
                >
                  <div>
                    <p className="text-caption font-bold text-[#1F1B18]">
                      Stock: {po.item_name} ({po.qty} {po.unit})
                    </p>
                    <p className="text-[11px] text-[#6B6257]">{po.supplier_name}</p>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                      po.status === "approved"
                        ? "bg-[#E8EBF7] text-[#2E3A87]"
                        : "bg-[#FDE8D7] text-[#9A3412]"
                    }`}
                  >
                    {po.status}
                  </span>
                </div>
              ))}
          </section>
        )}
      </div>
    </AppShell>
  );
};
