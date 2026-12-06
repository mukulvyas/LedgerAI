import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { motion } from "framer-motion";
import { AppShell } from "../components/AppShell";
import { CountUpRupees } from "../components/CountUpAmount";
import { EntryFeedList } from "../components/EntryCards";
import { APP_NAME, TAGLINE } from "../config/brand";
import {
  InvoiceRecordItem,
  ItemRecord,
  LedgerEntryRecord,
  PartyRecord,
  apiFetch,
  downloadProtectedPdf,
  formatRupees,
} from "../state/api";
import { useApp } from "../state/AppContext";

interface ManualLineDraft {
  sku: string;
  qty: string;
}

interface ManualEntryResponse {
  status: "committed" | "needs_owner_approval";
  proposal?: { policy_reason?: string; total_display?: string };
  entry?: { entry_id: string; party_name: string; total_display?: string };
}

/**
 * Clean mobile-friendly Manual Ledger Entry sheet supporting:
 * - Existing customer OR creating a new customer (with OPTIONAL WhatsApp/phone number)
 * - Credit (Udhaar), Cash Sale, or Payment In
 * - Multi-item selection with live total calculation & G4 owner-approval handling
 */
const ManualEntryModal: React.FC<{
  open: boolean;
  onClose: () => void;
  lockedParty?: PartyRecord | null;
  onSaved?: () => Promise<void> | void;
}> = ({ open, onClose, lockedParty = null, onSaved }) => {
  const { token, parties, items, refreshDashboard } = useApp();
  const [txnType, setTxnType] = useState<"credit_sale" | "cash_sale" | "payment_received">(
    "credit_sale"
  );
  const [customerMode, setCustomerMode] = useState<"existing" | "new">(
    lockedParty || parties.length > 0 ? "existing" : "new"
  );
  const [selectedPartyId, setSelectedPartyId] = useState<string>(
    lockedParty?.party_id || parties[0]?.party_id || ""
  );
  const [newCustomerName, setNewCustomerName] = useState("");
  const [whatsappPhone, setWhatsappPhone] = useState(lockedParty?.phone || "");
  const [sendWhatsapp, setSendWhatsapp] = useState(Boolean(lockedParty?.phone));
  const [lines, setLines] = useState<ManualLineDraft[]>(() => [
    { sku: items[0]?.sku || "", qty: "1" },
  ]);
  const [paymentRupees, setPaymentRupees] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setErrorMsg(null);
    setNoticeMsg(null);
    if (lockedParty) {
      setCustomerMode("existing");
      setSelectedPartyId(lockedParty.party_id);
      setWhatsappPhone(lockedParty.phone || "");
      setSendWhatsapp(Boolean(lockedParty.phone));
    } else if (!selectedPartyId && parties[0]) {
      setSelectedPartyId(parties[0].party_id);
    }
    if (lines.length === 1 && !lines[0].sku && items[0]) {
      setLines([{ sku: items[0].sku, qty: "1" }]);
    }
  }, [open, lockedParty, parties, items]);

  if (!open) return null;

  const selectedPartyObj =
    lockedParty || parties.find((p) => p.party_id === selectedPartyId) || null;
  const effectivePhone =
    customerMode === "new"
      ? whatsappPhone.trim()
      : (whatsappPhone.trim() || selectedPartyObj?.phone || "");

  const itemsBySku: Record<string, ItemRecord> = Object.fromEntries(
    items.map((it) => [it.sku, it])
  );
  const estimatedPaise =
    txnType === "payment_received"
      ? Math.round((Number(paymentRupees) || 0) * 100)
      : lines.reduce((acc, ln) => {
          const item = itemsBySku[ln.sku];
          const q = Number(ln.qty) || 0;
          if (!item || q <= 0) return acc;
          const base = Math.round(item.price_paise * q);
          const gst = Math.round((base * item.gst_rate_bps) / 10000);
          return acc + base + gst;
        }, 0);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setNoticeMsg(null);
    if (customerMode === "new" && !newCustomerName.trim()) {
      setErrorMsg("Enter a customer name.");
      return;
    }
    if (customerMode === "existing" && !selectedPartyId) {
      setErrorMsg("Select a customer or switch to New Customer.");
      return;
    }
    if (txnType === "payment_received" && (Number(paymentRupees) || 0) <= 0) {
      setErrorMsg("Enter a payment amount greater than zero.");
      return;
    }
    const cleanLines = lines
      .filter((ln) => ln.sku && (Number(ln.qty) || 0) > 0)
      .map((ln) => ({ sku: ln.sku, qty: Number(ln.qty) }));
    if (txnType !== "payment_received" && cleanLines.length === 0) {
      setErrorMsg("Add at least one item with a valid quantity.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch<ManualEntryResponse>("/api/ledger/manual", token, {
        method: "POST",
        body: JSON.stringify({
          party_id: customerMode === "existing" ? selectedPartyId : null,
          new_party_name: customerMode === "new" ? newCustomerName.trim() : "",
          new_party_phone: customerMode === "new" ? whatsappPhone.trim() : "",
          whatsapp_phone: whatsappPhone.trim(),
          txn_type: txnType,
          lines: txnType === "payment_received" ? [] : cleanLines,
          payment_amount_paise:
            txnType === "payment_received" ? Math.round(Number(paymentRupees) * 100) : null,
          send_whatsapp: Boolean(sendWhatsapp && effectivePhone),
        }),
      });
      await refreshDashboard();
      if (onSaved) await onSaved();
      if (res.status === "needs_owner_approval") {
        setNoticeMsg(
          res.proposal?.policy_reason ||
            "Credit limit exceeded — sent to Owner for approval before saving."
        );
        return;
      }
      setNewCustomerName("");
      if (!lockedParty) setWhatsappPhone("");
      setPaymentRupees("");
      setLines([{ sku: items[0]?.sku || "", qty: "1" }]);
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not save entry");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex items-end sm:items-center justify-center p-0 sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Manual Ledger Entry"
    >
      <div className="w-full max-w-[440px] max-h-[90vh] overflow-y-auto rounded-t-[24px] sm:rounded-[24px] bg-surface-container-lowest border border-surface-dim shadow-2xl p-4 space-y-3.5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-headline-md font-bold text-on-surface">New Manual Entry</h2>
            <p className="text-[11px] text-on-surface-variant">
              WhatsApp / phone number is optional
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close manual entry"
            className="w-9 h-9 rounded-full bg-surface-container-low border border-surface-dim flex items-center justify-center text-on-surface-variant"
          >
            <span className="material-symbols-outlined text-[20px]">close</span>
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
          {/* Transaction Type */}
          <div className="grid grid-cols-3 gap-1.5 bg-surface-container-low p-1 rounded-xl border border-surface-dim">
            {[
              { id: "credit_sale" as const, label: "Credit (Udhaar)" },
              { id: "cash_sale" as const, label: "Cash Sale" },
              { id: "payment_received" as const, label: "Payment In" },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTxnType(t.id)}
                className={`min-h-[38px] px-2 rounded-lg text-[11px] font-bold transition-colors ${
                  txnType === t.id
                    ? "bg-primary text-on-primary shadow-sm"
                    : "text-on-surface-variant"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Customer Selector or New Customer */}
          {!lockedParty && (
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setCustomerMode("existing")}
                className={`flex-1 min-h-[38px] rounded-xl text-caption font-bold border ${
                  customerMode === "existing"
                    ? "bg-primary-fixed text-primary border-primary/30"
                    : "bg-surface text-on-surface-variant border-surface-dim"
                }`}
              >
                Existing Customer
              </button>
              <button
                type="button"
                onClick={() => {
                  setCustomerMode("new");
                  setWhatsappPhone("");
                }}
                className={`flex-1 min-h-[38px] rounded-xl text-caption font-bold border ${
                  customerMode === "new"
                    ? "bg-primary-fixed text-primary border-primary/30"
                    : "bg-surface text-on-surface-variant border-surface-dim"
                }`}
              >
                + New Customer
              </button>
            </div>
          )}

          {customerMode === "existing" ? (
            lockedParty ? (
              <div className="px-3 py-2.5 rounded-xl bg-surface-container-low border border-surface-dim flex items-center justify-between">
                <span className="text-label-md font-bold text-on-surface">{lockedParty.name}</span>
                <span className="text-[11px] text-on-surface-variant">
                  Due {formatRupees(lockedParty.outstanding_paise)}
                </span>
              </div>
            ) : (
              <select
                value={selectedPartyId}
                onChange={(e) => {
                  setSelectedPartyId(e.target.value);
                  const found = parties.find((p) => p.party_id === e.target.value);
                  setWhatsappPhone(found?.phone || "");
                  setSendWhatsapp(Boolean(found?.phone));
                }}
                className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md text-on-surface"
              >
                {parties.map((p) => (
                  <option key={p.party_id} value={p.party_id}>
                    {p.name} ({formatRupees(p.outstanding_paise)} due)
                  </option>
                ))}
              </select>
            )
          ) : (
            <input
              type="text"
              value={newCustomerName}
              onChange={(e) => setNewCustomerName(e.target.value)}
              placeholder="Customer name (required)"
              className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md"
            />
          )}

          {/* Optional WhatsApp / Phone Number */}
          <div>
            <label className="block text-[11px] font-semibold text-on-surface-variant mb-1">
              WhatsApp / Phone Number (Optional)
            </label>
            <input
              type="tel"
              value={whatsappPhone}
              onChange={(e) => {
                setWhatsappPhone(e.target.value);
                if (e.target.value.trim()) setSendWhatsapp(true);
              }}
              placeholder="Leave blank if no number, or +91 98..."
              className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md"
            />
          </div>

          {/* Items or Payment Amount */}
          {txnType === "payment_received" ? (
            <div>
              <label className="block text-[11px] font-semibold text-on-surface-variant mb-1">
                Payment Amount (₹)
              </label>
              <input
                type="number"
                min="1"
                step="any"
                value={paymentRupees}
                onChange={(e) => setPaymentRupees(e.target.value)}
                placeholder="e.g. 500"
                className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md font-bold"
              />
            </div>
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-[11px] font-semibold text-on-surface-variant">
                  Items &amp; Quantity
                </label>
                <button
                  type="button"
                  onClick={() =>
                    setLines((prev) => [...prev, { sku: items[0]?.sku || "", qty: "1" }])
                  }
                  className="text-[11px] font-bold text-primary"
                >
                  + Add item
                </button>
              </div>
              {lines.map((ln, idx) => (
                <div key={idx} className="flex items-center gap-2">
                  <select
                    value={ln.sku}
                    onChange={(e) =>
                      setLines((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, sku: e.target.value } : row))
                      )
                    }
                    className="flex-1 min-w-0 h-11 px-2.5 rounded-xl bg-surface border border-surface-dim text-caption font-medium"
                  >
                    {items.map((it) => (
                      <option key={it.sku} value={it.sku}>
                        {it.name} ({formatRupees(it.price_paise)}/{it.unit})
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min="0.1"
                    step="0.5"
                    value={ln.qty}
                    onChange={(e) =>
                      setLines((prev) =>
                        prev.map((row, i) => (i === idx ? { ...row, qty: e.target.value } : row))
                      )
                    }
                    aria-label="Quantity"
                    className="w-20 h-11 px-2.5 rounded-xl bg-surface border border-surface-dim text-body-md font-bold text-center"
                  />
                  {lines.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                      aria-label="Remove item"
                      className="w-9 h-11 rounded-xl text-coral-deep flex items-center justify-center"
                    >
                      <span className="material-symbols-outlined text-[18px]">delete</span>
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}

          <label className="flex items-center gap-2 text-caption text-on-surface-variant pt-0.5">
            <input
              type="checkbox"
              checked={Boolean(sendWhatsapp && effectivePhone)}
              disabled={!effectivePhone}
              onChange={(e) => setSendWhatsapp(e.target.checked)}
              className="rounded border-surface-dim"
            />
            <span>
              {effectivePhone
                ? `Send WhatsApp bill to ${effectivePhone}`
                : "No WhatsApp number — saves entry & PDF only"}
            </span>
          </label>

          {errorMsg && (
            <div className="p-2.5 rounded-xl bg-coral-soft border border-coral-border text-coral-deep text-caption font-semibold">
              {errorMsg}
            </div>
          )}
          {noticeMsg && (
            <div className="p-3 rounded-xl bg-marigold-soft border border-marigold-border text-marigold-deep text-caption font-semibold space-y-2">
              <p>{noticeMsg}</p>
              <button
                type="button"
                onClick={onClose}
                className="px-3 py-1.5 rounded-full bg-surface-container-lowest text-on-surface text-[11px] font-bold border border-surface-dim"
              >
                Done
              </button>
            </div>
          )}

          <div className="flex items-center justify-between pt-1 border-t border-surface-dim">
            <div>
              <span className="text-[10px] uppercase tracking-wider text-on-surface-variant font-semibold block">
                Total
              </span>
              <span className="text-headline-md font-extrabold text-primary">
                {formatRupees(estimatedPaise)}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="min-h-[44px] px-4 rounded-full bg-surface-container-low border border-surface-dim text-label-md font-bold"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="min-h-[44px] px-5 rounded-full bg-primary text-on-primary text-label-md font-bold shadow-md disabled:opacity-60"
              >
                {submitting ? "Saving..." : "Save Entry"}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};

/**
 * Stitch Screen 10: Ledger (/ledger)
 * Exact visual layout of Stitch ba8cf411b253438d841354b8333f8591:
 * - Clean Header + round Download button
 * - Pill search input with circular light-indigo Mic icon inside right
 * - Horizontal Filter Chips (All N, Credit due N, Settled N)
 * - Clean Summary Highlight Card (NOT dark gradient!) with right wallet pill & inner reminder strip
 * - Active Accounts header + Sort toggle
 * - Soft rounded-[18px] Customer Cards: circular avatar, Name/address on left, Currency + single pill badge on right, subtle footer row (bills/status + single Send Reminder / Review / View Ledger button)
 * - Sticky pill Add New Customer CTA
 */
export const LedgerScreen: React.FC = () => {
  const {
    dict,
    token,
    parties,
    approvals,
    refreshDashboard,
    setVoiceSheetOpen,
    startVoiceSession,
  } = useApp();
  const navigate = useNavigate();
  const [filter, setFilter] = useState<"all" | "due" | "settled">("all");
  const [sortHigh, setSortHigh] = useState(true);
  const [query, setQuery] = useState("");
  const [adding, setAdding] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [newAddress, setNewAddress] = useState("");

  const totalDue = parties.reduce((acc, p) => acc + Math.max(0, p.outstanding_paise), 0);
  const dueCount = parties.filter((p) => p.outstanding_paise > 0).length;
  const settledCount = parties.filter((p) => p.outstanding_paise <= 0).length;
  const pendingByParty = new Set(
    approvals.filter((a) => a.status === "pending").map((a) => a.party_id)
  );

  const filtered = parties
    .filter((p) => {
      if (filter === "due" && p.outstanding_paise <= 0) return false;
      if (filter === "settled" && p.outstanding_paise > 0) return false;
      if (query.trim()) {
        const q = query.toLowerCase();
        return p.name.toLowerCase().includes(q) || p.phone.includes(q);
      }
      return true;
    })
    .sort((a, b) =>
      sortHigh ? b.outstanding_paise - a.outstanding_paise : a.name.localeCompare(b.name)
    );

  const handleAddCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    await apiFetch("/api/parties", token, {
      method: "POST",
      body: JSON.stringify({ name: newName, phone: newPhone, address: newAddress }),
    });
    setNewName("");
    setNewPhone("");
    setNewAddress("");
    setAdding(false);
    await refreshDashboard();
  };

  return (
    <AppShell subtitle={dict.nav.ledger}>
      <div className="space-y-4">
        {/* Screen Header & Title Context */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-headline-lg text-on-surface font-bold tracking-tight">
              {dict.ledger.title}
            </h1>
            <p className="text-caption text-on-surface-variant font-medium mt-0.5">
              {dict.ledger.subtitle}
            </p>
          </div>
          {parties[0] && (
            <button
              type="button"
              onClick={() => navigate(`/ledger/${parties[0].party_id}/statement`)}
              aria-label="Export Ledger PDF"
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim shadow-sm flex items-center justify-center text-primary active:scale-95 transition-transform"
            >
              <span className="material-symbols-outlined text-[20px]">download</span>
            </button>
          )}
        </div>

        {/* Pill Search Bar with Circular Mic Input */}
        <div className="relative flex items-center">
          <div className="absolute left-4 text-on-surface-variant flex items-center pointer-events-none">
            <span className="material-symbols-outlined text-[22px]">search</span>
          </div>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={dict.ledger.searchPlaceholder}
            className="w-full h-14 pl-12 pr-14 rounded-full bg-surface-container-lowest border border-surface-dim text-on-surface text-label-md shadow-sm focus:outline-none placeholder:text-on-surface-variant/70"
          />
          <button
            type="button"
            onClick={() => {
              setVoiceSheetOpen(true);
              void startVoiceSession();
            }}
            aria-label="Voice search customer"
            className="absolute right-1.5 w-11 h-11 rounded-full bg-primary-fixed flex items-center justify-center text-primary active:scale-95 transition-transform"
          >
            <span className="material-symbols-outlined text-[20px]">mic</span>
          </button>
        </div>

        {/* Filter Chips Row */}
        <div className="flex items-center gap-2 overflow-x-auto py-0.5">
          {[
            { key: "all" as const, label: dict.ledger.all, count: parties.length },
            { key: "due" as const, label: dict.ledger.creditDue, count: dueCount },
            { key: "settled" as const, label: dict.ledger.settled, count: settledCount },
          ].map((tab) => {
            const active = filter === tab.key;
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setFilter(tab.key)}
                className={`shrink-0 px-4 py-2 rounded-full text-label-md shadow-sm flex items-center gap-1.5 border transition-all ${
                  active
                    ? "bg-primary text-on-primary border-primary"
                    : "bg-surface-container-lowest text-on-surface-variant border-surface-dim"
                }`}
              >
                <span>{tab.label}</span>
                <span
                  className={`px-2 py-0.5 rounded-full text-caption ${
                    active
                      ? "bg-white/20 text-on-primary"
                      : "bg-surface-container-low text-on-surface"
                  }`}
                >
                  {tab.count}
                </span>
              </button>
            );
          })}
        </div>

        {/* Summary Highlight Card */}
        <div className="bg-surface-container-lowest border border-surface-dim rounded-[24px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col">
          <div className="flex items-center justify-between">
            <span className="text-caption font-bold text-on-surface-variant uppercase tracking-wider">
              {dict.ledger.totalCreditDue}
            </span>
            <span className="w-9 h-9 rounded-full bg-primary-fixed flex items-center justify-center text-primary">
              <span className="material-symbols-outlined text-[20px]">account_balance_wallet</span>
            </span>
          </div>
          <div className="mt-1.5">
            <CountUpRupees
              paise={totalDue}
              className="text-display-currency text-primary font-bold tracking-tight"
            />
          </div>
          <div className="mt-3 flex items-center gap-2 text-on-surface-variant bg-surface-container-low px-3 py-2.5 rounded-xl">
            <span className="material-symbols-outlined text-marigold-deep text-[18px]">
              notifications_active
            </span>
            <p className="text-caption text-on-surface font-medium leading-tight">
              Due from {dueCount} {dueCount === 1 ? "customer" : "customers"} · Reminders ready
            </p>
          </div>
        </div>

        {/* Customer Ledger List */}
        <div className="flex flex-col space-y-3">
          <div className="flex items-center justify-between px-1">
            <span className="text-caption font-bold text-on-surface-variant uppercase tracking-wider">
              Active accounts ({filtered.length})
            </span>
            <button
              type="button"
              onClick={() => setSortHigh((s) => !s)}
              className="min-h-[48px] px-2 text-caption text-primary font-bold"
            >
              Sort: {sortHigh ? "Highest due" : "Name A–Z"}
            </button>
          </div>

          {filtered.map((p) => {
            const hasPending = pendingByParty.has(p.party_id);
            const overLimit = p.outstanding_paise > p.credit_limit_paise;
            const isSettled = p.outstanding_paise <= 0;
            const limitPaise = Math.max(1, p.credit_limit_paise);
            const duePaise = Math.max(0, p.outstanding_paise);
            const pct = isSettled ? 0 : Math.min(100, Math.round((duePaise / limitPaise) * 100));
            const isRedBar = overLimit || pct >= 85;
            const isAmberBar = !isSettled && !isRedBar && pct >= 55;

            const barTrackClass = isSettled
              ? "bg-money-soft"
              : isRedBar
                ? "bg-coral-soft"
                : isAmberBar
                  ? "bg-marigold-soft"
                  : "bg-money-soft";
            const barFillClass = isSettled
              ? "bg-money"
              : isRedBar
                ? "bg-coral"
                : isAmberBar
                  ? "bg-marigold"
                  : "bg-money";
            const barTextClass = isSettled
              ? "text-money"
              : isRedBar
                ? "text-coral-deep"
                : isAmberBar
                  ? "text-marigold-deep"
                  : "text-money";

            const initials = p.name
              .split(" ")
              .map((w) => w[0])
              .join("")
              .slice(0, 2)
              .toUpperCase();

            return (
              <div
                key={p.party_id}
                onClick={() => navigate(`/ledger/${p.party_id}`)}
                className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-4 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col gap-3 cursor-pointer transition-transform active:scale-[0.99]"
              >
                <div className="flex items-start justify-between gap-2.5">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`w-12 h-12 rounded-full flex items-center justify-center text-body-md font-bold shrink-0 ${
                        hasPending || isRedBar
                          ? "bg-coral-soft text-coral-deep"
                          : isSettled
                            ? "bg-money-soft text-money"
                            : isAmberBar
                              ? "bg-marigold-soft text-marigold-deep"
                              : "bg-primary-fixed text-primary"
                      }`}
                    >
                      {initials}
                    </div>
                    <div className="flex flex-col min-w-0">
                      <h3 className="text-bilingual-primary text-on-surface font-bold truncate">
                        {p.name}
                      </h3>
                      <span className="text-caption text-on-surface-variant truncate">
                        {p.address || "Market Road"}
                      </span>
                    </div>
                  </div>
                  <div className="flex flex-col items-end shrink-0">
                    <span
                      className={`text-headline-md font-bold ${
                        isSettled ? "text-money" : isRedBar ? "text-coral-deep" : "text-on-surface"
                      }`}
                    >
                      {formatRupees(p.outstanding_paise)}
                    </span>
                    <span
                      className={`mt-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold flex items-center gap-1 ${
                        hasPending || isRedBar
                          ? "bg-coral-soft text-coral-deep"
                          : isSettled
                            ? "bg-money-soft text-money"
                            : isAmberBar
                              ? "bg-marigold-soft text-marigold-deep"
                              : "bg-primary-fixed text-primary"
                      }`}
                    >
                      {isSettled && (
                        <span className="material-symbols-outlined text-[13px]">check_circle</span>
                      )}
                      <span>
                        {hasPending
                          ? "Needs approval"
                          : overLimit
                            ? "Over limit"
                            : isSettled
                              ? dict.ledger.settled
                              : dict.ledger.creditDue}
                      </span>
                    </span>
                  </div>
                </div>

                {/* Credit-Limit Progress Bar (Green / Amber / Red) */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-[11px] font-semibold">
                    <span className={barTextClass}>
                      {isSettled
                        ? "No pending dues"
                        : overLimit
                          ? `Over ${formatRupees(limitPaise)} limit`
                          : `${pct}% of credit limit used`}
                    </span>
                    <span className="text-on-surface-variant">
                      Limit {formatRupees(limitPaise)}
                    </span>
                  </div>
                  <div className={`w-full h-2.5 rounded-full overflow-hidden ${barTrackClass}`}>
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${barFillClass}`}
                      style={{ width: `${isSettled ? 0 : Math.max(6, pct)}%` }}
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-1">
                  <span className="text-caption text-on-surface-variant flex items-center gap-1">
                    <span className="material-symbols-outlined text-[15px]">
                      {isSettled ? "done_all" : hasPending ? "schedule" : "history"}
                    </span>
                    <span>
                      {isSettled
                        ? "All settled"
                        : hasPending
                          ? "Owner check pending"
                          : "Tap for history"}
                    </span>
                  </span>

                  <div className="flex items-center gap-2 shrink-0">
                    {hasPending && (
                      <motion.button
                        whileTap={{ scale: 0.96 }}
                        type="button"
                        onClick={(ev) => {
                          ev.stopPropagation();
                          navigate("/owner/approvals");
                        }}
                        className="min-h-[48px] px-4 rounded-full bg-coral-soft border border-coral-border text-coral-deep text-caption font-bold flex items-center gap-1.5"
                      >
                        <span className="material-symbols-outlined text-[16px]">verified</span>
                        <span>Review</span>
                      </motion.button>
                    )}

                    {isSettled ? (
                      <span className="min-h-[48px] px-2 flex items-center text-caption text-primary font-bold">
                        View ledger →
                      </span>
                    ) : (
                      <motion.button
                        whileTap={{ scale: 0.96 }}
                        type="button"
                        onClick={(ev) => {
                          ev.stopPropagation();
                          navigate(`/ledger/${p.party_id}/share`);
                        }}
                        className="min-h-[48px] px-4 rounded-full bg-primary-fixed border border-primary-fixed-dim text-primary text-caption font-bold flex items-center gap-1.5"
                      >
                        <span className="material-symbols-outlined text-[17px]">chat</span>
                        <span>Remind</span>
                      </motion.button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Add New Customer */}
        {adding ? (
          <form
            onSubmit={(e) => void handleAddCustomer(e)}
            className="p-4 rounded-[18px] bg-surface-container-lowest border border-surface-dim shadow-sm space-y-2.5"
          >
            <p className="text-label-md font-bold text-primary">Add New Customer</p>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Customer name"
              className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim"
            />
            <input
              type="tel"
              value={newPhone}
              onChange={(e) => setNewPhone(e.target.value)}
              placeholder="WhatsApp / phone (optional, +91 98...)"
              className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim"
            />
            <input
              type="text"
              value={newAddress}
              onChange={(e) => setNewAddress(e.target.value)}
              placeholder="Shop / Market address (optional)"
              className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim"
            />
            <div className="flex gap-2">
              <button
                type="submit"
                className="flex-1 h-11 rounded-full bg-primary text-on-primary text-label-md font-bold"
              >
                Save Customer
              </button>
              <button
                type="button"
                onClick={() => setAdding(false)}
                className="px-4 h-11 rounded-full bg-surface-container-low border border-surface-dim text-label-md font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="pt-2 grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setManualOpen(true)}
              className="h-14 rounded-full bg-primary text-on-primary text-label-md font-bold shadow-lg flex items-center justify-center gap-1.5 px-3"
            >
              <span className="material-symbols-outlined text-[20px]">add_notes</span>
              <span>+ New Entry</span>
            </button>
            <button
              type="button"
              onClick={() => setAdding(true)}
              className="h-14 rounded-full bg-primary-fixed text-primary border border-primary-fixed-dim text-label-md font-bold shadow-sm flex items-center justify-center gap-1.5 px-3"
            >
              <span className="material-symbols-outlined text-[20px]">person_add</span>
              <span>{dict.ledger.addCustomer}</span>
            </button>
          </div>
        )}
      </div>
      <ManualEntryModal open={manualOpen} onClose={() => setManualOpen(false)} />
    </AppShell>
  );
};

