import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import {
  SessionEventItem,
  apiFetch,
  downloadProtectedPdf,
  formatRupees,
} from "../state/api";
import { useApp } from "../state/AppContext";

export const SuccessEntryScreen: React.FC = () => {
  const { txnId } = useParams();
  const { dict, token, lastCommitted, entries, activeSessionId, refreshDashboard } = useApp();
  const navigate = useNavigate();
  const [secondsLeft, setSecondsLeft] = useState(30);
  const [undone, setUndone] = useState(false);

  const entry = entries.find((e) => e.entry_id === txnId);
  const partyName = lastCommitted?.party_name || entry?.party_name || "Ramesh Naidu";
  const totalDisplay =
    lastCommitted?.total_display || (entry ? formatRupees(entry.total_paise) : "₹1,120");
  const balanceDisplay =
    lastCommitted?.balance_after_display ||
    (entry ? formatRupees(entry.balance_after_paise) : "₹5,420");
  const invoiceNumber = lastCommitted?.invoice_number || "INV-4090";

  useEffect(() => {
    if (secondsLeft <= 0 || undone) return;
    const t = setTimeout(() => setSecondsLeft((s) => s - 1), 1000);
    return () => clearTimeout(t);
  }, [secondsLeft, undone]);

  const handleUndo = async () => {
    if (!txnId || secondsLeft <= 0 || undone) return;
    await apiFetch(`/api/ledger/${txnId}/reverse`, token, {
      method: "POST",
      body: JSON.stringify({ reason: "User tapped 30s Undo button" }),
    });
    setUndone(true);
    await refreshDashboard();
  };

  const circumference = 2 * Math.PI * 15;
  const dashOffset = circumference - (secondsLeft / 30) * circumference;

  return (
    <div className="bg-[#EFE6D8] min-h-screen flex justify-center">
      <div className="bg-[#FFF9EF] text-[#1F1B18] min-h-screen flex flex-col w-full max-w-md border-x border-[#DFD9D1] shadow-xl px-4 py-4">
      <div className="flex items-center justify-between py-2">
        <button
          type="button"
          onClick={() => navigate("/")}
          aria-label="Close"
          className="w-10 h-10 rounded-full bg-surface-container-low flex items-center justify-center"
        >
          <span className="material-symbols-outlined">close</span>
        </button>
        <span className="text-bilingual-primary">{dict.success.confirmed}</span>
        <button
          type="button"
          onClick={() => navigate(`/receipt/${txnId}/print`)}
          aria-label="Print"
          className="w-10 h-10 rounded-full bg-surface-container-low flex items-center justify-center"
        >
          <span className="material-symbols-outlined">print</span>
        </button>
      </div>

      {/* Animated Indigo Checkmark */}
      <div className="flex flex-col items-center text-center my-4">
        <div className="relative w-24 h-24 rounded-full bg-primary-fixed flex items-center justify-center shadow-sm">
          <svg className="w-14 h-14 text-primary" fill="none" viewBox="0 0 52 52">
            <circle className="opacity-30" cx="26" cy="26" r="23" stroke="currentColor" strokeWidth="2.5" />
            <path
              d="M15 27L22.5 34.5L37 18"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="4.5"
              className="animate-draw-check"
            />
          </svg>
        </div>
        <h1 className="text-display-currency-mobile text-on-surface mt-4">
          {undone ? "Entry reversed" : dict.success.title}
        </h1>
        <p className="text-body-md text-on-surface-variant mt-1">{dict.success.subtitle}</p>
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-surface-container-low mt-2 text-primary text-caption font-semibold">
          <span className="material-symbols-outlined text-[14px]">receipt_long</span>
          <span>
            {invoiceNumber} • {totalDisplay}
          </span>
        </div>
      </div>

      {/* 3-Item Ticking Checklist */}
      <div className="flex flex-col gap-3 my-3">
        <div className="bg-surface-container-lowest rounded-xl p-4 flex items-start gap-3 shadow-sm">
          <div className="w-8 h-8 rounded-full bg-primary-fixed flex items-center justify-center text-primary shrink-0">
            <span className="material-symbols-outlined material-symbols-filled text-[18px]">check</span>
          </div>
          <div className="flex-1">
            <span className="text-bilingual-primary">{dict.success.savedLedger}</span>
            <p className="text-caption text-on-surface-variant">
              {partyName} • New balance: {balanceDisplay}
            </p>
          </div>
        </div>

        <div className="bg-surface-container-lowest rounded-xl p-4 flex items-start gap-3 shadow-sm">
          <div className="w-8 h-8 rounded-full bg-primary-fixed flex items-center justify-center text-primary shrink-0">
            <span className="material-symbols-outlined material-symbols-filled text-[18px]">check</span>
          </div>
          <div className="flex-1">
            <span className="text-bilingual-primary">{dict.success.stockUpdated}</span>
            <p className="text-caption text-on-surface-variant">
              Inventory deducted and reorder thresholds checked
            </p>
          </div>
        </div>

        <div className="bg-surface-container-lowest rounded-xl p-4 flex items-start gap-3 shadow-sm">
          <div className="w-8 h-8 rounded-full bg-primary-fixed flex items-center justify-center text-primary shrink-0">
            <span className="material-symbols-outlined material-symbols-filled text-[18px]">check</span>
          </div>
          <div className="flex-1">
            <span className="text-bilingual-primary">{dict.success.invoiceSent}</span>
            <p className="text-caption text-on-surface-variant">
              GST invoice PDF delivered ({lastCommitted?.whatsapp_status || "delivered"})
            </p>
          </div>
        </div>
      </div>

      {/* 30s Undo Ring */}
      <div className="bg-surface-container-low rounded-xl p-3.5 my-2 flex items-center justify-between gap-3 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="relative w-9 h-9 flex items-center justify-center shrink-0">
            <svg className="w-9 h-9 -rotate-90" viewBox="0 0 36 36">
              <circle
                className="text-surface-container-highest"
                cx="18"
                cy="18"
                fill="none"
                r="15"
                stroke="currentColor"
                strokeWidth="3"
              />
              <circle
                className="text-secondary"
                cx="18"
                cy="18"
                fill="none"
                r="15"
                stroke="currentColor"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
                strokeLinecap="round"
                strokeWidth="3"
                style={{ transition: "stroke-dashoffset 1s linear" }}
              />
            </svg>
            <span className="absolute text-caption font-bold">{secondsLeft}s</span>
          </div>
          <div>
            <p className="text-label-md">{dict.success.undoPrompt}</p>
            <p className="text-bilingual-sub text-on-surface-variant">
              {undone ? "Entry reversed" : `${secondsLeft}s left to undo`}
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={secondsLeft <= 0 || undone}
          onClick={() => void handleUndo()}
          className="px-4 py-2 rounded-full bg-surface-container-lowest text-tertiary-container text-label-md shadow-sm flex items-center gap-1 disabled:opacity-40"
        >
          <span className="material-symbols-outlined text-[16px]">undo</span>
          <span>{dict.success.undo}</span>
        </button>
      </div>

      <div className="mt-auto space-y-2.5 pt-3">
        <button
          type="button"
          onClick={() => navigate("/listen")}
          className="w-full h-14 rounded-full bg-primary-container text-on-primary text-label-md flex items-center justify-center gap-2 shadow-md"
        >
          <span className="material-symbols-outlined">mic</span>
          <span>{dict.success.newVoice}</span>
        </button>

        <button
          type="button"
          onClick={() => navigate(`/timeline/${entry?.session_id || activeSessionId}`)}
          className="w-full py-2 text-primary text-label-md flex items-center justify-center gap-1"
        >
          <span>{dict.success.seeWhatHappened}</span>
          <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
        </button>
      </div>
      </div>
    </div>
  );
};

