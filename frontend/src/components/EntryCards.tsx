import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApprovalItem, LedgerEntryRecord, apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

export type UnifiedFeedItem =
  | {
      kind: "entry";
      id: string;
      sortTime: number;
      entry: LedgerEntryRecord;
      reversalEntry?: LedgerEntryRecord;
      isCancelled: boolean;
    }
  | {
      kind: "approval";
      id: string;
      sortTime: number;
      approval: ApprovalItem;
    };

function formatActorName(actorId?: string, currentUserId?: string, currentUserName?: string): string {
  if (!actorId) return "Shop Counter";
  if (currentUserId && actorId === currentUserId && currentUserName) {
    return currentUserName;
  }
  if (actorId === "user_staff_raju") return "Raju (Staff)";
  if (actorId === "user_owner_suresh") return "Suresh (Owner)";
  return actorId;
}

function formatItemsSummary(entry: LedgerEntryRecord): string {
  if (entry.lines && entry.lines.length > 0) {
    return entry.lines.map((l) => `${l.item_name} · ${l.qty} ${l.unit}`).join(", ");
  }
  if (entry.txn_type === "payment_received") return "Account payment";
  if (entry.txn_type === "reversal") return "Reversed entry";
  return "Ledger entry";
}

function getBadgeStyle(
  item: UnifiedFeedItem,
  creditWord: string
): {
  label: string;
  avatarBg: string;
  avatarText: string;
  badgeIcon: string;
  badgeBg: string;
  badgeText: string;
  pillClass: string;
  amountText: string;
  amountClass: string;
} {
  if (item.kind === "approval") {
    const isRejected = item.approval.status === "rejected";
    if (isRejected) {
      return {
        label: "Rejected",
        avatarBg: "bg-[#FEE2E2]",
        avatarText: "text-[#B91C1C]",
        badgeIcon: "close",
        badgeBg: "bg-[#DC2626]",
        badgeText: "text-white",
        pillClass: "bg-[#FEE2E2] text-[#B91C1C] border border-[#FCA5A5]",
        amountText: formatRupees(item.approval.amount_paise),
        amountClass: "text-[#B91C1C]",
      };
    }
    return {
      label: "Needs approval",
      avatarBg: "bg-[#DBEAFE]",
      avatarText: "text-[#1D4ED8]",
      badgeIcon: "schedule",
      badgeBg: "bg-[#2563EB]",
      badgeText: "text-white",
      pillClass: "bg-[#DBEAFE] text-[#1D4ED8] border border-[#93C5FD]",
      amountText: formatRupees(item.approval.amount_paise),
      amountClass: "text-[#1D4ED8]",
    };
  }

  const e = item.entry;
  if (item.isCancelled) {
    const absPaise = Math.abs(e.total_paise);
    return {
      label: "Cancelled",
      avatarBg: "bg-[#E5E7EB]",
      avatarText: "text-[#374151]",
      badgeIcon: "undo",
      badgeBg: "bg-[#6B7280]",
      badgeText: "text-white",
      pillClass: "bg-[#F3F4F6] text-[#4B5563] border border-[#D1D5DB]",
      amountText: formatRupees(absPaise),
      amountClass: "text-[#6B7280] line-through",
    };
  }

  if (e.txn_type === "payment_received") {
    return {
      label: "Payment received",
      avatarBg: "bg-[#DCFCE7]",
      avatarText: "text-[#15803D]",
      badgeIcon: "south_west",
      badgeBg: "bg-[#15803D]",
      badgeText: "text-white",
      pillClass: "bg-[#DCFCE7] text-[#15803D] border border-[#86EFAC]",
      amountText: `+ ${formatRupees(e.total_paise)}`,
      amountClass: "text-[#15803D]",
    };
  }

  if (e.txn_type === "cash_sale") {
    return {
      label: "Cash received",
      avatarBg: "bg-[#DCFCE7]",
      avatarText: "text-[#15803D]",
      badgeIcon: "south_west",
      badgeBg: "bg-[#15803D]",
      badgeText: "text-white",
      pillClass: "bg-[#DCFCE7] text-[#15803D] border border-[#86EFAC]",
      amountText: `+ ${formatRupees(e.total_paise)}`,
      amountClass: "text-[#15803D]",
    };
  }

  // Default: Credit given / Udhaar given (Amber + up-right arrow)
  return {
    label: creditWord,
    avatarBg: "bg-[#FEF3C7]",
    avatarText: "text-[#B45309]",
    badgeIcon: "north_east",
    badgeBg: "bg-[#D97706]",
    badgeText: "text-white",
    pillClass: "bg-[#FEF3C7] text-[#B45309] border border-[#FCD34D]",
    amountText: formatRupees(e.total_paise),
    amountClass: "text-[#B45309]",
  };
}