/**
 * Stitch Screens 13 & 17: Customer Ledger Detail (/ledger/:partyId)
 * Matches Stitch 13 & 17 cleanly: Customer Header Bar (Call + Chat), Hero Balance Card
 * with warm amber limit warning / indigo limit safe banner & WhatsApp Bill / Read Balance bar,
 * dual + Payment In & - Add Credit pill triggers, 3 Bento Stats cards, Filter Pills Bar,
 * and clean Transaction History rows with What Happened, Receipt, and PDF actions.
 */
export const CustomerDetailScreen: React.FC = () => {
  const { partyId } = useParams();
  const { dict, token, parties, approvals, startVoiceSession } = useApp();
  const navigate = useNavigate();
  const [party, setParty] = useState<PartyRecord | null>(
    parties.find((p) => p.party_id === partyId) || null
  );
  const [entries, setEntries] = useState<LedgerEntryRecord[]>([]);
  const [txnFilter, setTxnFilter] = useState<"all" | "credit" | "paid">("all");
  const [manualOpen, setManualOpen] = useState(false);

  const loadPartyDetail = () => {
    if (!partyId) return Promise.resolve();
    return apiFetch<{ party: PartyRecord; entries: LedgerEntryRecord[] }>(`/api/parties/${partyId}`, token)
      .then((res) => {
        setParty(res.party);
        setEntries(res.entries);
      })
      .catch(() => {});
  };

  useEffect(() => {
    void loadPartyDetail();
  }, [partyId, token]);

  if (!party) {
    return (
      <AppShell subtitle="Customer">
        <div className="p-6 rounded-xl bg-surface-container-low border border-surface-dim text-center text-caption">
          Loading customer ledger...
        </div>
      </AppShell>
    );
  }

  const overLimit = party.outstanding_paise > party.credit_limit_paise;
  const cleanDigits = (party.phone || "+919845082190").replace(/[^\d]/g, "");
  const filteredEntries = entries.filter((e) => {
    if (txnFilter === "credit") return e.txn_type === "credit_sale";
    if (txnFilter === "paid") return e.txn_type === "payment_received";
    return true;
  });

  const handleSpeakBalance = () => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(
      new SpeechSynthesisUtterance(
        `${party.name} has a credit due balance of ${formatRupees(party.outstanding_paise)}. Credit limit is ${formatRupees(party.credit_limit_paise)}.`
      )
    );
  };

  return (
    <AppShell subtitle={party.name}>
      <div className="space-y-4">
        {/* Customer Header Bar */}
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => navigate("/ledger")}
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center shrink-0 shadow-sm"
              aria-label="Go back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div className="min-w-0">
              <div className="flex items-center gap-1">
                <h1 className="text-headline-md font-bold text-on-surface truncate">{party.name}</h1>
                <span className="material-symbols-outlined material-symbols-filled text-primary text-[18px]">
                  verified
                </span>
              </div>
              <p className="text-caption text-on-surface-variant truncate">
                #{party.party_id.slice(-6).toUpperCase()} • {party.address || "Market Road"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <a
              href={`tel:${party.phone || "+919845082190"}`}
              aria-label="Call Customer"
              className="w-9 h-9 rounded-full bg-surface-container-lowest border border-surface-dim text-primary flex items-center justify-center shadow-sm"
            >
              <span className="material-symbols-outlined text-[18px]">call</span>
            </a>
            <a
              href={`https://wa.me/${cleanDigits}`}
              target="_blank"
              rel="noopener noreferrer"
              aria-label="WhatsApp Chat"
              className="w-9 h-9 rounded-full bg-primary-fixed text-primary flex items-center justify-center shadow-sm"
            >
              <span className="material-symbols-outlined text-[18px]">chat</span>
            </a>
          </div>
        </div>

        {/* Hero Ledger Balance Card (Stitch 13/17) */}
        <div className="bg-surface-container-lowest border border-surface-dim rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-1.5 mb-1">
                <span className="text-caption uppercase tracking-wider text-on-surface-variant font-semibold">
                  {dict.ledger.creditDue}
                </span>
                <span className="w-1.5 h-1.5 rounded-full bg-secondary" />
                <span className="text-caption text-on-surface-variant">Net Balance</span>
              </div>
              <p className="text-display-currency text-primary font-extrabold tracking-tight">
                {formatRupees(party.outstanding_paise)}
              </p>
            </div>
            <div className="flex flex-col items-end">
              <div className="w-12 h-12 rounded-xl bg-primary-fixed text-primary font-bold flex items-center justify-center">
                {party.name.slice(0, 2).toUpperCase()}
              </div>
              <span className="text-[11px] text-on-surface-variant mt-1">Retailer</span>
            </div>
          </div>

          <div
            className={`p-3 rounded-lg flex items-center gap-2 ${
              overLimit
                ? "bg-secondary-fixed text-on-secondary-fixed"
                : "bg-primary-fixed text-on-primary-fixed"
            }`}
          >
            <span className="material-symbols-outlined text-[20px] shrink-0">
              {overLimit ? "warning" : "shield"}
            </span>
            <div className="flex-1 min-w-0">
              <p className="text-caption font-semibold leading-tight">
                {overLimit
                  ? `Credit limit exceeded • Limit ${formatRupees(party.credit_limit_paise)}`
                  : `Credit limit safe • Within ${formatRupees(party.credit_limit_paise)}`}
              </p>
              <p className="text-[11px] opacity-85 leading-tight mt-0.5">
                {overLimit
                  ? "Owner approval needed for credit over limit"
                  : "New credit entries allowed"}
              </p>
            </div>
            {overLimit && (
              <button
                type="button"
                onClick={() => navigate(`/ledger/${party.party_id}/payment`)}
                className="px-2.5 py-1 bg-surface-container-lowest text-on-surface rounded-full text-[11px] font-semibold shadow-sm shrink-0"
              >
                Settle
              </button>
            )}
          </div>

          <div className="pt-1 flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate(`/ledger/${party.party_id}/share`)}
              className="flex-1 min-h-[42px] px-3 rounded-full bg-surface-container-low border border-surface-dim text-primary flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">share</span>
              <span className="text-caption font-semibold">WhatsApp Bill</span>
            </button>
            <button
              type="button"
              onClick={handleSpeakBalance}
              className="flex-1 min-h-[42px] px-3 rounded-full bg-surface-container-low border border-surface-dim text-primary flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">volume_up</span>
              <span className="text-caption font-semibold">Read Balance</span>
            </button>
          </div>
        </div>

        {/* Primary Transaction Trigger Buttons (Stitch 13) */}
        <div className="grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={() => navigate(`/ledger/${party.party_id}/payment`)}
            className="min-h-[52px] px-3 rounded-full bg-primary text-on-primary flex items-center justify-center gap-2 shadow-md"
          >
            <span className="material-symbols-outlined text-[20px]">add_circle</span>
            <div className="flex flex-col text-left leading-tight">
              <span className="text-label-md font-bold">+ Payment In</span>
              <span className="text-[10px] text-on-primary-container">Record payment</span>
            </div>
          </button>
          <button
            type="button"
            onClick={() => setManualOpen(true)}
            className="min-h-[52px] px-3 rounded-full bg-secondary-fixed text-tertiary flex items-center justify-center gap-2 shadow-sm"
          >
            <span className="material-symbols-outlined text-[20px]">edit_note</span>
            <div className="flex flex-col text-left leading-tight">
              <span className="text-label-md font-bold">+ Manual Entry</span>
              <span className="text-[10px] text-on-surface-variant">Sale / Credit</span>
            </div>
          </button>
        </div>

        <button
          type="button"
          onClick={() => {
            void startVoiceSession();
            navigate("/listen");
          }}
          className="w-full min-h-[42px] px-4 rounded-full bg-primary-fixed/60 border border-primary-fixed-dim text-primary text-caption font-bold flex items-center justify-center gap-1.5"
        >
          <span className="material-symbols-outlined text-[18px]">mic</span>
          <span>Speak new entry by voice instead</span>
        </button>

        {/* Bento Metrics Row */}
        <div className="grid grid-cols-3 gap-2">
          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3 shadow-sm">
            <span className="text-[11px] text-on-surface-variant font-medium">Bills</span>
            <p className="text-headline-md font-bold text-on-surface my-0.5">{entries.length}</p>
            <span className="text-[10px] text-primary font-semibold">This month</span>
          </div>
          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3 shadow-sm">
            <span className="text-[11px] text-on-surface-variant font-medium">Last Paid</span>
            <p className="text-headline-md font-bold text-on-surface my-0.5">
              {formatRupees(party.last_payment_paise || 0)}
            </p>
            <span className="text-[10px] text-on-surface-variant">Recent</span>
          </div>
          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3 shadow-sm">
            <span className="text-[11px] text-on-surface-variant font-medium">Limit</span>
            <p className="text-headline-md font-bold text-on-surface my-0.5">
              {formatRupees(party.credit_limit_paise)}
            </p>
            <span className="text-[10px] text-secondary font-semibold">
              {party.on_time_score_pct}% score
            </span>
          </div>
        </div>

        {/* Filter Pills Bar */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5">
            {[
              { id: "all" as const, label: `All (${entries.length})` },
              { id: "credit" as const, label: "Credit" },
              { id: "paid" as const, label: "Paid" },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTxnFilter(t.id)}
                className={`min-h-[34px] px-4 rounded-full text-caption font-semibold border ${
                  txnFilter === t.id
                    ? "bg-primary text-on-primary border-primary shadow-sm"
                    : "bg-surface-container-low text-on-surface border-surface-dim"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => navigate(`/ledger/${party.party_id}/statement`)}
            aria-label="Account Statement PDF"
            className="text-caption text-primary font-semibold flex items-center gap-1"
          >
            <span className="material-symbols-outlined text-[16px]">picture_as_pdf</span>
            <span>Statement</span>
          </button>
        </div>

        {/* Transaction History (Shared Unified Entry Cards & Detail Sheet) */}
        <EntryFeedList
          entries={filteredEntries}
          approvals={
            txnFilter === "all"
              ? approvals.filter((a) => a.party_id === party.party_id)
              : []
          }
          emptySlot={
            <div className="p-5 rounded-xl bg-surface-container-low border border-surface-dim text-center text-caption text-on-surface-variant">
              No transactions found for this filter.
            </div>
          }
        />
      </div>
      <ManualEntryModal
        open={manualOpen}
        onClose={() => setManualOpen(false)}
        lockedParty={party}
        onSaved={loadPartyDetail}
      />
    </AppShell>
  );
};

/**
 * Stitch Screen 14: Record Payment Bottom Sheet (/ledger/:partyId/payment)
 */
export const PaymentReceivedSheet: React.FC = () => {
  const { partyId } = useParams();
  const { token, parties, refreshDashboard } = useApp();
  const navigate = useNavigate();
  const party = parties.find((p) => p.party_id === partyId);

  const duePaise = Math.max(0, party?.outstanding_paise || 0);
  const fullRupees = Math.max(500, Math.round(duePaise / 100));
  const halfRupees = Math.max(250, Math.round(fullRupees / 2));

  const [rupees, setRupees] = useState(String(Math.min(fullRupees, 2000)));
  const [method, setMethod] = useState<"cash" | "upi" | "bank">("cash");
  const [sendWhatsapp, setSendWhatsapp] = useState(true);
  const [saving, setSaving] = useState(false);

  const enteredPaise = Math.max(0, Math.round((Number(rupees) || 0) * 100));
  const remainingPaise = Math.max(0, duePaise - enteredPaise);

  const handleSave = async () => {
    if (!partyId || enteredPaise <= 0) return;
    setSaving(true);
    try {
      const res = await apiFetch<{ entry_id: string }>("/api/payments", token, {
        method: "POST",
        body: JSON.stringify({
          party_id: partyId,
          amount_paise: enteredPaise,
          method,
          send_whatsapp: sendWhatsapp,
        }),
      });
      await refreshDashboard();
      navigate(`/receipt/${res.entry_id}`, {
        state: { method, prevDuePaise: duePaise, sendWhatsapp },
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell subtitle="Record Payment">
      <div className="space-y-3">
        {/* Background Dimmed Customer Summary */}
        <div className="bg-surface-container-low/80 border border-surface-dim rounded-2xl p-3.5 flex items-center justify-between">
          <div>
            <p className="text-caption font-bold text-on-surface">{party?.name || partyId}</p>
            <p className="text-[11px] text-on-surface-variant">
              Total Credit Due: <strong>{formatRupees(duePaise)}</strong>
            </p>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-secondary-fixed text-on-secondary-fixed text-[11px] font-bold">
            Cash In
          </span>
        </div>

        {/* Elevated Bottom Sheet Container */}
        <div className="bg-surface-container-lowest border border-surface-dim rounded-[24px] shadow-xl p-4 space-y-4">
          <div className="w-full flex justify-center">
            <div className="w-12 h-1.5 rounded-full bg-surface-dim" />
          </div>

          <div className="flex items-start justify-between">
            <div className="flex items-start gap-2.5">
              <div className="w-10 h-10 rounded-full bg-primary text-on-primary flex items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-[22px]">payments</span>
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h1 className="text-headline-md font-bold text-on-surface">Record Payment</h1>
                  <span className="px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-caption font-semibold">
                    Cash In
                  </span>
                </div>
                <p className="text-bilingual-sub text-on-surface-variant">
                  Payment received from <span className="font-semibold text-primary">{party?.name}</span>
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => navigate(-1)}
              aria-label="Close"
              className="w-9 h-9 rounded-full bg-surface-container-low flex items-center justify-center text-on-surface-variant"
            >
              <span className="material-symbols-outlined text-[20px]">close</span>
            </button>
          </div>

          {/* Big Amount Input Section */}
          <div className="bg-surface-container-low border border-surface-dim rounded-2xl p-4 flex flex-col items-center text-center">
            <label className="text-caption text-on-surface-variant font-medium tracking-wide mb-1">
              AMOUNT RECEIVED
            </label>
            <div className="flex items-center justify-center">
              <span className="text-display-currency text-on-surface mr-1">₹</span>
              <input
                type="number"
                value={rupees}
                onChange={(e) => setRupees(e.target.value)}
                className="text-display-currency text-primary bg-surface-container-lowest border border-surface-dim rounded-xl px-2 text-center focus:outline-none w-44 font-bold"
              />
            </div>

            <div className="flex items-center gap-1.5 overflow-x-auto w-full pt-3 pb-1 justify-start">
              {[
                { label: `Full (${formatRupees(duePaise)})`, val: fullRupees },
                { label: "₹5,000", val: 5000 },
                { label: "₹2,000", val: 2000 },
                { label: "₹1,000", val: 1000 },
                { label: `Half (${formatRupees(halfRupees * 100)})`, val: halfRupees },
              ].map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  onClick={() => setRupees(String(chip.val))}
                  className={`shrink-0 px-3 py-1.5 rounded-full text-label-md font-semibold ${
                    Number(rupees) === chip.val
                      ? "bg-primary text-on-primary shadow-sm"
                      : "bg-surface-container-lowest border border-surface-dim text-on-surface"
                  }`}
                >
                  {chip.label}
                </button>
              ))}
            </div>
          </div>

          {/* Payment Mode Selector */}
          <div className="space-y-2">
            <span className="text-bilingual-sub text-on-surface-variant font-semibold uppercase tracking-wider">
              Payment Method
            </span>
            <div className="grid grid-cols-3 gap-2">
              {[
                { id: "cash" as const, icon: "payments", title: "Cash", sub: "Counter" },
                { id: "upi" as const, icon: "qr_code_scanner", title: "UPI / QR", sub: "GPay / PhonePe" },
                { id: "bank" as const, icon: "account_balance", title: "Bank", sub: "Transfer" },
              ].map((m) => {
                const selected = method === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setMethod(m.id)}
                    className={`rounded-xl p-3 flex flex-col items-center justify-between min-h-[68px] border transition-all ${
                      selected
                        ? "bg-primary-fixed text-on-primary-fixed border-primary shadow-sm"
                        : "bg-surface-container-low text-on-surface border-surface-dim"
                    }`}
                  >
                    <div className="flex items-center justify-between w-full">
                      <span className="material-symbols-outlined text-[18px]">{m.icon}</span>
                      {selected && (
                        <span className="material-symbols-outlined material-symbols-filled text-[16px] text-primary">
                          check_circle
                        </span>
                      )}
                    </div>
                    <div className="w-full text-left mt-1">
                      <p className="text-caption font-bold">{m.title}</p>
                      <p className="text-[10px] opacity-75">{m.sub}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Balance Projection Card */}
          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3.5 space-y-1.5">
            <div className="flex items-center justify-between pb-1">
              <span className="text-label-md text-on-surface font-semibold">Balance Preview</span>
              <span className="px-2 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-[11px] font-semibold">
                Auto-calculated
              </span>
            </div>
            <div className="flex justify-between text-caption text-on-surface-variant">
              <span>Previous Credit Due:</span>
              <span className="font-semibold text-on-surface">{formatRupees(duePaise)}</span>
            </div>
            <div className="flex justify-between text-caption text-primary font-semibold">
              <span>Receiving Now:</span>
              <span>- {formatRupees(enteredPaise)}</span>
            </div>
            <div className="h-px bg-surface-dim my-1" />
            <div className="flex justify-between items-center">
              <span className="text-bilingual-primary text-on-surface font-bold">New Credit Due:</span>
              <span className="text-display-currency-mobile text-primary font-bold">
                {formatRupees(remainingPaise)}
              </span>
            </div>
          </div>

          <label className="flex items-center justify-between p-3 rounded-xl bg-primary-fixed/60 border border-primary-fixed-dim">
            <span className="text-caption font-semibold text-primary">
              Send Receipt PDF on WhatsApp
            </span>
            <input
              type="checkbox"
              checked={sendWhatsapp}
              onChange={(e) => setSendWhatsapp(e.target.checked)}
              className="w-5 h-5 accent-[#2E3A87]"
            />
          </label>

          <div className="space-y-2">
            <button
              type="button"
              disabled={saving || enteredPaise <= 0}
              onClick={() => void handleSave()}
              className="w-full h-14 rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-2 shadow-md disabled:opacity-50"
            >
              <span className="material-symbols-outlined text-[20px]">check_circle</span>
              <span>{saving ? "Generating Receipt..." : `Save Payment (${formatRupees(enteredPaise)})`}</span>
            </button>
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-full h-10 rounded-full bg-surface-container-low text-on-surface-variant text-caption font-semibold"
            >
              Cancel
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
};

/**
 * Stitch Screen 15: Payment Receipt (/receipt/:txnId)
 * Uses physical voucher ticket with perforated side notches + Digital Stamp + Zero-Green Indigo verification.
 */
export const PaymentReceiptScreen: React.FC = () => {
  const { txnId } = useParams();
  const navigate = useNavigate();
  const { token, shop, entries } = useApp();

  const fallbackEntry = entries.find((e) => e.entry_id === txnId) || null;
  const [entry, setEntry] = useState<LedgerEntryRecord | null>(fallbackEntry);
  const [party, setParty] = useState<PartyRecord | null>(null);
  const [invoice, setInvoice] = useState<InvoiceRecordItem | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [sendingWa, setSendingWa] = useState(false);
  const [waNotice, setWaNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!txnId) return;
    apiFetch<{
      entry: LedgerEntryRecord;
      party: PartyRecord | null;
      invoice: InvoiceRecordItem | null;
    }>(`/api/ledger/${encodeURIComponent(txnId)}`, token)
      .then((res) => {
        setEntry(res.entry);
        setParty(res.party);
        setInvoice(res.invoice);
      })
      .catch(() => {});
  }, [txnId, token]);

  const receiptNo = invoice?.invoice_number || `REC-${(txnId || "8921").slice(-4).toUpperCase()}`;
  const customerName = entry?.party_name || party?.name || "Customer";
  const amountText = formatRupees(entry?.total_paise ?? 0);
  const balanceAfterText = formatRupees(entry?.balance_after_paise ?? party?.outstanding_paise ?? 0);
  const isPayment = entry?.txn_type === "payment_received";

  const speakReceipt = () => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(
      new SpeechSynthesisUtterance(
        `Receipt ${receiptNo} for ${customerName}. Amount ${amountText}. Remaining balance ${balanceAfterText}.`
      )
    );
  };

  const handleDownloadPdf = async () => {
    if (!invoice) return;
    setDownloading(true);
    try {
      await downloadProtectedPdf(
        `/api/invoices/${invoice.invoice_id}/pdf`,
        token,
        `${receiptNo}.pdf`
      );
    } finally {
      setDownloading(false);
    }
  };

  const handleSendInvoiceWhatsApp = async () => {
    if (!txnId) return;
    setSendingWa(true);
    setWaNotice(null);
    try {
      const res = await apiFetch<{
        result: { whatsapp_status: string; invoice_number: string };
        invoice: InvoiceRecordItem | null;
      }>(`/api/invoices/${encodeURIComponent(txnId)}/send`, token, {
        method: "POST",
        body: JSON.stringify({ force_resend: true }),
      });
      if (res.invoice) setInvoice(res.invoice);
      setWaNotice(
        res.result.whatsapp_status === "generated" || res.result.whatsapp_status === "skipped_no_phone"
          ? "No WhatsApp number saved for this customer yet — add a phone number or share statement manually."
          : `GST Invoice #${res.result.invoice_number} sent on WhatsApp (${res.result.whatsapp_status}).`
      );
    } catch (err) {
      setWaNotice(err instanceof Error ? err.message : "Could not send invoice on WhatsApp");
    } finally {
      setSendingWa(false);
    }
  };

  return (
    <AppShell subtitle="Payment Receipt">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center shadow-sm"
              aria-label="Back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md font-bold text-on-surface">
                {isPayment ? "Payment Receipt" : "Tax Invoice Receipt"}
              </h1>
              <p className="text-caption font-semibold text-primary">#{receiptNo}</p>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => navigate(`/ledger/${entry?.party_id || "party_ramesh_naidu"}/share`)}
              className="w-9 h-9 rounded-full bg-primary-fixed text-primary flex items-center justify-center"
              aria-label="Share"
            >
              <span className="material-symbols-outlined text-[18px]">share</span>
            </button>
            <button
              type="button"
              onClick={() => navigate(`/receipt/${txnId}/print`)}
              className="w-9 h-9 rounded-full bg-primary-fixed text-primary flex items-center justify-center"
              aria-label="Print"
            >
              <span className="material-symbols-outlined text-[18px]">print</span>
            </button>
          </div>
        </div>

        {/* Success Confirmation Banner (Deep Indigo - Zero Green!) */}
        <section className="bg-surface-container-low border border-surface-dim rounded-xl p-4 flex items-start gap-3 shadow-sm">
          <div className="w-12 h-12 rounded-full bg-primary text-on-primary flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined material-symbols-filled text-[28px]">
              verified
            </span>
          </div>
          <div className="flex-1 min-w-0">
            <span className="text-headline-md text-primary font-bold block">
              {amountText} {isPayment ? "Payment Recorded" : "Invoice Generated"}
            </span>
            <p className="text-caption text-on-surface-variant mt-0.5">
              {entry ? new Date(entry.created_at).toLocaleString() : "Today"} • Verified Entry
            </p>
            <div className="mt-2 inline-flex items-center gap-1.5 bg-primary-fixed text-on-primary-fixed px-2.5 py-1 rounded-full">
              <span className="material-symbols-outlined text-[15px]">send</span>
              <span className="text-caption font-medium">
                PDF Receipt ready ({invoice?.whatsapp_status || "generated"})
              </span>
            </div>
          </div>
        </section>

        {/* Physical Voucher Paper Ticket with Perforation Notches */}
        <article className="relative bg-surface-container-lowest border border-surface-dim rounded-xl shadow-md overflow-hidden">
          <div className="bg-surface-container-low px-4 pt-5 pb-4 text-center relative">
            <div className="inline-flex items-center justify-center gap-1 text-primary mb-1">
              <span className="material-symbols-outlined text-[18px]">store</span>
              <span className="text-label-md tracking-wider uppercase">
                Official {isPayment ? "Payment Receipt" : "Ledger Voucher"}
              </span>
            </div>
            <h2 className="text-headline-md font-bold text-on-surface">
              {shop?.name || "Sri Lakshmi Traders"}
            </h2>
            <p className="text-caption text-on-surface-variant">
              {shop?.address || "Shop #14, Grain Mandi Road"}
            </p>
            <div className="flex items-center justify-center gap-2 mt-1 text-bilingual-sub text-outline">
              <span>GST: {shop?.gstin || "29AAACS1234F1Z5"}</span>
              <span>•</span>
              <span>Owner: Suresh</span>
            </div>
            <button
              type="button"
              onClick={speakReceipt}
              aria-label="Read receipt aloud"
              className="absolute right-3 top-3 w-9 h-9 rounded-full bg-primary-fixed text-primary flex items-center justify-center"
            >
              <span className="material-symbols-outlined text-[18px]">volume_up</span>
            </button>
          </div>

          <div className="p-4 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <span className="text-bilingual-sub text-on-surface-variant block">Customer:</span>
                <span className="text-bilingual-primary text-on-surface font-semibold">
                  {customerName}
                </span>
              </div>
              <div className="text-right">
                <span className="text-bilingual-sub text-on-surface-variant block">Receipt #:</span>
                <span className="text-label-md text-primary font-bold">#{receiptNo}</span>
              </div>
            </div>

            <div className="bg-surface-container-low p-4 rounded-xl text-center">
              <span className="text-label-md text-on-surface-variant uppercase tracking-wider block">
                {isPayment ? "Amount Received" : "Invoice Total"}
              </span>
              <div className="text-display-currency-mobile text-primary font-bold my-0.5">
                {amountText}
              </div>
            </div>

            {/* Ticket Perforation Rule */}
            <div className="relative py-1 flex items-center">
              <div className="absolute -left-7 w-6 h-6 rounded-full bg-surface border border-surface-dim" />
              <div className="w-full border-t border-dashed border-outline-variant" />
              <div className="absolute -right-7 w-6 h-6 rounded-full bg-surface border border-surface-dim" />
            </div>

            <div className="flex items-center justify-between">
              <div>
                <span className="text-bilingual-primary text-on-surface font-bold block">
                  New Credit Due:
                </span>
                <span className="text-caption text-on-surface-variant">Updated ledger balance</span>
              </div>
              <span className="text-headline-lg text-secondary font-bold">{balanceAfterText}</span>
            </div>

            <div className="pt-2 flex items-center justify-between border-t border-surface-dim/60">
              <div>
                <span className="text-caption text-on-surface font-semibold block">
                  {APP_NAME} Digital Stamp
                </span>
                <span className="text-bilingual-sub text-outline block">
                  Tamper-evident • {TAGLINE}
                </span>
              </div>
              <div className="w-11 h-11 rounded-full bg-primary-fixed flex items-center justify-center">
                <span className="material-symbols-outlined text-primary text-[22px]">verified</span>
              </div>
            </div>
          </div>
        </article>

        {/* Bottom Actions */}
        <div className="space-y-2.5">
          {invoice && (
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadPdf()}
              className="w-full h-12 rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
            >
              <span className="material-symbols-outlined text-[18px]">download</span>
              <span>
                {downloading ? "Downloading PDF..." : `Download Receipt PDF (${receiptNo}.pdf)`}
              </span>
            </button>
          )}
          <button
            type="button"
            disabled={sendingWa}
            onClick={() => void handleSendInvoiceWhatsApp()}
            className="w-full h-12 rounded-full bg-primary-fixed text-primary text-label-md font-bold flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px]">send</span>
            <span>{sendingWa ? "Sending Invoice on WhatsApp..." : "Send GST Invoice on WhatsApp"}</span>
          </button>
          {waNotice && (
            <div className="p-2.5 rounded-xl bg-surface-container-low border border-surface-dim text-caption text-on-surface font-medium text-center">
              {waNotice}
            </div>
          )}
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => navigate(`/receipt/${txnId}/print`)}
              className="h-11 rounded-full bg-surface-container-lowest border border-surface-dim text-primary text-caption font-bold flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">receipt_long</span>
              <span>Thermal Print</span>
            </button>
            <button
              type="button"
              onClick={() => navigate(`/ledger/${entry?.party_id || "party_ramesh_naidu"}`)}
              className="h-11 rounded-full bg-surface-container-lowest border border-surface-dim text-on-surface text-caption font-bold flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">book</span>
              <span>View Ledger</span>
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
};

