import React from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { AppShell } from "../components/AppShell";
import { LANGUAGE_OPTIONS } from "../i18n";
import { formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

export const HomeDashboardScreen: React.FC = () => {
  const {
    dict,
    user,
    shop,
    language,
    entries,
    todaysCreditPaise,
    lowStockCount,
    pendingApprovalsCount,
    approvals,
    startVoiceSession,
  } = useApp();
  const navigate = useNavigate();

  const currentLangLabel =
    LANGUAGE_OPTIONS.find((l) => l.code === language)?.englishName || "English";

  const handleMicTap = async () => {
    await startVoiceSession();
    navigate("/listen");
  };

  return (
    <AppShell subtitle={dict.nav.home}>
      {/* Greeting & Language Switcher */}
      <section className="flex items-center justify-between py-2">
        <div className="flex items-center gap-3 min-w-0 pr-2">
          <div className="w-12 h-12 rounded-full bg-primary-fixed text-primary font-headline-md flex items-center justify-center shrink-0">
            {(user?.name || "S").slice(0, 1).toUpperCase()}
          </div>
          <div className="flex flex-col min-w-0">
            <h1 className="text-headline-md font-bold text-on-surface truncate">
              {dict.home.hello}, {user?.name || "Suresh"}
            </h1>
            <p className="text-caption text-on-surface-variant truncate">
              {shop?.name || "Sri Lakshmi Traders"}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => navigate("/setup")}
          className="shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-surface-container-high text-on-surface-variant hover:bg-surface-container-highest transition-colors"
        >
          <span className="text-sm">🌐</span>
          <span className="text-caption font-semibold text-primary">{currentLangLabel}</span>
          <span className="material-symbols-outlined text-[16px]">expand_more</span>
        </button>
      </section>

      {/* Hero 84px Voice Mic Button */}
      <section className="flex flex-col items-center justify-center my-6">
        <div className="relative flex items-center justify-center">
          <div className="absolute w-28 h-28 rounded-full bg-primary-fixed opacity-70 animate-ping pointer-events-none" />
          <div className="absolute w-24 h-24 rounded-full bg-surface-container-highest opacity-90 pointer-events-none" />
          <motion.button
            whileTap={{ scale: 0.92 }}
            type="button"
            onClick={() => void handleMicTap()}
            aria-label={dict.home.tapAndSpeak}
            className="relative z-10 w-[84px] h-[84px] rounded-full bg-primary-container text-on-primary flex items-center justify-center shadow-xl"
          >
            <span className="material-symbols-outlined text-[38px]">mic</span>
          </motion.button>
        </div>

        <div className="flex flex-col items-center mt-3 text-center">
          <span className="text-body-lg font-bold text-on-surface">{dict.home.tapAndSpeak}</span>
          <span className="text-bilingual-sub text-on-surface-variant">{dict.home.tapHint}</span>
        </div>

        <div className="w-full mt-4 p-4 rounded-xl bg-surface-container-lowest shadow-sm flex items-start gap-3">
          <span className="material-symbols-outlined material-symbols-filled text-primary-container text-[24px] shrink-0 mt-0.5">
            format_quote
          </span>
          <div className="flex flex-col min-w-0">
            <span className="text-caption font-semibold uppercase tracking-wider text-outline">
              {dict.home.trySaying}
            </span>
            <p className="text-bilingual-primary font-medium text-on-surface mt-0.5 leading-snug">
              “{dict.home.sampleQuote}”
            </p>
          </div>
        </div>
      </section>

      {/* 3 Compact Operational Summary Tiles */}
      <section className="grid grid-cols-3 gap-2.5 mb-6">
        <button
          type="button"
          onClick={() => navigate("/ledger")}
          className="flex flex-col p-3 rounded-xl bg-surface-container-lowest shadow-sm text-left"
        >
          <span className="text-caption text-on-surface-variant truncate">
            {dict.home.todaysCredit}
          </span>
          <span className="text-headline-md font-bold text-primary-container truncate mt-1">
            {formatRupees(todaysCreditPaise)}
          </span>
        </button>

        <button
          type="button"
          onClick={() => navigate("/stock")}
          className="flex flex-col p-3 rounded-xl bg-surface-container-lowest shadow-sm text-left"
        >
          <div className="flex items-center justify-between w-full">
            <span className="text-caption text-on-surface-variant truncate">
              {dict.home.lowStock}
            </span>
            {lowStockCount > 0 && (
              <span className="w-2 h-2 rounded-full bg-secondary-container shrink-0" />
            )}
          </div>
          <span className="text-headline-md font-bold text-on-surface truncate mt-1">
            {lowStockCount} items
          </span>
        </button>

        <button
          type="button"
          onClick={() => {
            const firstPending = approvals.find((a) => a.status === "pending");
            if (firstPending) {
              navigate(`/approvals/${firstPending.approval_id}`);
            } else {
              navigate("/ledger");
            }
          }}
          className="flex flex-col p-3 rounded-xl bg-surface-container-lowest shadow-sm text-left"
        >
          <div className="flex items-center justify-between w-full">
            <span className="text-caption text-on-surface-variant truncate">
              {dict.home.needsApproval}
            </span>
            {pendingApprovalsCount > 0 && (
              <span className="w-2 h-2 rounded-full bg-secondary-container shrink-0" />
            )}
          </div>
          <div className="flex items-center gap-1.5 mt-1">
            <span className="text-headline-md font-bold text-on-surface">
              {pendingApprovalsCount}
            </span>
            {pendingApprovalsCount > 0 && (
              <span className="px-1.5 py-0.5 rounded bg-secondary-fixed text-on-secondary-fixed text-[10px] font-bold">
                New
              </span>
            )}
          </div>
        </button>
      </section>

      {/* Recent Entries */}
      <section className="flex flex-col">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-baseline gap-1.5">
            <h2 className="text-headline-md font-bold text-on-surface">{dict.home.todaysEntries}</h2>
            <span className="text-caption text-on-surface-variant">{dict.home.recent}</span>
          </div>
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            className="text-caption font-semibold text-primary-container flex items-center"
          >
            {dict.home.seeAll}
            <span className="material-symbols-outlined text-[16px] ml-0.5">chevron_right</span>
          </button>
        </div>

        <div className="flex flex-col gap-3">
          {entries.length === 0 ? (
            <div className="p-4 rounded-xl bg-surface-container-lowest shadow-sm text-caption text-on-surface-variant text-center">
              No entries yet today. Tap the microphone to record your first sale or credit entry.
            </div>
          ) : (
            entries.slice(0, 3).map((e) => {
              const initials = e.party_name
                .split(" ")
                .map((w) => w[0])
                .join("")
                .slice(0, 2)
                .toUpperCase();
              const summary = e.lines.map((l) => `${l.qty} ${l.unit} ${l.item_name}`).join(", ");
              return (
                <button
                  key={e.entry_id}
                  type="button"
                  onClick={() => navigate(`/ledger/${e.party_id}`)}
                  className="p-4 rounded-xl bg-surface-container-lowest shadow-sm flex items-center justify-between text-left"
                >
                  <div className="flex items-center gap-3 min-w-0 pr-2">
                    <div className="w-10 h-10 rounded-full bg-primary-fixed flex items-center justify-center text-primary-container text-label-md font-bold shrink-0">
                      {initials}
                    </div>
                    <div className="flex flex-col min-w-0">
                      <span className="text-bilingual-primary font-bold text-on-surface truncate">
                        {e.party_name}
                      </span>
                      <span className="text-caption text-on-surface-variant truncate">
                        {summary || e.txn_type}
                      </span>
                    </div>
                  </div>
                  <div className="flex flex-col items-end shrink-0">
                    <span className="text-headline-md font-bold text-on-surface">
                      {formatRupees(e.total_paise)}
                    </span>
                    <span className="mt-1 px-2 py-0.5 rounded-full bg-primary-container text-on-primary text-[11px] font-semibold">
                      {e.reversed_by_entry_id ? "Reversed" : dict.home.saved}
                    </span>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </section>
    </AppShell>
  );
};