/**
 * Group originals and reversals strictly by real bidirectional ID links
 * (`reversed_by_entry_id` <-> `reversal_of_entry_id`), never by name or amount.
 */
export function buildUnifiedFeed(
  entries: LedgerEntryRecord[],
  approvals: ApprovalItem[] = []
): {
  activeItems: UnifiedFeedItem[];
  cancelledItems: UnifiedFeedItem[];
  creditGivenPaise: number;
  receivedPaise: number;
} {
  const byId = new Map<string, LedgerEntryRecord>();
  const reversalByOrigId = new Map<string, LedgerEntryRecord>();

  for (const e of entries) {
    byId.set(e.entry_id, e);
    if (e.txn_type === "reversal" && e.reversal_of_entry_id) {
      reversalByOrigId.set(e.reversal_of_entry_id, e);
    }
  }

  const consumedReversalIds = new Set<string>();
  const activeItems: UnifiedFeedItem[] = [];
  const cancelledItems: UnifiedFeedItem[] = [];
  let creditGivenPaise = 0;
  let receivedPaise = 0;

  for (const e of entries) {
    if (e.txn_type === "reversal") {
      // Paired with original if original is present; handled when iterating the original
      if (e.reversal_of_entry_id && byId.has(e.reversal_of_entry_id)) {
        continue;
      }
      // Orphaned reversal (e.g. original older than slice) still appears as one Cancelled card
      if (!consumedReversalIds.has(e.entry_id)) {
        consumedReversalIds.add(e.entry_id);
        cancelledItems.push({
          kind: "entry",
          id: e.entry_id,
          sortTime: new Date(e.created_at).getTime(),
          entry: e,
          reversalEntry: e,
          isCancelled: true,
        });
      }
      continue;
    }

    const linkedReversal =
      (e.reversed_by_entry_id ? byId.get(e.reversed_by_entry_id) : undefined) ||
      reversalByOrigId.get(e.entry_id);

    if (e.reversed_by_entry_id || linkedReversal) {
      if (linkedReversal) consumedReversalIds.add(linkedReversal.entry_id);
      const revTime = linkedReversal
        ? new Date(linkedReversal.created_at).getTime()
        : new Date(e.created_at).getTime();
      cancelledItems.push({
        kind: "entry",
        id: e.entry_id,
        sortTime: revTime,
        entry: e,
        reversalEntry: linkedReversal,
        isCancelled: true,
      });
      continue;
    }

    // Active non-cancelled entry
    if (e.txn_type === "credit_sale") {
      creditGivenPaise += e.total_paise;
    } else if (e.txn_type === "payment_received" || e.txn_type === "cash_sale") {
      receivedPaise += e.total_paise;
    }

    activeItems.push({
      kind: "entry",
      id: e.entry_id,
      sortTime: new Date(e.created_at).getTime(),
      entry: e,
      isCancelled: false,
    });
  }

  // Include pending and rejected approvals (excluded from creditGivenPaise & receivedPaise!)
  for (const apr of approvals) {
    if (apr.status === "pending" || apr.status === "rejected") {
      activeItems.push({
        kind: "approval",
        id: apr.approval_id,
        sortTime: new Date(apr.created_at).getTime(),
        approval: apr,
      });
    }
  }

  activeItems.sort((a, b) => b.sortTime - a.sortTime);
  cancelledItems.sort((a, b) => b.sortTime - a.sortTime);

  return { activeItems, cancelledItems, creditGivenPaise, receivedPaise };
}