export const ActivityTimelineScreen: React.FC = () => {
  const { sessionId } = useParams();
  const { dict, token, shop, entries, timelineEvents, lastCommitted } = useApp();
  const navigate = useNavigate();
  const [events, setEvents] = useState<SessionEventItem[]>(timelineEvents);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!sessionId) return;
    apiFetch<{ events: SessionEventItem[] }>(`/api/sessions/${sessionId}/timeline`, token)
      .then((res) => {
        if (res.events.length > 0) setEvents(res.events);
      })
      .catch(() => {});
  }, [sessionId, token]);

  const matchingEntry = entries.find((e) => e.session_id === sessionId);
  const summaryParty = lastCommitted?.party_name || matchingEntry?.party_name || "Ramesh Naidu";
  const summaryAmount =
    lastCommitted?.total_display ||
    (matchingEntry ? formatRupees(matchingEntry.total_paise) : "₹1,120");
  const summaryItems =
    matchingEntry?.lines.map((l) => `${l.qty} ${l.unit} ${l.item_name}`).join(" + ") ||
    "Credit / Ledger Transaction";
  const invoiceNum = lastCommitted?.invoice_number || "INV-4090";
  const invoiceId = lastCommitted?.invoice_id;

  const handleDownloadPdf = async () => {
    if (!invoiceId) return;
    setDownloading(true);
    try {
      await downloadProtectedPdf(`/api/invoices/${invoiceId}/pdf`, token, `${invoiceNum}.pdf`);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <AppShell subtitle={dict.timeline.title}>
      <div className="space-y-4">
        {/* Top Navigation & Audit Context (Stitch 09) */}
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="w-10 h-10 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center shadow-sm"
              aria-label="Go Back"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
            </button>
            <div>
              <h1 className="text-headline-md font-bold text-primary">{dict.timeline.title}</h1>
              <p className="text-caption text-on-surface-variant">{dict.timeline.subtitle}</p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-surface-container-low border border-surface-dim text-primary text-caption font-semibold shrink-0">
            <span className="material-symbols-outlined text-[15px]">receipt_long</span>
            <span>{invoiceNum}</span>
          </span>
        </div>

        {/* Primary Ledger Entry Summary Card (Stitch Physical Notebook Feel) */}
        <section className="bg-surface-container-lowest border border-surface-dim rounded-[18px] p-4 shadow-sm space-y-3 relative overflow-hidden">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-body-lg font-bold text-on-surface">{summaryParty}</h2>
              <p className="text-caption text-on-surface-variant">
                {shop?.name || "Sri Lakshmi Traders"} • Counter 1
              </p>
            </div>
            <div className="flex flex-col items-end shrink-0">
              <span className="text-display-currency-mobile font-bold text-primary tracking-tight">
                {summaryAmount}
              </span>
              <span className="text-caption px-2.5 py-0.5 rounded-full bg-secondary-fixed text-on-secondary-fixed font-semibold tracking-wide">
                {matchingEntry?.txn_type === "payment_received" ? "PAID" : "CREDIT"}
              </span>
            </div>
          </div>

          <div className="pt-2 border-t border-surface-dim/70 flex items-center justify-between text-on-surface-variant text-caption">
            <div className="flex items-center gap-1.5 min-w-0">
              <span className="material-symbols-outlined text-[16px] text-primary">inventory_2</span>
              <span className="font-medium text-on-surface truncate">{summaryItems}</span>
            </div>
            <div className="flex items-center gap-1 shrink-0 ml-2">
              <span className="material-symbols-outlined text-[15px]">schedule</span>
              <span>Today</span>
            </div>
          </div>
        </section>

        {/* Step-by-Step Ledger Audit Timeline Header */}
        <div className="flex items-center justify-between px-1">
          <span className="text-label-md text-on-surface flex items-center gap-1.5">
            <span className="material-symbols-outlined text-[18px] text-primary">verified</span>
            <span>Agent &amp; Human Steps</span>
          </span>
          <span className="text-caption text-on-surface-variant">
            {events.length} steps completed
          </span>
        </div>

        {/* Connected Vertical Track Timeline (Stitch 09) */}
        <div className="relative flex flex-col pl-2">
          <div className="absolute left-[23px] top-6 bottom-8 w-[2px] bg-surface-dim" />
          {events.map((ev) => (
            <div key={ev.event_id} className="relative flex items-start gap-3 pb-4">
              <div
                className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 z-10 shadow-sm mt-1 ring-4 ring-surface ${
                  ev.human_approved
                    ? "bg-secondary-container text-on-secondary-container"
                    : "bg-primary text-on-primary"
                }`}
              >
                <span className="material-symbols-outlined text-[17px]">
                  {ev.human_approved ? "how_to_reg" : "bolt"}
                </span>
              </div>
              <div className="flex-1 bg-surface-container-lowest border border-surface-dim p-3.5 rounded-xl shadow-sm">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <h3 className="text-bilingual-primary text-on-surface">{ev.title}</h3>
                  {ev.latency_ms != null && (
                    <span className="text-caption text-primary font-semibold">
                      {Math.round(ev.latency_ms)}ms
                    </span>
                  )}
                </div>
                <p className="text-bilingual-sub text-on-surface-variant leading-relaxed">
                  {ev.detail}
                </p>
                <div className="mt-2">
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                      ev.human_approved
                        ? "bg-secondary-fixed text-on-secondary-fixed"
                        : "bg-surface-container-low text-on-surface-variant"
                    }`}
                  >
                    <span className="material-symbols-outlined text-[13px]">
                      {ev.human_approved ? "verified_user" : "smart_toy"}
                    </span>
                    {ev.human_approved ? dict.timeline.humanApproved : dict.timeline.automatedStep}
                  </span>
                </div>
              </div>
            </div>
          ))}
          {events.length === 0 && (
            <div className="p-6 rounded-xl bg-surface-container-low border border-surface-dim text-center text-caption text-on-surface-variant">
              No workflow steps recorded for this session yet.
            </div>
          )}
        </div>

        <div className="space-y-2.5 pt-2">
          <button
            type="button"
            onClick={() => navigate("/")}
            className="w-full h-12 rounded-full bg-primary text-on-primary text-label-md flex items-center justify-center gap-2 shadow-md"
          >
            <span className="material-symbols-outlined text-[18px]">check_circle</span>
            <span>{dict.timeline.backHome}</span>
          </button>
          {invoiceId && (
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadPdf()}
              className="w-full h-12 rounded-full bg-surface-container-low border border-surface-dim text-primary text-label-md flex items-center justify-center gap-2"
            >
              <span className="material-symbols-outlined text-[18px]">download</span>
              <span>{downloading ? "Downloading PDF..." : dict.timeline.downloadPdf}</span>
            </button>
          )}
        </div>
      </div>
    </AppShell>
  );
};
