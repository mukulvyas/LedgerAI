import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { BrandHeroMark } from "../components/BrandMark";
import { APP_NAME, TAGLINE } from "../config/brand";
import { ApiUser, apiFetch } from "../state/api";
import { useApp } from "../state/AppContext";

interface AuthVerifyResponse {
  needs_onboarding?: boolean;
  onboarding_token?: string;
  identity?: { phone?: string; email?: string; name?: string };
  token?: string;
  user?: ApiUser;
}

export const LoginScreen: React.FC = () => {
  const { dict, token, setToken, refreshDashboard } = useApp();
  const navigate = useNavigate();

  // False = clean real account sign-in; True = classic Demo Shop role selector (Staff Raju / Owner Suresh)
  const [demoView, setDemoView] = useState(false);

  const [roleChoice, setRoleChoice] = useState<"staff" | "owner">("staff");
  const [phone, setPhone] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const [otpDigits, setOtpDigits] = useState(["", "", "", "", "", ""]);
  const [demoOtpHint, setDemoOtpHint] = useState<string | null>(null);
  const [googleModalOpen, setGoogleModalOpen] = useState(false);
  const [googleEmail, setGoogleEmail] = useState("");
  const [googleName, setGoogleName] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const completeAuth = async (res: AuthVerifyResponse, isDemoFlow: boolean) => {
    if (res.needs_onboarding && res.onboarding_token) {
      sessionStorage.setItem(
        "ledgerai_onboarding",
        JSON.stringify({
          onboarding_token: res.onboarding_token,
          identity: res.identity || {},
        })
      );
      navigate("/setup");
      return;
    }

    sessionStorage.removeItem("ledgerai_onboarding");
    if (res.token) {
      setToken(res.token);
      await refreshDashboard(res.token);
    } else {
      await refreshDashboard();
    }
    setGoogleModalOpen(false);
    if (isDemoFlow) {
      navigate("/setup");
    } else {
      navigate(res.user?.role === "owner" ? "/owner" : "/staff");
    }
  };

  const openDemoLogin = () => {
    setDemoView(true);
    setRoleChoice("staff");
    setPhone("+91 98765 00001");
    setOtpSent(false);
    setOtpDigits(["", "", "", "", "", ""]);
    setErrorMsg("");
  };

  const exitDemoLogin = () => {
    setDemoView(false);
    setPhone("");
    setOtpSent(false);
    setOtpDigits(["", "", "", "", "", ""]);
    setErrorMsg("");
  };

  const handleSendOtp = async () => {
    setErrorMsg("");
    setBusy(true);
    try {
      const res = await apiFetch<{ sent: boolean; demo_otp?: string }>("/api/auth/otp/send", token, {
        method: "POST",
        body: JSON.stringify({ phone, role: roleChoice }),
      });
      setOtpSent(true);
      setDemoOtpHint(res.demo_otp || "628491");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to send OTP");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    const otp = otpDigits.join("");
    if (otp.length !== 6) {
      setErrorMsg("Please enter all 6 OTP digits.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch<AuthVerifyResponse>("/api/auth/otp/verify", token, {
        method: "POST",
        body: JSON.stringify({ phone, otp, role: roleChoice, demo: demoView }),
      });
      await completeAuth(res, demoView);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "OTP verification failed");
    } finally {
      setBusy(false);
    }
  };

  const handleGoogleSignIn = async (
    selectedRole: "staff" | "owner",
    email: string,
    name = "",
    forceDemo = demoView
  ) => {
    setErrorMsg("");
    setBusy(true);
    try {
      const res = await apiFetch<AuthVerifyResponse>("/api/auth/google", token, {
        method: "POST",
        body: JSON.stringify({ role: selectedRole, email, name, demo: forceDemo }),
      });
      await completeAuth(res, forceDemo);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Google Sign-In failed");
    } finally {
      setBusy(false);
    }
  };

  const updateDigit = (idx: number, val: string) => {
    const clean = val.replace(/\D/g, "").slice(-1);
    const next = [...otpDigits];
    next[idx] = clean;
    setOtpDigits(next);
    if (clean && idx < 5) {
      document.getElementById(`otp-box-${idx + 1}`)?.focus();
    }
  };

  return (
    <div className="bg-[#EFE6D8] min-h-screen flex justify-center">
      <div className="bg-[#FFF9EF] text-[#1F1B18] min-h-screen flex flex-col w-full max-w-md border-x border-[#DFD9D1] shadow-xl px-5 py-6 justify-between">
        <div className="space-y-5">
          <section className="flex flex-col items-center text-center pt-2">
            <div className="relative w-24 h-24 mb-3 flex items-center justify-center">
              <div className="absolute inset-0 bg-[#D6DCF2] rounded-full scale-105" />
              <BrandHeroMark />
            </div>
            <h1 className="text-headline-lg text-[#2E3A87] font-bold tracking-tight">{APP_NAME}</h1>
            <p className="text-bilingual-primary text-[#1F1B18] mt-1">{TAGLINE}</p>
          </section>

          <section className="bg-[#F9F3EA] rounded-xl p-4 shadow-sm border border-[#DFD9D1] relative overflow-hidden">
            <div className="absolute left-0 top-0 bottom-0 w-1.5 bg-[#C2410C]" />
            <div className="flex items-start gap-3 pl-2">
              <span className="material-symbols-outlined material-symbols-filled text-[#C2410C] text-2xl mt-0.5">
                menu_book
              </span>
              <div className="flex-1">
                <p className="text-body-md text-[#1F1B18] font-medium leading-snug">
                  “{dict.login.quote}”
                </p>
                <div className="mt-2 flex items-center gap-1.5">
                  <span className="inline-flex items-center justify-center w-4 h-4 rounded-full bg-[#FDE8D7] text-[#9A3412] border border-[#C2410C] text-[10px] font-bold">
                    ✓
                  </span>
                  <span className="text-caption text-[#6B6257]">{dict.login.subQuote}</span>
                </div>
              </div>
            </div>
          </section>

          <section className="bg-[#F9F3EA] rounded-xl p-5 shadow-sm border border-[#DFD9D1] space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-label-md text-[#2E3A87] flex items-center gap-1.5">
                <span className="material-symbols-outlined text-lg">sms</span>
                {demoView ? "Demo Shop Login" : dict.login.otpLabel}
              </span>
              <span className="text-caption px-2.5 py-0.5 rounded-full bg-[#E8EBF7] text-[#2E3A87] font-semibold">
                {otpSent ? "Enter OTP" : demoView ? "Demo" : "Sign In"}
              </span>
            </div>

            {demoView ? (
              /* Classic Demo Role Switcher (Staff Raju / Owner Suresh) */
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setRoleChoice("staff");
                    setPhone("+91 98765 00001");
                  }}
                  className={`py-2.5 px-3 rounded-xl text-caption font-bold border transition-colors ${
                    roleChoice === "staff"
                      ? "bg-[#2E3A87] text-white border-[#2E3A87]"
                      : "bg-[#F9F3EA] text-[#4A433B] border-[#DFD9D1]"
                  }`}
                >
                  Counter Staff (Raju)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setRoleChoice("owner");
                    setPhone("+91 98765 43210");
                  }}
                  className={`py-2.5 px-3 rounded-xl text-caption font-bold border transition-colors ${
                    roleChoice === "owner"
                      ? "bg-[#C2410C] text-white border-[#C2410C]"
                      : "bg-[#F9F3EA] text-[#4A433B] border-[#DFD9D1]"
                  }`}
                >
                  Shop Owner (Suresh)
                </button>
              </div>
            ) : (
              <p className="text-caption text-[#6B6257] leading-snug">
                Sign in with your mobile number or Google. New owners can create their shop; staff
                join automatically if added by their owner or with a shop code.
              </p>
            )}

            <div>
              <label className="block text-caption font-semibold text-[#4A433B] mb-1">
                Mobile Number
              </label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                aria-label="Phone number"
                placeholder="+91 98765 43210"
                className="w-full h-12 px-4 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3] text-[#1F1B18] font-semibold outline-none focus:border-[#2E3A87] focus:ring-2 focus:ring-[#D6DCF2]"
              />
            </div>

            {!otpSent ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleSendOtp()}
                className="w-full h-13 py-3.5 bg-[#2E3A87] hover:bg-[#2E3A87] text-white rounded-xl text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
              >
                <span className="material-symbols-outlined text-xl">call</span>
                <span>{dict.login.phoneBtn}</span>
              </button>
            ) : (
              <form onSubmit={(e) => void handleVerifyOtp(e)} className="space-y-3">
                {demoOtpHint && (
                  <div className="p-2.5 rounded-lg bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold flex items-center justify-between">
                    <span>Demo SMS OTP: {demoOtpHint}</span>
                    <button
                      type="button"
                      onClick={() => setOtpDigits(demoOtpHint.split(""))}
                      className="underline font-bold"
                    >
                      Auto-fill
                    </button>
                  </div>
                )}
                <div className="grid grid-cols-6 gap-2">
                  {otpDigits.map((d, idx) => (
                    <input
                      key={idx}
                      id={`otp-box-${idx}`}
                      type="text"
                      inputMode="numeric"
                      maxLength={1}
                      value={d}
                      onChange={(e) => updateDigit(idx, e.target.value)}
                      aria-label={`OTP digit ${idx + 1}`}
                      className="h-12 text-center rounded-lg bg-[#FFFFFF] border-2 border-[#C8BFB3] text-[#2E3A87] text-headline-md font-bold focus:border-[#2E3A87] outline-none"
                    />
                  ))}
                </div>
                <div className="flex gap-2">
                  <button
                    type="submit"
                    disabled={busy}
                    className="flex-1 h-12 bg-[#2E3A87] text-white rounded-xl text-label-md font-bold shadow-md"
                  >
                    Verify OTP & Sign In
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setOtpSent(false);
                      setOtpDigits(["", "", "", "", "", ""]);
                    }}
                    className="px-3 h-12 rounded-xl bg-[#F9F3EA] border border-[#DFD9D1] text-caption font-bold"
                  >
                    Edit
                  </button>
                </div>
              </form>
            )}

            <div className="relative flex py-1 items-center">
              <div className="flex-grow bg-[#DFD9D1] h-[1px]" />
              <span className="mx-3 text-caption text-[#6B6257] font-bold uppercase tracking-wider">
                {dict.login.or}
              </span>
              <div className="flex-grow bg-[#DFD9D1] h-[1px]" />
            </div>

            <button
              type="button"
              onClick={() => setGoogleModalOpen(true)}
              className="w-full h-12 bg-white border-2 border-[#DFD9D1] hover:border-[#2E3A87] text-[#2E3A87] rounded-xl text-label-md font-bold flex items-center justify-center gap-2.5 shadow-sm"
            >
              <span className="material-symbols-outlined text-lg">account_circle</span>
              <span>{dict.login.googleBtn}</span>
            </button>

            {errorMsg && (
              <div className="p-2.5 rounded-lg bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
                {errorMsg}
              </div>
            )}
          </section>
        </div>

        <footer className="text-center pt-5 space-y-3">
          {demoView ? (
            <button
              type="button"
              onClick={exitDemoLogin}
              className="w-full py-3 px-4 rounded-xl bg-white border border-[#C8BFB3] text-[#2E3A87] text-label-md font-bold flex items-center justify-center gap-1.5 shadow-sm"
            >
              <span className="material-symbols-outlined text-[18px]">arrow_back</span>
              <span>Back to Real Account Sign In</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={openDemoLogin}
              className="w-full py-3 px-4 rounded-xl bg-[#E8EBF7] border border-[#6C7AC9]/50 text-[#2E3A87] text-label-md font-bold flex items-center justify-between shadow-sm"
            >
              <div className="flex items-center gap-2 text-left">
                <span className="material-symbols-outlined text-[20px]">play_circle</span>
                <div className="leading-tight">
                  <span className="block text-caption font-bold">Try Demo Shop</span>
                  <span className="block text-[11px] font-medium text-[#4A433B]">
                    Open Sri Lakshmi Traders (Raju / Suresh)
                  </span>
                </div>
              </div>
              <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
            </button>
          )}

          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#F9F3EA] border border-[#DFD9D1]">
            <span className="material-symbols-outlined material-symbols-filled text-[#2E3A87] text-sm">
              lock
            </span>
            <p className="text-caption text-[#4A433B] text-left">{dict.login.privacy}</p>
          </div>
        </footer>
      </div>

      {/* Google Account Picker Modal */}
      {googleModalOpen && (
        <div className="fixed inset-0 z-50 bg-[#1F1B18]/60 flex items-center justify-center p-4">
          <div className="bg-[#F9F3EA] rounded-2xl p-5 w-full max-w-sm border border-[#DFD9D1] shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-headline-md font-bold text-[#2E3A87]">
                {demoView ? "Choose Demo Google Account" : "Sign in with Google"}
              </h2>
              <button
                type="button"
                onClick={() => setGoogleModalOpen(false)}
                className="text-caption font-bold text-[#6B6257]"
              >
                ✕
              </button>
            </div>

            {demoView ? (
              <div className="space-y-2">
                <button
                  type="button"
                  onClick={() =>
                    void handleGoogleSignIn(
                      "owner",
                      "owner@srilakshmitraders.example",
                      "Suresh",
                      true
                    )
                  }
                  className="w-full p-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-left"
                >
                  <p className="text-label-md font-bold text-[#9A3412]">Suresh (Shop Owner)</p>
                  <p className="text-caption text-[#7C2D12]">owner@srilakshmitraders.example</p>
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void handleGoogleSignIn(
                      "staff",
                      "staff@srilakshmitraders.example",
                      "Raju",
                      true
                    )
                  }
                  className="w-full p-3 rounded-xl bg-[#E8EBF7] border border-[#6C7AC9] text-left"
                >
                  <p className="text-label-md font-bold text-[#2E3A87]">Raju (Counter Staff)</p>
                  <p className="text-caption text-[#2E3A87]">staff@srilakshmitraders.example</p>
                </button>
              </div>
            ) : (
              <div className="space-y-2.5">
                <div>
                  <label className="block text-caption font-semibold text-[#6B6257] mb-1">
                    Your Name (optional)
                  </label>
                  <input
                    type="text"
                    value={googleName}
                    onChange={(e) => setGoogleName(e.target.value)}
                    placeholder="e.g. Mukul"
                    className="w-full h-11 px-3 rounded-lg border border-[#C8BFB3] bg-white text-body-md"
                  />
                </div>
                <div>
                  <label className="block text-caption font-semibold text-[#6B6257] mb-1">
                    Google Email
                  </label>
                  <input
                    type="email"
                    value={googleEmail}
                    onChange={(e) => setGoogleEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full h-11 px-3 rounded-lg border border-[#C8BFB3] bg-white text-body-md"
                  />
                </div>
                <button
                  type="button"
                  disabled={busy || !googleEmail.trim()}
                  onClick={() =>
                    void handleGoogleSignIn("owner", googleEmail, googleName, false)
                  }
                  className="w-full h-11 rounded-xl bg-[#2E3A87] text-white text-label-md font-bold disabled:opacity-60"
                >
                  Continue
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