/** Shared plain-English Entry Card used across Staff Home, Owner Home, and Customer Ledger History. */
export const EntryCard: React.FC<{
  item: UnifiedFeedItem;
  creditWord: string;
  onTap: (item: UnifiedFeedItem) => void;
}> = ({ item, creditWord, onTap }) => {
  const style = getBadgeStyle(item, creditWord);
  const partyName = item.kind === "approval" ? item.approval.party_name : item.entry.party_name;
  const initials = partyName
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const subtitle =
    item.kind === "approval"
      ? item.approval.reason
      : item.isCancelled
        ? `Cancelled · ${formatItemsSummary(item.entry)}`
        : formatItemsSummary(item.entry);

  const timeStr = new Date(item.sortTime).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <button
      type="button"
      onClick={() => onTap(item)}
      className={`w-full min-h-[76px] p-3.5 rounded-[18px] border text-left flex items-center gap-3 shadow-sm active:scale-[0.99] transition-transform ${
        item.kind === "entry" && item.isCancelled
          ? "bg-surface-container-low/80 border-surface-dim opacity-85"
          : "bg-surface-container-lowest border-surface-dim"
      }`}
    >
      {/* Left: Solid high-contrast initials avatar INSIDE card with small type icon */}
      <div className="relative shrink-0">
        <div
          className={`w-11 h-11 rounded-full ${style.avatarBg} ${style.avatarText} font-bold text-label-md flex items-center justify-center`}
        >
          {initials}
        </div>
        <span
          aria-hidden="true"
          className={`absolute -bottom-0.5 -right-0.5 w-5 h-5 rounded-full ${style.badgeBg} ${style.badgeText} border-2 border-white flex items-center justify-center`}
        >
          <span className="material-symbols-outlined text-[12px]">{style.badgeIcon}</span>
        </span>
      </div>

      {/* Middle: Customer name (bold) + items + clear type badge (colour + icon + words) */}
      <div className="min-w-0 flex-1">
        <p className="text-bilingual-primary font-bold text-on-surface truncate">{partyName}</p>
        <p className="text-caption text-on-surface-variant truncate mt-0.5">{subtitle}</p>
        <span
          className={`inline-flex items-center gap-1 mt-1.5 px-2 py-0.5 rounded-full text-[11px] font-bold ${style.pillClass}`}
        >
          <span className="material-symbols-outlined text-[12px]">{style.badgeIcon}</span>
          <span>{style.label}</span>
        </span>
      </div>

      {/* Right: Large bold rupee amount + time */}
      <div className="shrink-0 text-right pl-1">
        <p className={`text-headline-md font-bold tabular-nums ${style.amountClass}`}>
          {style.amountText}
        </p>
        <p className="text-[11px] text-on-surface-variant font-medium mt-0.5">{timeStr}</p>
      </div>
    </button>
  );
};

