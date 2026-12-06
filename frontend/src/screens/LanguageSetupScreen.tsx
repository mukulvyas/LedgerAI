import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LANGUAGE_OPTIONS } from "../i18n";
import { ApiShop, ApiUser, apiFetch } from "../state/api";
import { useApp } from "../state/AppContext";

interface OnboardingSession {
  onboarding_token: string;
  identity?: {
    phone?: string;
    email?: string;
    name?: string;
  };
}

function readOnboardingSession(): OnboardingSession | null {
  try {
    const raw = sessionStorage.getItem("ledgerai_onboarding");
    if (!raw) return null;
    const parsed = JSON.parse(raw) as OnboardingSession;
    return parsed?.onboarding_token ? parsed : null;
  } catch {
    return null;
  }
}

export const LanguageSetupScreen: React.FC = () => {
  const { dict, token, setToken, user, shop, language, setLanguage, refreshDashboard } = useApp();
  const navigate = useNavigate();

  const onboarding = useMemo(() => readOnboardingSession(), []);
  const isNewAccount = Boolean(onboarding);

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [micStatus, setMicStatus] = useState<"idle" | "granted" | "denied">("idle");

  // New-account role choice on Step 2
  const [accountMode, setAccountMode] = useState<"create_shop" | "join_shop">("create_shop");
  const [inviteCode, setInviteCode] = useState("");
  const [staffName, setStaffName] = useState(onboarding?.identity?.name || "");
  const [seedSampleItems, setSeedSampleItems] = useState(true);

  const [shopName, setShopName] = useState(
    isNewAccount ? "" : shop?.name || "Sri Lakshmi Traders"
  );
  const [shopAddress, setShopAddress] = useState(
    isNewAccount ? "" : shop?.address || "Shop #14, Grain Mandi Road, Bengaluru"
  );
  const [ownerName, setOwnerName] = useState(
    isNewAccount ? onboarding?.identity?.name || "" : user?.name || "Suresh"
  );
  const [gstin, setGstin] = useState(isNewAccount ? "" : shop?.gstin || "29AAACS1234F1Z5");

  const [custName, setCustName] = useState("");
  const [custPhone, setCustPhone] = useState("");
  const [custLimitRupees, setCustLimitRupees] = useState("5000");
  const [errorMsg, setErrorMsg] = useState("");
  const [saving, setSaving] = useState(false);

  const testMicrophone = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
      setMicStatus("granted");
    } catch {
      setMicStatus("denied");
    }
  };

  const handleNext = async () => {
    setErrorMsg("");
    if (step === 1) {
      setStep(2);
      return;
    }

    if (step === 2) {
      if (isNewAccount && onboarding) {
        if (accountMode === "create_shop") {
          if (!ownerName.trim() || !shopName.trim()) {
            setErrorMsg("Enter your name and shop name to create your shop.");
            return;
          }
          setSaving(true);
          try {
            const res = await apiFetch<{ token: string; user: ApiUser; shop: ApiShop }>(
              "/api/onboarding/create-shop",
              token,
              {
                method: "POST",
                body: JSON.stringify({
                  onboarding_token: onboarding.onboarding_token,
                  owner_name: ownerName.trim(),
                  owner_phone: onboarding.identity?.phone || "",
                  shop_name: shopName.trim(),
                  shop_address: shopAddress.trim(),
                  gstin: gstin.trim(),
                  language,
                  seed_sample_items: seedSampleItems,
                }),
              }
            );
            sessionStorage.removeItem("ledgerai_onboarding");
            if (res.token) {
              setToken(res.token);
              await refreshDashboard(res.token);
            } else {
              await refreshDashboard();
            }
            setStep(3);
          } catch (err) {
            setErrorMsg(err instanceof Error ? err.message : "Could not create shop");
          } finally {
            setSaving(false);
          }
          return;
        }

        // Join Existing Shop as Staff
        if (!staffName.trim() || !inviteCode.trim()) {
          setErrorMsg("Enter your name and the 6-character shop code from your shop owner.");
          return;
        }
        setSaving(true);
        try {
          const res = await apiFetch<{ token: string; user: ApiUser; shop: ApiShop }>(
            "/api/onboarding/join-shop",
            token,
            {
              method: "POST",
              body: JSON.stringify({
                onboarding_token: onboarding.onboarding_token,
                invite_code: inviteCode.trim().toUpperCase(),
                name: staffName.trim(),
                phone: onboarding.identity?.phone || "",
                language,
              }),
            }
          );
          sessionStorage.removeItem("ledgerai_onboarding");
          if (res.token) {
            setToken(res.token);
            await refreshDashboard(res.token);
          } else {
            await refreshDashboard();
          }
          navigate("/staff");
        } catch (err) {
          setErrorMsg(err instanceof Error ? err.message : "Invalid shop invite code");
        } finally {
          setSaving(false);
        }
        return;
      }

      // Existing / Demo shop setup
      if (user?.role === "owner") {
        setSaving(true);
        try {
          await apiFetch("/api/shop", token, {
            method: "PATCH",
            body: JSON.stringify({
              name: shopName,
              address: shopAddress,
              owner_name: ownerName,
              gstin,
              default_language: language,
            }),
          });
          await refreshDashboard();
        } finally {
          setSaving(false);
        }
      }
      setStep(3);
      return;
    }

    if (custName.trim()) {
      setSaving(true);
      try {
        await apiFetch("/api/parties", token, {
          method: "POST",
          body: JSON.stringify({
            name: custName.trim(),
            phone: custPhone.trim(),
            credit_limit_paise: Math.max(10000, (Number(custLimitRupees) || 5000) * 100),
            language,
          }),
        });
        await refreshDashboard();
      } finally {
        setSaving(false);
      }
    }
    navigate(user?.role === "owner" || isNewAccount ? "/owner" : "/staff");
  };

  return (
    <div className="bg-[#EFE6D8] min-h-screen flex justify-center">
      <div className="bg-[#FFF9EF] text-[#1F1B18] min-h-screen flex flex-col w-full max-w-md border-x border-[#DFD9D1] shadow-xl px-5 py-6">
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#2E3A87] text-white font-bold text-sm shadow-sm">
              {step}
            </span>
            <div className="flex flex-col">
              <span className="text-bilingual-primary text-[#1F1B18]">Step {step} of 3</span>
              <span className="text-caption text-[#6B6257]">
                {step === 1
                  ? dict.setup.subtitle
                  : step === 2
                    ? isNewAccount
                      ? "Create Shop or Join Team"
                      : "Shop Details & GST Profile"
                    : "Add First Customer (Optional)"}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-1.5 bg-[#F9F3EA] border border-[#DFD9D1] px-3 py-1.5 rounded-full">
            {[1, 2, 3].map((n) => (
              <span
                key={n}
                className={`w-2.5 h-2.5 rounded-full ${
                  step >= n ? "bg-[#2E3A87]" : "bg-[#DFD9D1]"
                }`}
              />
            ))}
          </div>
        </div>

        {step === 1 && (
          <>
            <div className="mb-4">
              <h1 className="text-headline-lg text-[#1F1B18] tracking-tight mb-1">
                {dict.setup.title}
              </h1>
              <p className="text-body-md text-[#6B6257]">{dict.setup.desc}</p>
            </div>

            <div
              className="grid grid-cols-2 gap-3 mb-5"
              role="radiogroup"
              aria-label="Language selection"
            >
              {LANGUAGE_OPTIONS.map((opt) => {
                const active = language === opt.code;
                return (
                  <button
                    key={opt.code}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    onClick={() => void setLanguage(opt.code)}
                    className={`flex flex-col justify-between text-left p-4 rounded-2xl border-2 transition-all shadow-sm min-h-[76px] ${
                      active
                        ? "bg-[#E8EBF7] border-[#2E3A87] text-[#2E3A87]"
                        : "bg-white border-[#DFD9D1] text-[#1F1B18]"
                    }`}
                  >
                    <div className="flex items-start justify-between w-full">
                      <span className="text-headline-md font-bold">{opt.nativeName}</span>
                      {active && (
                        <span className="flex items-center justify-center w-6 h-6 rounded-full bg-[#2E3A87] text-white">
                          <span className="material-symbols-outlined material-symbols-filled text-[16px]">
                            check
                          </span>
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between mt-1 w-full">
                      <span className="text-caption text-[#6B6257]">{opt.englishName}</span>
                      {opt.isDefault && (
                        <span className="text-[11px] text-[#2E3A87] font-bold uppercase">
                          Default
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="rounded-2xl bg-[#F9F3EA] border border-[#DFD9D1] shadow-sm p-4 mb-5">
              <div className="flex items-start gap-3">
                <div className="w-11 h-11 rounded-full bg-[#E8EBF7] flex items-center justify-center text-[#2E3A87] shrink-0">
                  <span className="material-symbols-outlined text-[24px]">mic</span>
                </div>
                <div className="flex-1">
                  <h2 className="text-bilingual-primary text-[#1F1B18]">{dict.setup.micTitle}</h2>
                  <p className="text-caption text-[#6B6257] mt-0.5">{dict.setup.micDesc}</p>
                  <button
                    type="button"
                    onClick={() => void testMicrophone()}
                    className={`mt-3 px-4 py-2 rounded-xl text-caption font-bold border ${
                      micStatus === "granted"
                        ? "bg-[#E8EBF7] text-[#2E3A87] border-[#6C7AC9]"
                        : micStatus === "denied"
                          ? "bg-[#FDE8D7] text-[#9A3412] border-[#C2410C]"
                          : "bg-[#2E3A87] text-white border-[#2E3A87]"
                    }`}
                  >
                    {micStatus === "granted"
                      ? "Microphone Ready ✓"
                      : micStatus === "denied"
                        ? "Mic Blocked (Text fallback enabled)"
                        : dict.setup.allowMic}
                  </button>
                </div>
              </div>
            </div>
          </>
        )}

        {step === 2 && isNewAccount && (
          <div className="space-y-4 mb-5">
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  setAccountMode("create_shop");
                  setErrorMsg("");
                }}
                className={`p-3.5 rounded-2xl border-2 text-left transition-all ${
                  accountMode === "create_shop"
                    ? "bg-[#E8EBF7] border-[#2E3A87] text-[#2E3A87]"
                    : "bg-[#F9F3EA] border-[#DFD9D1] text-[#1F1B18]"
                }`}
              >
                <span className="material-symbols-outlined text-[22px] mb-1 block">storefront</span>
                <span className="block text-label-md font-bold">Create New Shop</span>
                <span className="block text-[11px] opacity-80">I am the Shop Owner</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setAccountMode("join_shop");
                  setErrorMsg("");
                }}
                className={`p-3.5 rounded-2xl border-2 text-left transition-all ${
                  accountMode === "join_shop"
                    ? "bg-[#E8EBF7] border-[#2E3A87] text-[#2E3A87]"
                    : "bg-[#F9F3EA] border-[#DFD9D1] text-[#1F1B18]"
                }`}
              >
                <span className="material-symbols-outlined text-[22px] mb-1 block">group_add</span>
                <span className="block text-label-md font-bold">Join Existing Shop</span>
                <span className="block text-[11px] opacity-80">I have a Shop Code</span>
              </button>
            </div>

            {accountMode === "create_shop" ? (
              <div className="bg-[#F9F3EA] rounded-2xl p-5 border border-[#DFD9D1] shadow-sm space-y-3.5">
                <h1 className="text-headline-md font-bold text-[#2E3A87]">Create Your Shop</h1>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    Your Name (Owner) *
                  </label>
                  <input
                    type="text"
                    value={ownerName}
                    onChange={(e) => setOwnerName(e.target.value)}
                    placeholder="e.g. Mukul"
                    className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
                  />
                </div>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    Shop Name *
                  </label>
                  <input
                    type="text"
                    value={shopName}
                    onChange={(e) => setShopName(e.target.value)}
                    placeholder="e.g. Vyas Kirana Store"
                    className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3] font-semibold"
                  />
                </div>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    Shop Address (Optional)
                  </label>
                  <input
                    type="text"
                    value={shopAddress}
                    onChange={(e) => setShopAddress(e.target.value)}
                    placeholder="Market Road, City"
                    className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
                  />
                </div>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    GSTIN (Optional)
                  </label>
                  <input
                    type="text"
                    value={gstin}
                    onChange={(e) => setGstin(e.target.value)}
                    placeholder="29AAACS..."
                    className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
                  />
                </div>
                <label className="flex items-center gap-2 text-caption text-[#4A433B] pt-1">
                  <input
                    type="checkbox"
                    checked={seedSampleItems}
                    onChange={(e) => setSeedSampleItems(e.target.checked)}
                    className="rounded border-[#C8BFB3]"
                  />
                  <span>Start with sample grocery items (Rice, Dal, Sugar, Oil)</span>
                </label>
              </div>
            ) : (
              <div className="bg-[#F9F3EA] rounded-2xl p-5 border border-[#DFD9D1] shadow-sm space-y-3.5">
                <h1 className="text-headline-md font-bold text-[#2E3A87]">Join Shop as Staff</h1>
                <p className="text-caption text-[#6B6257]">
                  Ask your shop owner for the 6-character Invite Code from their More → Team &amp;
                  Staff screen.
                </p>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    Your Name *
                  </label>
                  <input
                    type="text"
                    value={staffName}
                    onChange={(e) => setStaffName(e.target.value)}
                    placeholder="e.g. Ravi"
                    className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
                  />
                </div>
                <div>
                  <label className="block text-caption font-bold text-[#4A433B] mb-1">
                    Shop Invite Code *
                  </label>
                  <input
                    type="text"
                    value={inviteCode}
                    onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
                    placeholder="e.g. SLT482"
                    maxLength={8}
                    className="w-full h-12 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3] text-headline-md font-bold tracking-widest uppercase"
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {step === 2 && !isNewAccount && (
          <div className="bg-[#F9F3EA] rounded-2xl p-5 border border-[#DFD9D1] shadow-sm space-y-4 mb-5">
            <h1 className="text-headline-md font-bold text-[#2E3A87]">Shop Details</h1>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">Shop Name</label>
              <input
                type="text"
                value={shopName}
                onChange={(e) => setShopName(e.target.value)}
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3] font-semibold"
              />
            </div>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">
                Shop Address
              </label>
              <input
                type="text"
                value={shopAddress}
                onChange={(e) => setShopAddress(e.target.value)}
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">Owner Name</label>
              <input
                type="text"
                value={ownerName}
                onChange={(e) => setOwnerName(e.target.value)}
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">
                GSTIN (Optional)
              </label>
              <input
                type="text"
                value={gstin}
                onChange={(e) => setGstin(e.target.value)}
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="bg-[#F9F3EA] rounded-2xl p-5 border border-[#DFD9D1] shadow-sm space-y-4 mb-5">
            <h1 className="text-headline-md font-bold text-[#2E3A87]">
              Add First Customer (Optional)
            </h1>
            <p className="text-caption text-[#6B6257]">
              You can add your first credit customer now (WhatsApp number is optional) or skip and
              go straight to your dashboard.
            </p>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">
                Customer Name
              </label>
              <input
                type="text"
                value={custName}
                onChange={(e) => setCustName(e.target.value)}
                placeholder="e.g. Anand Kirana"
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">
                WhatsApp Phone (Optional)
              </label>
              <input
                type="tel"
                value={custPhone}
                onChange={(e) => setCustPhone(e.target.value)}
                placeholder="Leave blank if none, or +91 98..."
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
            <div>
              <label className="block text-caption font-bold text-[#4A433B] mb-1">
                Credit Limit (₹)
              </label>
              <input
                type="number"
                value={custLimitRupees}
                onChange={(e) => setCustLimitRupees(e.target.value)}
                className="w-full h-11 px-3 rounded-xl bg-[#FFFFFF] border border-[#C8BFB3]"
              />
            </div>
          </div>
        )}

        {errorMsg && (
          <div className="mb-3 p-3 rounded-xl bg-[#FDE8D7] border border-[#C2410C] text-[#9A3412] text-caption font-semibold">
            {errorMsg}
          </div>
        )}

        <div className="mt-auto sticky bottom-0 pt-2 pb-3 flex gap-2">
          {step > 1 && (
            <button
              type="button"
              onClick={() => setStep((s) => (s === 3 ? 2 : 1))}
              className="px-5 h-[54px] rounded-full bg-white border border-[#C8BFB3] text-[#1F1B18] text-label-md font-bold"
            >
              Back
            </button>
          )}
          <button
            type="button"
            disabled={saving}
            onClick={() => void handleNext()}
            className="flex-1 h-[54px] rounded-full bg-[#2E3A87] text-white text-label-md font-bold flex items-center justify-center gap-2 shadow-md"
          >
            <span>
              {step === 3
                ? "Finish Setup"
                : step === 2 && isNewAccount
                  ? accountMode === "create_shop"
                    ? "Create Shop"
                    : "Join Shop"
                  : dict.setup.continue}
            </span>
            <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
          </button>
        </div>
      </div>
    </div>
  );
};
