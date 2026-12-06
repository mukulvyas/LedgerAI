import React from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { AppShell } from "../components/AppShell";
import { CountUpRupees } from "../components/CountUpAmount";
import { EntryFeedList } from "../components/EntryCards";
import { EmptyCounterIllustration } from "../components/Illustrations";
import { LANGUAGE_OPTIONS } from "../i18n";
import { formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

const QUICK_PHRASES_BY_LANG: Record<string, string[]> = {
  en: [
    "10 kg rice + 2L oil credit for Ramesh",
    "Ramesh paid ₹1,000 by UPI",
    "Undo last entry",
  ],
  hi: [
    "मुरुगन को 5 लीटर तेल उधार लिख दो",
    "रमेश ने 1000 जमा किए",
    "वापस लो",
  ],
  ta: [
    "முருகனுக்கு 5 லிட்டர் எண்ணெய் கடன்",
    "ரமேஷ் நாயுடு 1000 வரவு",
    "ரத்து செய்",
  ],
  te: [
    "మురుగన్ కు 5 లీటర్ నూనె అప్పు",
    "రమేష్ నాయుడు 1000 జమ",
    "రద్దు చేయి",
  ],
  kn: [
    "ಮುರುಗನ್ ಗೆ 5 ಲೀಟರ್ ಎಣ್ಣೆ ಉದ್ರಿ",
    "ರಮೇಶ್ ನಾಯ್ಡು 1000 ಜಮಾ",
    "ರದ್ದು ಮಾಡು",
  ],
  mr: [
    "मुरुगन साठी 5 लिटर तेल उधार",
    "रमेश ने 1000 जमा दिले",
    "रद्द करा",
  ],
  bn: [
    "মুরুগান কে 5 লিটার তেল বাকি",
    "রমেশ নাইডু 1000 জমা",
    "বাতিল করো",
  ],
};

/**
 * Staff Home (/staff):
 * Friendly shop assistant home with short untrimmed greeting, hero "Speak. It's done." card,
 * 3 colourful stat cards, and Today's Entries using shared high-clarity EntryCard + Detail Sheet.
 */
export const StaffDashboardScreen: React.FC = () => {
  const {
    dict,
    user,
    shop,
    language,
    apiError,
    entries,
    todaysCreditPaise,
    lowStockCount,
    pendingApprovalsCount,
    approvals,
    setVoiceSheetOpen,
    startVoiceSession,
    sendVoiceText,
  } = useApp();
  const navigate = useNavigate();

  const currentLangLabel =
    LANGUAGE_OPTIONS.find((l) => l.code === language)?.englishName || "English";
  const quickPhrases =
    QUICK_PHRASES_BY_LANG[language === "hinglish" ? "hi" : language === "tanglish" ? "ta" : language] ||
    QUICK_PHRASES_BY_LANG.en;
  const pendingList = approvals.filter((a) => a.status === "pending");
  const firstName = (user?.name || "Raju").trim().split(" ")[0];
  const lowStockLabel = `${lowStockCount} ${lowStockCount === 1 ? "item" : "items"}`;

  const handleHeroMicTap = async () => {
    setVoiceSheetOpen(true);
    await startVoiceSession();
  };

  const handleQuickPhrase = async (phrase: string) => {
    setVoiceSheetOpen(true);
    await startVoiceSession();
    setTimeout(() => sendVoiceText(phrase), 350);
  };

  return (
    <AppShell>
      {apiError && (
        <div className="mb-3 p-3 rounded-xl bg-coral-soft border border-coral-border text-coral-deep text-caption font-semibold">
          Backend disconnected: {apiError}
        </div>
      )}

      {/* 1. Short Un-truncated Friendly Greeting + Language Selector */}
      <section className="flex items-center justify-between gap-3 mb-4">
        <div className="min-w-0">
          <h1 className="text-headline-lg font-bold text-on-surface leading-tight whitespace-nowrap">
            Hi, {firstName}
          </h1>
          <p className="text-caption text-on-surface-variant font-medium mt-0.5 truncate">
            {shop?.name || "Sri Lakshmi Traders"}
          </p>
        </div>

        <button
          type="button"
          onClick={() => navigate("/setup")}
          className="shrink-0 min-h-[48px] px-4 rounded-full bg-surface-container-lowest border border-surface-dim text-primary text-caption font-bold flex items-center gap-1.5 shadow-sm active:scale-95 transition-transform"
        >
          <span className="material-symbols-outlined text-[18px]">translate</span>
          <span>{currentLangLabel}</span>
        </button>
      </section>

      {/* 2. Hero Voice Assistant Card ("Speak. It's done.") */}
      <section className="bg-surface-container-lowest border border-surface-dim rounded-[24px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col items-center text-center mb-5">
        <span className="px-3 py-1 rounded-full bg-marigold-soft text-marigold-deep text-caption font-bold tracking-wide mb-3">
          Speak. It&apos;s done.
        </span>

        <div className="relative flex items-center justify-center my-1">
          <div className="absolute w-28 h-28 rounded-full bg-primary-fixed opacity-85 animate-ping pointer-events-none" />
          <motion.button
            whileTap={{ scale: 0.94 }}
            type="button"
            onClick={() => void handleHeroMicTap()}
            aria-label={dict.home.tapAndSpeak}
            className="relative z-10 w-20 h-20 rounded-full bg-primary text-on-primary flex items-center justify-center shadow-[0_10px_24px_rgba(37,49,133,0.32)] border-4 border-primary-fixed"
          >
            <span className="material-symbols-outlined text-[36px]">mic</span>
          </motion.button>
        </div>

        <h2 className="text-body-lg font-bold text-on-surface mt-3">{dict.home.tapAndSpeak}</h2>
        <p className="text-caption text-on-surface-variant mt-0.5">
          Hindi, Tamil, Telugu, Kannada, Marathi, Bengali or English
        </p>

        {/* Tappable Example Phrases */}
        <div className="w-full flex flex-wrap justify-center gap-2 mt-4">
          {quickPhrases.map((phrase) => (
            <button
              key={phrase}
              type="button"
              onClick={() => void handleQuickPhrase(phrase)}
              className="min-h-[40px] px-3 py-1.5 rounded-full bg-surface-container-low border border-surface-dim text-caption font-semibold text-primary active:scale-95 transition-transform"
            >
              “{phrase}”
            </button>
          ))}
        </div>
      </section>

      {/* Pending Owner Approval Alert (if any) */}
      {pendingList.length > 0 && (
        <button
          type="button"
          onClick={() => navigate(`/approvals/waiting/${pendingList[0].proposal_id}`)}
          className="w-full mb-4 min-h-[56px] p-4 rounded-[20px] bg-coral-soft border border-coral-border text-left flex items-center justify-between gap-3 shadow-sm active:scale-[0.99] transition-transform"
        >
          <div className="min-w-0">
            <p className="text-label-md font-bold text-coral-deep">
              {pendingList.length} {pendingList.length === 1 ? "entry" : "entries"} waiting for
              owner
            </p>
            <p className="text-caption text-on-surface-variant truncate">
              {pendingList[0].party_name} • {formatRupees(pendingList[0].amount_paise)}
            </p>
          </div>
          <span className="w-10 h-10 rounded-full bg-surface-container-lowest text-coral-deep flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-[20px]">hourglass_top</span>
          </span>
        </button>
      )}

      {/* 3. Three Colourful Stat Cards */}
      <section className="grid grid-cols-3 gap-2.5 mb-6">
        <button
          type="button"
          onClick={() => navigate("/ledger")}
          className="min-h-[92px] p-3 rounded-[20px] bg-primary-fixed border border-primary-fixed-dim text-left flex flex-col justify-between shadow-sm active:scale-[0.97] transition-transform"
        >
          <span className="text-[11px] font-bold text-primary leading-tight">
            {dict.home.todaysCredit}
          </span>
          <CountUpRupees
            paise={todaysCreditPaise}
            className="text-headline-md font-bold text-primary mt-2"
          />
        </button>

        <button
          type="button"
          onClick={() => navigate("/stock")}
          className="min-h-[92px] p-3 rounded-[20px] bg-marigold-soft border border-marigold text-left flex flex-col justify-between shadow-sm active:scale-[0.97] transition-transform"
        >
          <span className="text-[11px] font-bold text-marigold-deep leading-tight">
            Running low
          </span>
          <span className="text-headline-md font-bold text-marigold-deep mt-2">{lowStockLabel}</span>
        </button>

        <button
          type="button"
          onClick={() =>
            pendingList[0]
              ? navigate(`/approvals/waiting/${pendingList[0].proposal_id}`)
              : navigate("/ledger")
          }
          className="min-h-[92px] p-3 rounded-[20px] bg-coral-soft border border-coral-border text-left flex flex-col justify-between shadow-sm active:scale-[0.97] transition-transform"
        >
          <span className="text-[11px] font-bold text-coral-deep leading-tight">
            Waiting approval
          </span>
          <span className="text-headline-md font-bold text-coral-deep mt-2">
            {pendingApprovalsCount} pending
          </span>
        </button>
      </section>

      {/* 4. Today's Entries (Clean Unified Cards, Summary Line, Collapsed Cancelled Group) */}
      <section className="flex flex-col">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-headline-md font-bold text-on-surface">{dict.home.todaysEntries}</h2>
          <button
            type="button"
            onClick={() => navigate("/ledger")}
            className="min-h-[48px] px-2 text-caption font-bold text-primary flex items-center"
          >
            <span>{dict.home.seeAll}</span>
            <span className="material-symbols-outlined text-[18px]">chevron_right</span>
          </button>
        </div>

        <EntryFeedList
          entries={entries}
          approvals={approvals}
          emptySlot={
            <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-6 text-center space-y-2 shadow-sm">
              <EmptyCounterIllustration />
              <p className="text-label-md font-bold text-on-surface">Ready for your first entry</p>
              <p className="text-caption text-on-surface-variant">
                Tap Speak below to record your first sale or payment.
              </p>
            </div>
          }
        />
      </section>
    </AppShell>
  );
};