/**
 * Stitch Screen 16: Thermal Receipt & PDF Print Preview (/receipt/:txnId/print)
 */
export const ThermalPrintPreviewScreen: React.FC = () => {
  const { txnId } = useParams();
  const navigate = useNavigate();
  const { token, shop, entries } = useApp();
  const [width, setWidth] = useState<"58mm" | "80mm">("58mm");
  const [copies, setCopies] = useState(1);
  const [autoCut, setAutoCut] = useState(true);

  const fallbackEntry = entries.find((e) => e.entry_id === txnId) || null;
  const [entry, setEntry] = useState<LedgerEntryRecord | null>(fallbackEntry);
  const [invoice, setInvoice] = useState<InvoiceRecordItem | null>(null);

  useEffect(() => {
    if (!txnId) return;
    apiFetch<{ entry: LedgerEntryRecord; invoice: InvoiceRecordItem | null }>(
      `/api/ledger/${encodeURIComponent(txnId)}`,
      token
    )
      .then((res) => {
        setEntry(res.entry);
        setInvoice(res.invoice);
      })
      .catch(() => {});
  }, [txnId, token]);

  const receiptNo = invoice?.invoice_number || `REC-${(txnId || "8921").slice(-4).toUpperCase()}`;

  return (
    <AppShell subtitle="Receipt Print Preview">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center"
              aria-label="Back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md font-bold text-on-surface">Receipt Print Preview</h1>
              <p className="text-caption text-on-surface-variant">Thermal Receipt &amp; PDF</p>
            </div>
          </div>
          <span className="px-2.5 py-1 rounded-full bg-primary-fixed text-primary text-[11px] font-bold">
            TVS RP-3200 Ready
          </span>
        </div>

        <div className="bg-surface-container-lowest border border-surface-dim p-3.5 rounded-xl shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-label-md text-on-surface">Paper Width</span>
            <div className="flex p-0.5 bg-surface-container-low rounded-full">
              {(["58mm", "80mm"] as const).map((w) => (
                <button
                  key={w}
                  type="button"
                  onClick={() => setWidth(w)}
                  className={`px-3.5 py-1.5 rounded-full text-caption font-semibold ${
                    width === w
                      ? "bg-primary text-on-primary shadow-sm"
                      : "text-on-surface-variant"
                  }`}
                >
                  {w} ({w === "58mm" ? '2"' : '3"'})
                </button>
              ))}
            </div>
          </div>
          <div className="flex items-center justify-between pt-1">
            <div className="flex items-center space-x-2">
              <span className="text-label-md text-on-surface">Copies:</span>
              <div className="flex items-center bg-surface-container-low rounded-full px-2 py-0.5 space-x-2">
                <button
                  type="button"
                  onClick={() => setCopies((c) => Math.max(1, c - 1))}
                  className="w-6 h-6 flex items-center justify-center text-primary font-bold"
                >
                  -
                </button>
                <span className="text-label-md text-on-surface min-w-[4ch] text-center">
                  {copies} copy
                </span>
                <button
                  type="button"
                  onClick={() => setCopies((c) => Math.min(5, c + 1))}
                  className="w-6 h-6 flex items-center justify-center text-primary font-bold"
                >
                  +
                </button>
              </div>
            </div>
            <label className="flex items-center space-x-2 text-caption text-on-surface-variant">
              <input
                type="checkbox"
                checked={autoCut}
                onChange={(e) => setAutoCut(e.target.checked)}
                className="accent-[#2E3A87]"
              />
              <span>Auto-Cut</span>
            </label>
          </div>
        </div>

        {/* Thermal Paper Container with Top Serrated SVG Cutout */}
        <div className="w-full flex justify-center py-1">
          <div
            className={`w-full bg-surface-container-lowest text-on-surface shadow-md border border-surface-dim relative ${
              width === "58mm" ? "max-w-[320px]" : "w-full"
            }`}
          >
            <div className="px-5 py-4 font-mono text-[13px] leading-[18px] tracking-tight">
              <div className="text-center space-y-0.5 pb-2">
                <p className="font-bold text-[15px] uppercase">
                  {shop?.name || "Sri Lakshmi Traders"}
                </p>
                <p className="text-[11px] text-on-surface-variant">
                  {shop?.address || "Shop #14, Grain Mandi Road"}
                </p>
                <p className="text-[11px] text-on-surface-variant font-medium">
                  GSTIN: {shop?.gstin || "29AAACS1234F1Z5"}
                </p>
              </div>
              <div className="text-center text-outline font-bold tracking-widest text-[11px] my-1">
                ====================================
              </div>
              <div className="space-y-0.5 py-1 text-[12px]">
                <div className="flex justify-between font-bold">
                  <span>RECEIPT:</span>
                  <span>#{receiptNo}</span>
                </div>
                <div className="flex justify-between text-on-surface-variant">
                  <span>CUSTOMER:</span>
                  <span className="font-bold text-on-surface">
                    {entry?.party_name || "Customer"}
                  </span>
                </div>
              </div>
              <div className="text-center text-outline tracking-wider text-[11px] my-1">
                ------------------------------------
              </div>
              <div className="text-center py-2 bg-surface-container-low rounded my-2">
                <p className="text-[11px] font-bold text-on-surface-variant uppercase">
                  {entry?.txn_type === "payment_received" ? "AMOUNT RECEIVED" : "INVOICE TOTAL"}
                </p>
                <p className="text-[24px] leading-8 font-extrabold text-primary mt-0.5">
                  {formatRupees(entry?.total_paise ?? 0)}
                </p>
              </div>
              <div className="space-y-1 py-1 text-[12px]">
                {entry?.lines &&
                  entry.lines.map((l) => (
                    <div key={l.sku} className="flex justify-between">
                      <span>
                        {l.item_name} ({l.qty} {l.unit})
                      </span>
                      <span>{formatRupees(l.line_total_paise)}</span>
                    </div>
                  ))}
              </div>
              <div className="text-center text-outline font-bold tracking-widest text-[11px] my-1">
                ====================================
              </div>
              <div className="flex justify-between py-1 text-[13px] font-extrabold bg-surface-container px-2 rounded">
                <span>NEW BALANCE DUE:</span>
                <span>{formatRupees(entry?.balance_after_paise ?? 0)}</span>
              </div>
              <div className="text-center text-[10px] text-on-surface-variant pt-3">
                <p className="font-bold">VERIFIED BY {APP_NAME.toUpperCase()}</p>
                <p>{TAGLINE}</p>
              </div>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            onClick={() => window.print()}
            className="h-12 rounded-full bg-primary text-on-primary text-caption font-bold flex items-center justify-center gap-1 shadow-md"
          >
            <span className="material-symbols-outlined text-[16px]">print</span>
            <span>Print Receipt</span>
          </button>
          <button
            type="button"
            onClick={() => {
              if (invoice) {
                void downloadProtectedPdf(
                  `/api/invoices/${invoice.invoice_id}/pdf`,
                  token,
                  `${receiptNo}.pdf`
                );
              } else {
                window.print();
              }
            }}
            className="h-12 rounded-full bg-primary-fixed text-primary text-caption font-bold flex items-center justify-center gap-1"
          >
            <span className="material-symbols-outlined text-[16px]">picture_as_pdf</span>
            <span>PDF Export</span>
          </button>
          <button
            type="button"
            onClick={() => navigate(`/ledger/${entry?.party_id || "party_ramesh_naidu"}/share`)}
            className="h-12 rounded-full bg-surface-container-low border border-surface-dim text-primary text-caption font-bold flex items-center justify-center gap-1"
          >
            <span className="material-symbols-outlined text-[16px]">chat</span>
            <span>WhatsApp</span>
          </button>
        </div>
      </div>
    </AppShell>
  );
};

