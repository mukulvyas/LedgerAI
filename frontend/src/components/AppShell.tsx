import React, { useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { LANGUAGE_OPTIONS } from "../i18n";
import { useApp } from "../state/AppContext";
import { BrandWordmark } from "./BrandMark";
import { VoiceAssistantSheet } from "./VoiceAssistantSheet";

export const AppShell: React.FC<{ subtitle?: string; children: React.ReactNode }> = ({
  children,
}) => {
  const {
    dict,
    user,
    shop,
    language,
    setToken,
    refreshDashboard,
    isOffline,
    lastLatencyMs,
    latencyHistory,
    devModeOpen,
    setDevModeOpen,
    demoModeOpen,
    setDemoModeOpen,
    voiceSheetOpen,
    setVoiceSheetOpen,
    runScriptedDemo,
    totalNotificationsCount,
  } = useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [profileViewOpen, setProfileViewOpen] = useState(false);

  const isOwner = user?.role === "owner" || location.pathname.startsWith("/owner");
  const currentLangLabel =
    LANGUAGE_OPTIONS.find((l) => l.code === language)?.englishName || "English";

  const switchRole = async (role: "staff" | "owner") => {
    const nextToken = role === "owner" ? "mock:user_owner_suresh" : "mock:user_staff_raju";
    setToken(nextToken);
    await refreshDashboard(nextToken);
    setProfileMenuOpen(false);
    navigate(role === "owner" ? "/owner" : "/staff");
  };

  const leftNav = [
    { to: isOwner ? "/owner" : "/staff", icon: "home", label: dict.nav.home },
    { to: "/ledger", icon: "menu_book", label: dict.nav.ledger },
  ];
  const rightNav = [
    { to: "/stock", icon: "inventory_2", label: dict.nav.stock },
    { to: "/more", icon: "grid_view", label: dict.nav.more },
  ];

  return (
    <div className="bg-[#F4ECDC] min-h-screen flex justify-center">
      <div className="bg-[#FDF8EE] text-[#1E1B18] min-h-screen flex flex-col w-full max-w-md border-x border-[#E6DDD0] shadow-xl relative">
        <header className="sticky top-0 w-full z-40 bg-[#FFFFFF]/95 backdrop-blur-md border-b border-[#E6DDD0] shadow-sm">
          <div className="h-16 px-4 flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setDemoModeOpen(!demoModeOpen)}
              className="flex items-center gap-1.5 text-left shrink-0 min-h-[48px]"
              aria-label="Brand menu"
            >
              <BrandWordmark />
            </button>

            {/* Clear Staff vs Owner Blue Active Switcher */}
            <div className="flex items-center bg-[#FBF4E4] p-1 rounded-full border border-[#E6DDD0]">
              <button
                type="button"
                onClick={() => void switchRole("staff")}
                className={`px-3 py-1.5 rounded-full text-caption font-bold transition-colors ${
                  !isOwner
                    ? "bg-[#253185] text-[#FFFFFF] shadow-sm"
                    : "text-[#645C52] hover:text-[#1E1B18]"
                }`}
              >
                Staff
              </button>
              <button
                type="button"
                onClick={() => void switchRole("owner")}
                className={`px-3 py-1.5 rounded-full text-caption font-bold transition-colors ${
                  isOwner
                    ? "bg-[#253185] text-[#FFFFFF] shadow-sm"
                    : "text-[#645C52] hover:text-[#1E1B18]"
                }`}
              >
                Owner
              </button>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {isOwner && (
                <button
                  type="button"
                  onClick={() => navigate("/owner/approvals")}
                  className="relative w-11 h-11 rounded-full bg-[#FEF3C7] border border-[#F59E0B] text-[#B45309] flex items-center justify-center shadow-sm"
                  aria-label="Owner approval notifications"
                  title="Approvals & Notifications"
                >
                  <span className="material-symbols-outlined text-[20px]">notifications</span>
                  {totalNotificationsCount > 0 && (
                    <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-[#E11D48] text-white text-[10px] font-bold flex items-center justify-center border-2 border-white">
                      {totalNotificationsCount}
                    </span>
                  )}
                </button>
              )}
              {lastLatencyMs !== null && (
                <button
                  type="button"
                  onClick={() => setDevModeOpen(!devModeOpen)}
                  className="px-2.5 py-1.5 rounded-full bg-[#E9ECF9] text-[#253185] border border-[#C2CBEE] text-[11px] font-bold"
                  title="Voice response latency"
                >
                  {(lastLatencyMs / 1000).toFixed(2)}s
                </button>
              )}
              <button
                type="button"
                onClick={() => setProfileMenuOpen((v) => !v)}
                className="w-10 h-10 rounded-full bg-[#253185] text-white font-bold text-sm flex items-center justify-center shadow-sm border-2 border-[#E9ECF9]"
                title="Account Profile & Options"
                aria-label="Account menu"
                aria-expanded={profileMenuOpen}
              >
                {(user?.name || (isOwner ? "S" : "R")).slice(0, 1).toUpperCase()}
              </button>
            </div>
          </div>

          {isOffline && (
            <div className="bg-[#FFE4E6] text-[#BE123C] px-4 py-2 text-caption font-semibold flex items-center gap-2 border-t border-[#FDA4AF]">
              <span className="material-symbols-outlined text-[16px]">wifi_off</span>
              <span>{dict.home.offlineBanner}</span>
            </div>
          )}
        </header>

        {/* Profile Dropdown Menu (replaces direct sign-out redirect) */}
        {profileMenuOpen && (
          <>
            <div
              className="fixed inset-0 z-40"
              onClick={() => setProfileMenuOpen(false)}
              aria-hidden="true"
            />
            <div
              role="menu"
              aria-label="Account options"
              className="absolute right-4 top-[68px] z-50 w-64 rounded-2xl bg-white border border-[#E6DDD0] shadow-xl p-2 space-y-1"
            >
              <div className="px-3 py-2.5 rounded-xl bg-[#FDF8EE] border border-[#E6DDD0] mb-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-label-md font-bold text-[#1E1B18] truncate">
                    {user?.name || (isOwner ? "Suresh" : "Raju")}
                  </p>
                  <span className="px-2 py-0.5 rounded-full bg-[#E9ECF9] text-[#253185] text-[10px] font-bold uppercase">
                    {isOwner ? "Owner" : "Staff"}
                  </span>
                </div>
                <p className="text-[11px] text-[#645C52] truncate mt-0.5">
                  {shop?.name || "Sri Lakshmi Traders"}
                </p>
              </div>

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setProfileMenuOpen(false);
                  setProfileViewOpen(true);
                }}
                className="w-full min-h-[44px] px-3 rounded-xl hover:bg-[#FBF4E4] text-left text-caption font-semibold text-[#1E1B18] flex items-center gap-2.5"
              >
                <span className="material-symbols-outlined text-[18px] text-[#253185]">person</span>
                <span>View Profile</span>
              </button>

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setProfileMenuOpen(false);
                  navigate("/more");
                }}
                className="w-full min-h-[44px] px-3 rounded-xl hover:bg-[#FBF4E4] text-left text-caption font-semibold text-[#1E1B18] flex items-center gap-2.5"
              >
                <span className="material-symbols-outlined text-[18px] text-[#253185]">settings</span>
                <span>Shop &amp; Settings</span>
              </button>

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setProfileMenuOpen(false);
                  navigate("/setup");
                }}
                className="w-full min-h-[44px] px-3 rounded-xl hover:bg-[#FBF4E4] text-left text-caption font-semibold text-[#1E1B18] flex items-center gap-2.5"
              >
                <span className="material-symbols-outlined text-[18px] text-[#253185]">
                  translate
                </span>
                <span>Language ({currentLangLabel})</span>
              </button>

              {isOwner && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setProfileMenuOpen(false);
                    navigate("/owner/approvals");
                  }}
                  className="w-full min-h-[44px] px-3 rounded-xl hover:bg-[#FEF3C7] text-left text-caption font-semibold text-[#B45309] flex items-center justify-between"
                >
                  <span className="flex items-center gap-2.5">
                    <span className="material-symbols-outlined text-[18px]">notifications</span>
                    <span>Pending Approvals</span>
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-[#FFE4E6] text-[#BE123C] text-[10px] font-bold">
                    {totalNotificationsCount}
                  </span>
                </button>
              )}

              <div className="border-t border-[#E6DDD0] my-1" />

              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setProfileMenuOpen(false);
                  navigate("/login");
                }}
                className="w-full min-h-[44px] px-3 rounded-xl bg-[#FFE4E6]/70 hover:bg-[#FFE4E6] text-left text-caption font-bold text-[#BE123C] flex items-center gap-2.5"
              >
                <span className="material-symbols-outlined text-[18px]">logout</span>
                <span>Log Out</span>
              </button>
            </div>
          </>
        )}

        {/* Full Profile View Modal */}
        {profileViewOpen && (
          <div
            className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[#1E1B18]/45 backdrop-blur-[2px] p-3"
            role="dialog"
            aria-modal="true"
            aria-label="User Profile"
          >
            <div className="w-full max-w-md bg-[#FDF8EE] border border-[#E6DDD0] rounded-[24px] shadow-2xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 rounded-full bg-[#253185] text-white font-bold text-headline-md flex items-center justify-center">
                    {(user?.name || (isOwner ? "S" : "R")).slice(0, 1).toUpperCase()}
                  </div>
                  <div>
                    <h2 className="text-headline-md font-bold text-[#1E1B18]">
                      {user?.name || (isOwner ? "Suresh" : "Raju")}
                    </h2>
                    <span className="px-2.5 py-0.5 rounded-full bg-[#E9ECF9] text-[#253185] text-[11px] font-bold uppercase">
                      {isOwner ? "Shop Owner" : "Counter Staff"}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setProfileViewOpen(false)}
                  aria-label="Close profile view"
                  className="w-11 h-11 rounded-full bg-white border border-[#E6DDD0] flex items-center justify-center"
                >
                  <span className="material-symbols-outlined">close</span>
                </button>
              </div>

              <div className="bg-white border border-[#E6DDD0] rounded-2xl p-4 space-y-2.5 text-caption">
                <div className="flex justify-between">
                  <span className="text-[#645C52]">Shop Name</span>
                  <span className="font-bold text-[#1E1B18]">
                    {shop?.name || "Sri Lakshmi Traders"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#645C52]">Address</span>
                  <span className="font-semibold text-[#1E1B18] text-right max-w-[60%]">
                    {shop?.address || "Shop #14, Grain Mandi Road"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#645C52]">GSTIN</span>
                  <span className="font-semibold text-[#1E1B18]">
                    {shop?.gstin || "29AAACS1234F1Z5"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#645C52]">Language</span>
                  <span className="font-bold text-[#253185]">{currentLangLabel}</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => void switchRole(isOwner ? "staff" : "owner")}
                  className="min-h-[48px] rounded-full bg-[#E9ECF9] text-[#253185] text-label-md font-bold"
                >
                  Switch to {isOwner ? "Staff" : "Owner"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setProfileViewOpen(false);
                    navigate("/login");
                  }}
                  className="min-h-[48px] rounded-full bg-[#FFE4E6] border border-[#FDA4AF] text-[#BE123C] text-label-md font-bold flex items-center justify-center gap-1.5"
                >
                  <span className="material-symbols-outlined text-[18px]">logout</span>
                  <span>Log Out</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Demo Mode Drawer */}
        {demoModeOpen && (
          <div className="mx-4 mt-3 p-4 rounded-xl bg-white shadow-md border border-[#E6DDD0] z-30">
            <div className="flex items-center justify-between mb-2">
              <span className="text-label-md text-[#253185]">Demo Mode (Scripted Flows)</span>
              <button
                type="button"
                onClick={() => setDemoModeOpen(false)}
                className="text-caption font-semibold text-[#645C52]"
              >
                Close
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  void runScriptedDemo("english_interruption");
                  setVoiceSheetOpen(true);
                }}
                className="p-2.5 min-h-[48px] rounded-xl bg-[#E9ECF9] text-[#253185] border border-[#C2CBEE] text-caption font-bold text-left"
              >
                1. English Credit + Disambiguate
              </button>
              <button
                type="button"
                onClick={() => {
                  void runScriptedDemo("confirm_overlimit");
                  setVoiceSheetOpen(true);
                }}
                className="p-2.5 min-h-[48px] rounded-xl bg-[#FEF3C7] text-[#B45309] border border-[#F59E0B] text-caption font-bold text-left"
              >
                2. Barge-in 3L + Over-Limit
              </button>
              <button
                type="button"
                onClick={() => {
                  void runScriptedDemo("hinglish");
                  setVoiceSheetOpen(true);
                }}
                className="p-2.5 min-h-[48px] rounded-xl bg-[#FBF4E4] text-[#1E1B18] border border-[#E6DDD0] text-caption font-bold text-left"
              >
                3. Hinglish Flow
              </button>
              <button
                type="button"
                onClick={() => {
                  void runScriptedDemo("tanglish");
                  setVoiceSheetOpen(true);
                }}
                className="p-2.5 min-h-[48px] rounded-xl bg-[#FBF4E4] text-[#1E1B18] border border-[#E6DDD0] text-caption font-bold text-left"
              >
                4. Tanglish Flow
              </button>
              <button
                type="button"
                onClick={() => {
                  void runScriptedDemo("noisy_retry");
                  setVoiceSheetOpen(true);
                }}
                className="p-2.5 min-h-[48px] rounded-xl bg-[#FFE4E6] text-[#BE123C] border border-[#FDA4AF] text-caption font-bold text-left col-span-2"
              >
                5. Noisy Audio Retry Prompt
              </button>
            </div>
          </div>
        )}

        {/* Developer Latency Breakdown */}
        {devModeOpen && (
          <div className="mx-4 mt-3 p-3 rounded-xl bg-[#292420] text-[#FDF8EE] text-caption z-30 shadow-md">
            <div className="flex items-center justify-between mb-1">
              <span className="font-semibold">Developer Latency Breakdown</span>
              <button type="button" onClick={() => setDevModeOpen(false)}>
                ✕
              </button>
            </div>
            {latencyHistory.length === 0 ? (
              <p className="opacity-90">Last TTFA: {lastLatencyMs ?? "—"} ms</p>
            ) : (
              latencyHistory.map((item, idx) => (
                <div key={idx} className="flex justify-between py-0.5 border-t border-white/10">
                  <span>Turn #{idx + 1}</span>
                  <span>
                    TTFA {item.ttfa_ms ?? "—"}ms | Total {item.total_ms ?? "—"}ms
                  </span>
                </div>
              ))
            )}
          </div>
        )}

        <main className="flex-1 flex flex-col px-4 pt-4 pb-36">{children}</main>

        {/* Bottom Nav with Center Floating Microphone CTA on Every Screen */}
        <nav
          aria-label="Primary Navigation"
          className="fixed bottom-0 left-1/2 -translate-x-1/2 w-full max-w-md z-40 bg-white border-t border-[#E6DDD0] shadow-[0_-4px_20px_rgba(37,49,133,0.08)]"
        >
          <div className="grid grid-cols-5 items-center h-20 px-1 relative">
            {leftNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center min-h-[48px] mx-1 py-1.5 rounded-xl transition-colors ${
                    isActive
                      ? "bg-[#E9ECF9] text-[#253185] font-bold"
                      : "text-[#645C52]"
                  }`
                }
              >
                <span className="material-symbols-outlined text-[22px]">{item.icon}</span>
                <span className="text-[11px] mt-0.5">{item.label}</span>
              </NavLink>
            ))}

            {/* Center Floating Mic Button */}
            <div className="flex flex-col items-center justify-center -mt-7">
              <button
                type="button"
                onClick={() => setVoiceSheetOpen(true)}
                aria-label="Tap to speak"
                className="w-16 h-16 rounded-full bg-[#253185] text-white shadow-[0_10px_24px_rgba(37,49,133,0.35)] border-4 border-[#FDF8EE] flex items-center justify-center active:scale-95 transition-transform"
              >
                <span className="material-symbols-outlined text-[30px]">mic</span>
              </button>
              <span className="text-[10px] font-bold text-[#253185] mt-0.5">Speak</span>
            </div>

            {rightNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center min-h-[48px] mx-1 py-1.5 rounded-xl transition-colors ${
                    isActive
                      ? "bg-[#E9ECF9] text-[#253185] font-bold"
                      : "text-[#645C52]"
                  }`
                }
              >
                <span className="material-symbols-outlined text-[22px]">{item.icon}</span>
                <span className="text-[11px] mt-0.5">{item.label}</span>
              </NavLink>
            ))}
          </div>
        </nav>

        <VoiceAssistantSheet open={voiceSheetOpen} onClose={() => setVoiceSheetOpen(false)} />
      </div>
    </div>
  );
};
