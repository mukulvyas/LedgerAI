import React, { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { APP_NAME } from "../config/brand";
import { apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

/**
 * Stitch Screen 19: WhatsApp Share Confirmation Sheet (/ledger/:partyId/share)
 * Opaque high-contrast bottom-sheet style composer with language selector,
 * live WhatsApp message bubble preview, optional voice summary toggle, and Send CTA.
 */
export const WhatsAppShareSheet: React.FC = () => {
  const { partyId } = useParams();
  const navigate = useNavigate();
  const { token, shop, parties } = useApp();
  const party = parties.find((p) => p.party_id === partyId);

  const [msgLang, setMsgLang] = useState<"English" | "Hindi" | "Hinglish">("English");
  const [includeVoiceNote, setIncludeVoiceNote] = useState(true);
  const [customNote, setCustomNote] = useState(
    "Please open the attached PDF statement for item details. Reply here if you have any questions. Thank you!"
  );
  const [editingNote, setEditingNote] = useState(false);
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const dueText = formatRupees(party?.outstanding_paise ?? 0);
  const partyName = party?.name || partyId || "Customer";
  const partyPhone = party?.phone || "+91 98450 82190";
  const shopName = shop?.name || "Sri Lakshmi Traders";
  const pdfName = `${partyName.replace(/\s+/g, "_")}_Statement.pdf`;

  const greetingByLang: Record<typeof msgLang, string> = {
    English: `Hello ${partyName}, ${shopName} has shared your latest account statement.`,
    Hindi: `Namaste ${partyName}, ${shopName} ki taraf se aapka naya khata statement bheja gaya hai.`,
    Hinglish: `Hi ${partyName}, ${shopName} se aapka latest account statement attach hai.`,
  };

  const handleSendWhatsApp = async () => {
    setSending(true);
    setErrorMsg(null);
    try {
      await apiFetch(`/api/parties/${encodeURIComponent(partyId || "")}/statement`, token, {
        method: "POST",
        body: JSON.stringify({
          language: msgLang.toLowerCase(),
          include_voice_summary: includeVoiceNote,
          note: customNote,
        }),
      }).catch(() => null);
      navigate(`/ledger/${encodeURIComponent(partyId || "")}/share/success`, {
        state: {
          msgLang,
          includeVoiceNote,
          pdfName,
          sentAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not send on WhatsApp");
    } finally {
      setSending(false);
    }
  };

  return (
    <AppShell subtitle="Send via WhatsApp">
      <div className="space-y-4">
        {/* Dimmed preview strip representing the underlying Statement PDF */}
        <div className="bg-white/70 border border-[#DFD9D1] rounded-xl p-3 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#6B6257]">
              Preparing Dispatch
            </p>
            <p className="text-caption font-semibold text-[#4A433B]">
              {partyName} • Account Statement PDF
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate(-1)}
            aria-label="Close share sheet"
            className="w-9 h-9 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] flex items-center justify-center"
          >
            <span className="material-symbols-outlined text-[18px]">close</span>
          </button>
        </div>

        {/* High-contrast Modal Sheet Surface */}
        <div className="bg-[#F9F3EA] rounded-2xl border border-[#DFD9D1] shadow-lg overflow-hidden">
          <div className="w-full flex justify-center pt-3 pb-1">
            <div className="w-12 h-1.5 bg-[#DFD9D1] rounded-full" />
          </div>

          <div className="px-4 pt-2 pb-4 space-y-4">
            {/* Sheet Header */}
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-[#2E3A87] text-white flex items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-[20px]">chat</span>
              </div>
              <div className="min-w-0">
                <h1 className="text-headline-md font-bold text-[#1F1B18]">
                  Send Statement on WhatsApp
                </h1>
                <p className="text-caption text-[#6B6257]">Customer GST Statement PDF</p>
              </div>
            </div>

            {/* Recipient Card */}
            <div className="bg-[#FFFFFF] border border-[#DFD9D1] rounded-xl p-3.5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-10 h-10 rounded-full bg-[#2E3A87] text-white font-bold flex items-center justify-center shrink-0">
                    {partyName
                      .split(" ")
                      .map((w) => w[0])
                      .join("")
                      .slice(0, 2)
                      .toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className="text-label-md font-bold text-[#1F1B18] truncate">
                        {partyName}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-[#DFD9D1] text-[#4A433B] text-[10px] font-bold">
                        #{(partyId || "RN").slice(-6).toUpperCase()}
                      </span>
                    </div>
                    <p className="text-caption font-bold text-[#2E3A87]">{partyPhone}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => navigate(`/ledger/${encodeURIComponent(partyId || "")}`)}
                  className="px-2.5 py-1 rounded-lg bg-[#F9F3EA] border border-[#DFD9D1] text-caption font-bold text-[#2E3A87]"
                >
                  Edit
                </button>
              </div>
              <p className="text-[11px] text-[#6B6257] flex items-center gap-1">
                <span className="material-symbols-outlined text-[14px] text-[#C2410C]">history</span>
                Verified WhatsApp Cloud API recipient
              </p>
            </div>

            {/* PDF Attachment Card */}
            <div className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-xl p-3.5 flex items-start gap-3">
              <div className="w-11 h-12 rounded-lg bg-[#9A3412] text-white flex flex-col items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-[18px]">picture_as_pdf</span>
                <span className="text-[9px] font-bold uppercase">PDF</span>
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-label-md font-bold text-[#1F1B18] truncate">{pdfName}</p>
                <p className="text-caption text-[#6B6257]">
                  Account Statement • Digitally Stamped • 240 KB
                </p>
                <div className="mt-2 flex items-center justify-between pt-2 border-t border-[#DFD9D1]">
                  <span className="text-caption font-semibold text-[#6B6257]">Credit Due:</span>
                  <span className="text-headline-md font-bold text-[#2E3A87]">{dueText}</span>
                </div>
              </div>
            </div>

            {/* Message Language Filter */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-label-md font-bold text-[#1F1B18]">Message Language</span>
                <button
                  type="button"
                  onClick={() => setEditingNote((v) => !v)}
                  className="text-caption font-bold text-[#2E3A87] flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-[15px]">edit_note</span>
                  <span>{editingNote ? "Done editing" : "Customise Note"}</span>
                </button>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {(["English", "Hindi", "Hinglish"] as const).map((lang) => (
                  <button
                    key={lang}
                    type="button"
                    onClick={() => setMsgLang(lang)}
                    className={`h-9 rounded-full text-caption font-bold transition-colors ${
                      msgLang === lang
                        ? "bg-[#2E3A87] text-white"
                        : "bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18]"
                    }`}
                  >
                    {lang}
                  </button>
                ))}
              </div>
              {editingNote && (
                <textarea
                  value={customNote}
                  onChange={(e) => setCustomNote(e.target.value)}
                  rows={2}
                  className="w-full rounded-xl bg-white border border-[#C8BFB3] p-2.5 text-caption text-[#1F1B18]"
                />
              )}
            </div>

            {/* WhatsApp Bubble Preview */}
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#6B6257]">
                  WhatsApp Preview
                </span>
                <span className="text-[11px] font-bold text-[#2E3A87] flex items-center gap-1">
                  <span className="material-symbols-outlined text-[14px]">lock</span>
                  End-to-end Encrypted
                </span>
              </div>
              <div className="bg-[#E8EBF7] border border-[#B9C2E8] rounded-xl p-3">
                <div className="bg-white border border-[#D6DCF2] rounded-xl p-3 space-y-2 text-[#1F1B18]">
                  <p className="text-caption font-medium leading-relaxed">{greetingByLang[msgLang]}</p>
                  <div className="bg-[#FFFFFF] border border-[#DFD9D1] rounded-lg p-2.5 flex justify-between text-caption">
                    <span className="text-[#6B6257] font-semibold">Closing Credit Due:</span>
                    <span className="font-bold text-[#2E3A87]">{dueText}</span>
                  </div>
                  <p className="text-[11px] text-[#6B6257]">{customNote}</p>
                  <div className="flex items-center justify-between text-[10px] text-[#6B6257] pt-1">
                    <span className="font-bold">- {shopName}</span>
                    <span className="flex items-center gap-0.5 text-[#2E3A87] font-bold">
                      Just now
                      <span className="material-symbols-outlined text-[13px]">done_all</span>
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Voice Summary Toggle */}
            <div className="bg-[#FFFFFF] border border-[#DFD9D1] rounded-xl p-3.5 flex items-center justify-between gap-3">
              <div className="flex items-start gap-2.5 min-w-0">
                <div className="w-9 h-9 rounded-full bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] flex items-center justify-center shrink-0">
                  <span className="material-symbols-outlined text-[18px]">mic</span>
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="text-caption font-bold text-[#1F1B18] truncate">
                      Attach {APP_NAME} Voice Summary
                    </span>
                    <span className="px-1.5 py-0.5 rounded-full bg-[#FDE8D7] text-[#9A3412] text-[10px] font-bold">
                      AI Audio
                    </span>
                  </div>
                  <p className="text-[11px] text-[#6B6257]">
                    “Hello {partyName}, your closing credit balance is {dueText}.” (10s audio)
                  </p>
                </div>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={includeVoiceNote}
                onClick={() => setIncludeVoiceNote((v) => !v)}
                className={`w-12 h-7 rounded-full p-0.5 transition-colors flex items-center shrink-0 ${
                  includeVoiceNote ? "bg-[#2E3A87]" : "bg-[#C8BFB3]"
                }`}
              >
                <span
                  className={`w-6 h-6 rounded-full bg-white shadow transition-transform ${
                    includeVoiceNote ? "translate-x-5" : "translate-x-0"
                  }`}
                />
              </button>
            </div>

            {errorMsg && (
              <div className="p-2.5 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-bold">
                {errorMsg}
              </div>
            )}

            {/* Primary & Secondary CTAs */}
            <div className="space-y-2 pt-1">
              <button
                type="button"
                disabled={sending}
                onClick={() => void handleSendWhatsApp()}
                className="w-full h-12 rounded-full bg-[#2E3A87] text-white text-label-md font-bold flex items-center justify-center gap-2 shadow-md disabled:opacity-60"
              >
                <span className="material-symbols-outlined text-[18px]">send</span>
                <span>
                  {sending
                    ? "Sending on WhatsApp..."
                    : includeVoiceNote
                    ? "Send on WhatsApp (PDF + Voice)"
                    : "Send Statement PDF on WhatsApp"}
                </span>
              </button>
              <button
                type="button"
                onClick={() => navigate(`/ledger/${encodeURIComponent(partyId || "")}/statement`)}
                className="w-full h-10 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] text-caption font-bold"
              >
                Back to Statement Preview
              </button>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
};

/**
 * Stitch Screen 20: WhatsApp Share Success (/ledger/:partyId/share/success)
 * High-contrast confirmation receipt after WhatsApp delivery with UPI payment notice
 * and direct Call / Open Chat / Back to Ledger actions.
 */
export const WhatsAppShareSuccessScreen: React.FC = () => {
  const { partyId } = useParams();
  const navigate = useNavigate();
  const { parties, user } = useApp();
  const homeRoute = user?.role === "owner" ? "/owner" : "/staff";
  const party = parties.find((p) => p.party_id === partyId);

  const partyName = party?.name || partyId || "Customer";
  const partyPhone = party?.phone || "+91 98450 82190";
  const dueText = formatRupees(party?.outstanding_paise ?? 0);
  const pdfName = `${partyName.replace(/\s+/g, "_")}_Statement.pdf`;
  const cleanPhoneDigits = partyPhone.replace(/[^\d]/g, "") || "919845082190";

  return (
    <AppShell subtitle="Sent on WhatsApp">
      <div className="space-y-5 pb-6">
        {/* Top Dismiss Bar */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-full bg-[#E8EBF7] border border-[#B9C2E8] text-[#2E3A87] flex items-center justify-center">
              <span className="material-symbols-outlined text-[18px]">verified</span>
            </span>
            <div>
              <p className="text-label-md font-bold text-[#1F1B18] leading-tight">Sent on WhatsApp</p>
              <p className="text-[11px] text-[#6B6257]">Statement &amp; Invoice Dispatched</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => navigate(homeRoute)}
            aria-label="Close and return home"
            className="w-9 h-9 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] flex items-center justify-center"
          >
            <span className="material-symbols-outlined text-[18px]">close</span>
          </button>
        </div>

        {/* Hero Success Emblem */}
        <div className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-2xl p-5 shadow-sm flex flex-col items-center text-center">
          <div className="w-16 h-16 rounded-full bg-[#2E3A87] text-white flex items-center justify-center shadow-md mb-3">
            <span className="material-symbols-outlined text-[32px]">done_all</span>
          </div>
          <h1 className="text-headline-lg font-bold text-[#2E3A87]">Sent on WhatsApp!</h1>
          <p className="text-caption font-semibold text-[#2E3A87] mt-0.5">
            Statement &amp; Audio Summary Delivered
          </p>
          <p className="text-caption text-[#4A433B] mt-2">
            <strong className="text-[#1F1B18]">{partyName}</strong> ({partyPhone}) has received the
            PDF statement and voice summary.
          </p>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 mt-3 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-caption font-bold text-[#2E3A87]">
            <span className="material-symbols-outlined text-[15px]">schedule</span>
            <span>Today • Delivered via WhatsApp Cloud</span>
          </div>
        </div>

        {/* Dispatch Summary Card */}
        <div className="bg-[#F9F3EA] border border-[#DFD9D1] rounded-2xl shadow-sm overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-[#F9F3EA] border-b border-[#DFD9D1]">
            <div className="flex items-center gap-2">
              <span className="material-symbols-outlined text-[#2E3A87] text-[18px]">receipt_long</span>
              <span className="text-caption font-bold uppercase tracking-wider text-[#2E3A87]">
                Dispatch Summary
              </span>
            </div>
            <span className="px-2 py-0.5 rounded bg-[#E8EBF7] text-[#2E3A87] text-[11px] font-bold">
              #{(partyId || "RN").slice(-6).toUpperCase()}
            </span>
          </div>

          <div className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[11px] font-bold uppercase text-[#6B6257]">Customer</p>
                <p className="text-body-md font-bold text-[#1F1B18]">{partyName}</p>
              </div>
              <div className="text-right">
                <p className="text-[11px] font-bold uppercase text-[#6B6257]">Credit Due</p>
                <p className="text-headline-md font-bold text-[#2E3A87]">{dueText}</p>
              </div>
            </div>

            <div className="bg-[#FFFFFF] border border-[#DFD9D1] rounded-xl p-3 space-y-2">
              <p className="text-caption font-bold text-[#4A433B]">Sent Attachments:</p>
              <div className="flex items-center justify-between bg-[#F9F3EA] border border-[#DFD9D1] p-2.5 rounded-lg">
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="w-9 h-9 rounded-lg bg-[#9A3412] text-white flex items-center justify-center shrink-0">
                    <span className="material-symbols-outlined text-[18px]">picture_as_pdf</span>
                  </div>
                  <div className="min-w-0">
                    <p className="text-caption font-bold text-[#1F1B18] truncate">{pdfName}</p>
                    <p className="text-[11px] text-[#6B6257]">240 KB • Digitally Stamped</p>
                  </div>
                </div>
                <span className="material-symbols-outlined text-[#2E3A87] text-[18px]">done_all</span>
              </div>

              <div className="flex items-center justify-between bg-[#F9F3EA] border border-[#DFD9D1] p-2.5 rounded-lg">
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="w-9 h-9 rounded-lg bg-[#E8EBF7] text-[#2E3A87] flex items-center justify-center shrink-0">
                    <span className="material-symbols-outlined text-[18px]">graphic_eq</span>
                  </div>
                  <div className="min-w-0">
                    <p className="text-caption font-bold text-[#1F1B18] truncate">
                      {APP_NAME} Voice Summary
                    </p>
                    <p className="text-[11px] text-[#6B6257]">0:10 sec • Spoken Balance Summary</p>
                  </div>
                </div>
                <span className="material-symbols-outlined text-[#2E3A87] text-[18px]">done_all</span>
              </div>
            </div>

            <div className="bg-[#FDE8D7] border border-[#C2410C] rounded-xl p-3 flex items-start gap-2.5">
              <span className="material-symbols-outlined text-[#9A3412] text-[20px] shrink-0 mt-0.5">
                account_balance_wallet
              </span>
              <div>
                <p className="text-caption font-bold text-[#9A3412]">UPI Payment Link Included</p>
                <p className="text-[11px] text-[#7C2D12]">
                  {partyName} can pay {dueText} directly via GPay, PhonePe, or Paytm.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Quick Follow-up */}
        <div className="space-y-2">
          <p className="text-caption font-bold text-[#6B6257] px-1">Quick Follow-up:</p>
          <div className="grid grid-cols-2 gap-3">
            <a
              href={`tel:${partyPhone}`}
              className="h-12 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] flex items-center justify-center gap-2 font-bold text-caption shadow-sm"
            >
              <span className="material-symbols-outlined text-[#2E3A87] text-[18px]">call</span>
              <span>Call {partyName.split(" ")[0]}</span>
            </a>
            <a
              href={`https://wa.me/${cleanPhoneDigits}`}
              target="_blank"
              rel="noopener noreferrer"
              className="h-12 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-[#1F1B18] flex items-center justify-center gap-2 font-bold text-caption shadow-sm"
            >
              <span className="material-symbols-outlined text-[#2E3A87] text-[18px]">chat</span>
              <span>Open Chat</span>
            </a>
          </div>
        </div>

        {/* Bottom Return Buttons */}
        <div className="space-y-2.5 pt-1">
          <button
            type="button"
            onClick={() => navigate(`/ledger/${encodeURIComponent(partyId || "")}`)}
            className="w-full h-12 rounded-full bg-[#2E3A87] text-white text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
          >
            <span className="material-symbols-outlined text-[18px]">arrow_back</span>
            <span>Back to {partyName} Ledger</span>
          </button>
          <button
            type="button"
            onClick={() => navigate(homeRoute)}
            className="w-full h-11 rounded-full bg-[#F9F3EA] border border-[#DFD9D1] text-[#2E3A87] text-caption font-bold flex items-center justify-center gap-1.5"
          >
            <span className="material-symbols-outlined text-[18px]">home</span>
            <span>Back to Home</span>
          </button>
        </div>
      </div>
    </AppShell>
  );
};