/**
 * Stitch Screen 18: Account Statement PDF (/ledger/:partyId/statement)
 * Period filter pills, Include Item Details toggle, authentic A4 Paper preview card
 * with shop header, statement badge, 3-box Summary + Closing Balance bar, clean 4-column
 * ledger grid table, real PDF download, and Send on WhatsApp -> Screen 19.
 */
export const StatementPdfScreen: React.FC = () => {
  const { partyId } = useParams();
  const navigate = useNavigate();
  const { token, parties, shop } = useApp();
  const [party, setParty] = useState<PartyRecord | null>(
    parties.find((p) => p.party_id === partyId) || null
  );
  const [entries, setEntries] = useState<LedgerEntryRecord[]>([]);
  const [period, setPeriod] = useState<"month" | "3m" | "all">("month");
  const [includeItems, setIncludeItems] = useState(true);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!partyId) return;
    apiFetch<{ party: PartyRecord; entries: LedgerEntryRecord[] }>(`/api/parties/${partyId}`, token)
      .then((res) => {
        setParty(res.party);
        setEntries(res.entries);
      })
      .catch(() => {});
  }, [partyId, token]);

  const totalCredit = entries
    .filter((e) => e.txn_type === "credit_sale")
    .reduce((acc, e) => acc + e.total_paise, 0);
  const totalPaid = entries
    .filter((e) => e.txn_type === "payment_received")
    .reduce((acc, e) => acc + e.total_paise, 0);

  const handleDownloadStatementPdf = async () => {
    if (!partyId) return;
    setDownloading(true);
    try {
      await downloadProtectedPdf(
        `/api/parties/${encodeURIComponent(partyId)}/statement/pdf`,
        token,
        `${(party?.name || partyId).replace(/\s+/g, "_")}_Statement.pdf`
      );
    } finally {
      setDownloading(false);
    }
  };

  return (
    <AppShell subtitle="Account Statement PDF">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center"
              aria-label="Back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md font-bold text-on-surface">Account Statement PDF</h1>
              <p className="text-caption text-on-surface-variant">
                {party?.name || partyId} • #{(partyId || "RN").slice(-4).toUpperCase()}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => navigate(`/ledger/${encodeURIComponent(partyId || "")}/share`)}
            className="w-9 h-9 rounded-full bg-primary-fixed text-primary flex items-center justify-center"
            aria-label="Share"
          >
            <span className="material-symbols-outlined text-[18px]">share</span>
          </button>
        </div>

        {/* Date Range Bar */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          {[
            { id: "month" as const, label: "This Month" },
            { id: "3m" as const, label: "Last 3 Months" },
            { id: "all" as const, label: "All Time" },
          ].map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setPeriod(p.id)}
              className={`px-4 min-h-[36px] rounded-full text-label-md whitespace-nowrap shadow-sm ${
                period === p.id
                  ? "bg-primary text-on-primary"
                  : "bg-primary-fixed text-on-primary-fixed"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Include Item Details Toggle */}
        <div className="flex items-center justify-between bg-surface-container-lowest border border-surface-dim rounded-xl px-4 py-3 shadow-sm">
          <div className="flex items-center gap-2 min-w-0">
            <span className="material-symbols-outlined text-primary text-[20px]">receipt_long</span>
            <div className="flex flex-col min-w-0">
              <span className="text-bilingual-primary text-on-surface truncate">
                Include Item Details
              </span>
              <span className="text-bilingual-sub text-on-surface-variant truncate">
                Show line-item breakdown
              </span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setIncludeItems((v) => !v)}
            className={`flex items-center gap-1.5 px-3.5 min-h-[36px] rounded-full text-label-md shrink-0 ${
              includeItems ? "bg-primary text-on-primary" : "bg-surface-container-low text-on-surface"
            }`}
          >
            <span className="material-symbols-outlined material-symbols-filled text-[18px]">
              check_circle
            </span>
            <span>{includeItems ? "ON" : "OFF"}</span>
          </button>
        </div>

        {/* Authentic A4 Preview Card */}
        <article className="bg-surface-container-lowest border border-surface-dim rounded-xl shadow-md p-4 flex flex-col gap-4 relative overflow-hidden">
          <div className="absolute top-0 left-0 right-0 h-1.5 bg-primary" />

          <div className="flex flex-col items-center text-center pt-1 gap-1">
            <div className="w-10 h-10 rounded-full bg-primary-fixed text-on-primary-fixed flex items-center justify-center mb-1">
              <span className="material-symbols-outlined text-[22px]">storefront</span>
            </div>
            <h2 className="text-headline-md text-primary tracking-tight uppercase">
              {shop?.name || "Sri Lakshmi Traders"}
            </h2>
            <p className="text-bilingual-sub text-on-surface-variant">
              {shop?.address || "Shop #14, Grain Mandi Road"}
            </p>
            <p className="text-caption text-on-surface-variant">
              GSTIN: {shop?.gstin || "29AAACS1234F1Z5"} • Ph: {shop?.owner_phone || "+91 98765 43210"}
            </p>
          </div>

          <div className="bg-surface-container-low rounded-lg p-3 flex flex-col items-center text-center gap-1">
            <span className="px-3 py-1 rounded-full bg-primary-fixed text-on-primary-fixed text-caption tracking-wide">
              LEDGER ACCOUNT STATEMENT
            </span>
            <span className="text-label-md text-on-surface mt-1">
              Customer: {party?.name || partyId}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div className="bg-secondary-fixed/50 rounded-lg p-2.5 flex flex-col">
              <span className="text-caption text-on-secondary-fixed-variant">Total Credit</span>
              <span className="text-label-md text-secondary mt-1">+{formatRupees(totalCredit)}</span>
            </div>
            <div className="bg-primary-fixed/60 rounded-lg p-2.5 flex flex-col">
              <span className="text-caption text-on-primary-fixed-variant">Total Paid</span>
              <span className="text-label-md text-primary mt-1">-{formatRupees(totalPaid)}</span>
            </div>
          </div>

          <div className="bg-primary text-on-primary rounded-lg px-4 py-3 flex items-center justify-between">
            <div className="flex flex-col">
              <span className="text-label-md">Closing Balance</span>
              <span className="text-caption text-on-primary-container">Net Payable Balance</span>
            </div>
            <span className="text-display-currency-mobile">
              {formatRupees(party?.outstanding_paise ?? 0)}
            </span>
          </div>

          {/* 4-column Statement Table */}
          <div className="flex flex-col gap-1.5">
            <div className="grid grid-cols-12 gap-1 bg-surface-container rounded-lg px-2.5 py-2 text-caption text-on-surface-variant">
              <div className="col-span-3">Date</div>
              <div className="col-span-5">Particulars</div>
              <div className="col-span-4 text-right">Amount</div>
            </div>
            {entries.slice(0, 8).map((e) => {
              const isPay = e.txn_type === "payment_received";
              return (
                <div
                  key={e.entry_id}
                  className="grid grid-cols-12 gap-1 items-start bg-surface-container-low rounded-lg px-2.5 py-2 text-caption"
                >
                  <div className="col-span-3 text-on-surface-variant">
                    {new Date(e.created_at).toLocaleDateString()}
                  </div>
                  <div className="col-span-5 min-w-0 truncate">
                    {includeItems
                      ? e.lines.map((l) => `${l.qty} ${l.unit} ${l.item_name}`).join(", ") ||
                        "Payment Received"
                      : e.txn_type.replace("_", " ")}
                  </div>
                  <div
                    className={`col-span-4 text-right font-bold ${
                      isPay ? "text-primary" : "text-secondary"
                    }`}
                  >
                    {isPay ? "-" : "+"}
                    {formatRupees(e.total_paise)}
                  </div>
                </div>
              );
            })}
          </div>
        </article>

        <div className="space-y-2.5">
          <button
            type="button"
            onClick={() => navigate(`/ledger/${encodeURIComponent(partyId || "")}/share`)}
            className="w-full h-12 rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
          >
            <span className="material-symbols-outlined text-[18px]">chat</span>
            <span>Send on WhatsApp</span>
          </button>
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadStatementPdf()}
              className="h-11 rounded-full bg-primary-fixed text-primary text-caption font-bold flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">download</span>
              <span>{downloading ? "Downloading..." : "Download PDF"}</span>
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="h-11 rounded-full bg-surface-container-lowest border border-surface-dim text-on-surface text-caption font-bold flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">print</span>
              <span>Print Statement</span>
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
};