/** Bottom Sheet showing full item lines, qty, rate, total, recorder, reversal pair, and actions. */
export const EntryDetailSheet: React.FC<{
  item: UnifiedFeedItem | null;
  onClose: () => void;
}> = ({ item, onClose }) => {
  const { token, user, refreshDashboard } = useApp();
  const navigate = useNavigate();
  const [undoBusy, setUndoBusy] = useState(false);
  const [undoError, setUndoError] = useState<string | null>(null);

  if (!item) return null;

  const handleUndo = async (entryId: string) => {
    setUndoBusy(true);
    setUndoError(null);
    try {
      await apiFetch(`/api/ledger/${entryId}/reverse`, token, {
        method: "POST",
        body: JSON.stringify({ reason: "Undone from entry details" }),
      });
      await refreshDashboard();
      onClose();
    } catch (err) {
      setUndoError(err instanceof Error ? err.message : "Could not undo this entry");
    } finally {
      setUndoBusy(false);
    }
  };

  if (item.kind === "approval") {
    const apr = item.approval;
    return (
      <div
        className="fixed inset-0 z-50 flex items-end justify-center bg-on-surface/45 backdrop-blur-[2px]"
        role="dialog"
        aria-modal="true"
        aria-label="Approval Entry Details"
      >
        <div className="w-full max-w-md bg-surface rounded-t-[28px] border-t border-surface-dim shadow-2xl p-5 pb-8 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-headline-md font-bold text-on-surface">{apr.party_name}</h2>
              <p className="text-caption text-on-surface-variant">
                {new Date(apr.created_at).toLocaleString()}
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close details"
              className="w-11 h-11 rounded-full bg-surface-container-low border border-surface-dim flex items-center justify-center"
            >
              <span className="material-symbols-outlined">close</span>
            </button>
          </div>

          <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl p-4 space-y-2">
            <div className="flex justify-between items-center">
              <span className="text-caption text-on-surface-variant">Status</span>
              <span className="text-label-md font-bold text-[#1D4ED8] uppercase">{apr.status}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-caption text-on-surface-variant">Amount</span>
              <span className="text-headline-md font-bold text-on-surface">
                {formatRupees(apr.amount_paise)}
              </span>
            </div>
            <p className="text-caption text-on-surface-variant pt-1 border-t border-surface-dim">
              {apr.reason}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => {
                onClose();
                navigate(
                  user?.role === "owner"
                    ? `/approvals/${apr.approval_id}`
                    : `/approvals/waiting/${apr.proposal_id}`
                );
              }}
              className="min-h-[48px] rounded-full bg-primary text-on-primary text-label-md font-bold"
            >
              {user?.role === "owner" ? "Review & Decide" : "View Status"}
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                navigate(`/ledger/${apr.party_id}`);
              }}
              className="min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-on-surface text-label-md font-bold"
            >
              Open Ledger
            </button>
          </div>
        </div>
      </div>
    );
  }

  const e = item.entry;
  const rev = item.reversalEntry;
  const canUndo = !item.isCancelled && e.txn_type !== "reversal";

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-on-surface/45 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
      aria-label="Entry Details"
    >
      <div className="w-full max-w-md bg-surface rounded-t-[28px] border-t border-surface-dim shadow-2xl p-5 pb-8 max-h-[88vh] overflow-y-auto space-y-4">
        <div className="w-12 h-1.5 rounded-full bg-surface-dim mx-auto" />

        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-headline-md font-bold text-on-surface">{e.party_name}</h2>
            <p className="text-caption text-on-surface-variant">
              {new Date(e.created_at).toLocaleString()} • Recorded by{" "}
              {formatActorName(e.created_by_user_id, user?.user_id, user?.name)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close entry details"
            className="w-11 h-11 rounded-full bg-surface-container-low border border-surface-dim flex items-center justify-center shrink-0"
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>

        {/* Item Breakdown Table (Item, Qty, Rate, Total) */}
        <div className="bg-surface-container-lowest border border-surface-dim rounded-2xl p-4 space-y-2.5">
          {e.lines && e.lines.length > 0 ? (
            <>
              <div className="grid grid-cols-12 text-[11px] font-bold uppercase text-on-surface-variant pb-1 border-b border-surface-dim">
                <span className="col-span-5">Item</span>
                <span className="col-span-2 text-right">Qty</span>
                <span className="col-span-2 text-right">Rate</span>
                <span className="col-span-3 text-right">Total</span>
              </div>
              {e.lines.map((line) => (
                <div
                  key={line.sku}
                  className="grid grid-cols-12 text-caption items-center py-1 border-b border-surface-dim/50 last:border-b-0"
                >
                  <span className="col-span-5 font-semibold text-on-surface truncate pr-1">
                    {line.item_name}
                  </span>
                  <span className="col-span-2 text-right text-on-surface-variant">
                    {line.qty} {line.unit}
                  </span>
                  <span className="col-span-2 text-right text-on-surface-variant">
                    {formatRupees(line.unit_price_paise)}
                  </span>
                  <span className="col-span-3 text-right font-bold text-on-surface">
                    {formatRupees(line.line_total_paise)}
                  </span>
                </div>
              ))}
            </>
          ) : (
            <div className="flex justify-between items-center text-caption">
              <span className="text-on-surface-variant">Type</span>
              <span className="font-bold text-on-surface">
                {e.txn_type === "payment_received" ? "Payment received" : e.txn_type}
              </span>
            </div>
          )}

          <div className="flex justify-between items-center pt-2 border-t border-surface-dim">
            <span className="text-label-md font-bold text-on-surface">Total Amount</span>
            <span className="text-headline-md font-bold text-primary">
              {formatRupees(Math.abs(e.total_paise))}
            </span>
          </div>
          <div className="flex justify-between items-center text-caption text-on-surface-variant">
            <span>Customer balance after entry</span>
            <span className="font-semibold text-on-surface">
              {formatRupees(e.balance_after_paise)}
            </span>
          </div>
        </div>

        {/* If Undone/Cancelled: Show BOTH linked records with exact IDs & times */}
        {item.isCancelled && (
          <div className="bg-surface-container-low border border-surface-dim rounded-2xl p-3.5 space-y-2">
            <p className="text-caption font-bold text-on-surface">
              Audit Pair (Original + Reversal)
            </p>
            <div className="flex justify-between text-caption">
              <span className="text-on-surface-variant">
                1. Original ({e.entry_id.slice(-6)}) •{" "}
                {new Date(e.created_at).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
              <span className="font-bold text-on-surface">
                {formatRupees(Math.abs(e.total_paise))}
              </span>
            </div>
            {rev && rev.entry_id !== e.entry_id && (
              <div className="flex justify-between text-caption">
                <span className="text-on-surface-variant">
                  2. Cancelled ({rev.entry_id.slice(-6)}) •{" "}
                  {new Date(rev.created_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
                <span className="font-bold text-[#4B5563]">{formatRupees(rev.total_paise)}</span>
              </div>
            )}
          </div>
        )}

        {undoError && (
          <div className="p-3 rounded-xl bg-coral-soft border border-coral-border text-coral-deep text-caption font-semibold">
            {undoError}
          </div>
        )}

        {/* Sheet Actions */}
        <div className="space-y-2">
          <div className="grid grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => {
                onClose();
                navigate(`/receipt/${e.entry_id}`);
              }}
              className="min-h-[48px] rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">receipt_long</span>
              <span>Receipt / PDF</span>
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                navigate(`/ledger/${e.party_id}`);
              }}
              className="min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-on-surface text-label-md font-bold"
            >
              Customer Ledger
            </button>
          </div>

          {canUndo && (
            <button
              type="button"
              disabled={undoBusy}
              onClick={() => void handleUndo(e.entry_id)}
              className="w-full min-h-[48px] rounded-full bg-coral-soft border border-coral-border text-coral-deep text-label-md font-bold flex items-center justify-center gap-1.5 disabled:opacity-50"
            >
              <span className="material-symbols-outlined text-[18px]">undo</span>
              <span>{undoBusy ? "Undoing..." : "Undo Entry"}</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

/** Reusable Entry List section with summary line, newest-first order, and collapsed Cancelled group. */
export const EntryFeedList: React.FC<{
  entries: LedgerEntryRecord[];
  approvals?: ApprovalItem[];
  maxVisible?: number;
  showSummary?: boolean;
  emptySlot?: React.ReactNode;
}> = ({ entries, approvals = [], maxVisible, showSummary = true, emptySlot }) => {
  const { language } = useApp();
  const [selectedItem, setSelectedItem] = useState<UnifiedFeedItem | null>(null);
  const [showCancelled, setShowCancelled] = useState(false);

  const creditWord =
    language === "hi" || language === "hinglish" ? "Udhaar given" : "Credit given";

  const { activeItems, cancelledItems, creditGivenPaise, receivedPaise } = useMemo(
    () => buildUnifiedFeed(entries, approvals),
    [entries, approvals]
  );

  const visibleActive = maxVisible ? activeItems.slice(0, maxVisible) : activeItems;

  return (
    <div className="space-y-3">
      {showSummary && (
        <div className="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-surface-dim text-caption font-bold text-on-surface flex items-center justify-between gap-2 flex-wrap">
          <span>
            {creditWord} <span className="text-[#B45309]">{formatRupees(creditGivenPaise)}</span>
            {" · "}
            Received <span className="text-[#15803D]">{formatRupees(receivedPaise)}</span>
          </span>
        </div>
      )}

      {visibleActive.length === 0 && cancelledItems.length === 0 && emptySlot}

      <div className="space-y-2.5">
        {visibleActive.map((item) => (
          <EntryCard
            key={item.id}
            item={item}
            creditWord={creditWord}
            onTap={(it) => setSelectedItem(it)}
          />
        ))}
      </div>

      {/* Collapsed Cancelled Section at Bottom */}
      {cancelledItems.length > 0 && (
        <div className="pt-1 space-y-2">
          <button
            type="button"
            onClick={() => setShowCancelled((v) => !v)}
            className="w-full min-h-[44px] px-3.5 rounded-xl bg-surface-container-low border border-surface-dim text-caption font-bold text-on-surface-variant flex items-center justify-between"
          >
            <span className="flex items-center gap-1.5">
              <span className="material-symbols-outlined text-[16px]">undo</span>
              <span>Cancelled ({cancelledItems.length})</span>
            </span>
            <span className="material-symbols-outlined text-[18px]">
              {showCancelled ? "expand_less" : "expand_more"}
            </span>
          </button>

          {showCancelled && (
            <div className="space-y-2">
              {cancelledItems.map((item) => (
                <EntryCard
                  key={item.id}
                  item={item}
                  creditWord={creditWord}
                  onTap={(it) => setSelectedItem(it)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      <EntryDetailSheet item={selectedItem} onClose={() => setSelectedItem(null)} />
    </div>
  );
};
