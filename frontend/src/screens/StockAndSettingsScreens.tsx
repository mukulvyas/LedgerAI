import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { AppShell } from "../components/AppShell";
import { APP_NAME, TAGLINE } from "../config/brand";
import { LANGUAGE_OPTIONS } from "../i18n";
import { ApiUser, ItemRecord, apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

const formatItemCount = (count: number) => `${count} ${count === 1 ? "item" : "items"}`;

/**
 * Stock (/stock):
 * Friendly inventory view with clear stock-level bars, "Running low" status pills,
 * fixed item plurals, and a clear 48px+ Reorder button for low/out-of-stock SKUs.
 */
export const StockScreen: React.FC = () => {
  const { dict, token, items, refreshDashboard, setVoiceSheetOpen, startVoiceSession } = useApp();
  const [query, setQuery] = useState("");
  const [poMessage, setPoMessage] = useState("");
  const [editingItem, setEditingItem] = useState<ItemRecord | null>(null);
  const [editQty, setEditQty] = useState("");
  const [addingItem, setAddingItem] = useState(false);
  const [newSku, setNewSku] = useState("");
  const [newName, setNewName] = useState("");
  const [newUnit, setNewUnit] = useState("kg");
  const [newPriceRupees, setNewPriceRupees] = useState("60");
  const [newQty, setNewQty] = useState("50");

  const lowItems = items.filter(
    (i) => Number(i.stock_qty) <= Number(i.reorder_level) && Number(i.stock_qty) > 0
  );
  const outItems = items.filter((i) => Number(i.stock_qty) <= 0);
  const attentionItems = items.filter((i) => Number(i.stock_qty) <= Number(i.reorder_level));

  const filtered = items.filter((i) =>
    !query.trim()
      ? true
      : i.name.toLowerCase().includes(query.toLowerCase()) ||
        i.sku.toLowerCase().includes(query.toLowerCase())
  );

  const openVoice = async () => {
    setVoiceSheetOpen(true);
    await startVoiceSession();
  };

  const handleDraftPo = async (sku: string, qty: string) => {
    const res = await apiFetch<{ message_text: string }>("/api/purchase-orders", token, {
      method: "POST",
      body: JSON.stringify({ sku, qty: Number(qty) || 25 }),
    });
    setPoMessage(`${res.message_text} (Added to Owner approvals)`);
    await refreshDashboard();
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingItem) return;
    await apiFetch(`/api/items/${encodeURIComponent(editingItem.sku)}`, token, {
      method: "PATCH",
      body: JSON.stringify({ stock_qty: Number(editQty) }),
    });
    setEditingItem(null);
    await refreshDashboard();
  };

  const handleAddItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSku.trim() || !newName.trim()) return;
    await apiFetch("/api/items", token, {
      method: "POST",
      body: JSON.stringify({
        sku: newSku.trim().toUpperCase(),
        name: newName.trim(),
        unit: newUnit,
        price_paise: Math.round((Number(newPriceRupees) || 0) * 100),
        stock_qty: Number(newQty) || 0,
        reorder_level: 10,
      }),
    });
    setAddingItem(false);
    setNewSku("");
    setNewName("");
    await refreshDashboard();
  };

  const pickCategoryIcon = (name: string) => {
    const lower = name.toLowerCase();
    if (lower.includes("oil") || lower.includes("ghee")) return "oil_barrel";
    if (lower.includes("sugar")) return "cookie";
    return "grain";
  };

  return (
    <AppShell subtitle={dict.nav.stock}>
      <div className="space-y-4">
        {/* 1. Header & Search Bar */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-headline-lg text-on-surface font-bold tracking-tight">
              {dict.stock.title}
            </h1>
            <p className="text-caption text-on-surface-variant font-medium">
              {dict.stock.subtitle}
            </p>
          </div>
          <div className="w-11 h-11 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm">
            <span className="material-symbols-outlined text-[22px]">warehouse</span>
          </div>
        </div>

        <div className="flex items-center bg-surface-container-lowest border border-surface-dim rounded-full shadow-sm px-3.5 py-1.5 gap-2">
          <span className="material-symbols-outlined text-on-surface-variant text-[22px]">
            search
          </span>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={dict.stock.searchPlaceholder}
            className="bg-transparent flex-1 h-11 text-body-md text-on-surface placeholder:text-on-surface-variant/70 focus:outline-none min-w-0"
          />
          <button
            type="button"
            onClick={() => setQuery(query ? "" : "OIL")}
            aria-label="Scan barcode"
            className="w-11 h-11 rounded-full bg-surface-container-low flex items-center justify-center text-on-surface-variant"
          >
            <span className="material-symbols-outlined text-[20px]">barcode_scanner</span>
          </button>
          <button
            type="button"
            onClick={() => void openVoice()}
            aria-label="Voice search stock"
            className="w-11 h-11 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm"
          >
            <span className="material-symbols-outlined text-[20px]">mic</span>
          </button>
        </div>

        {/* 2. Stock Overview Summary Tiles with fixed plurals */}
        <div className="grid grid-cols-3 gap-2.5">
          <div className="bg-primary-fixed border border-primary-fixed-dim rounded-[20px] p-3.5 shadow-sm flex flex-col justify-between min-h-[88px]">
            <span className="text-[11px] font-bold text-primary leading-tight">All stock</span>
            <div className="mt-2">
              <span className="text-headline-md text-primary font-bold">
                {formatItemCount(items.length)}
              </span>
            </div>
          </div>

          <div className="bg-marigold-soft border border-marigold rounded-[20px] p-3.5 shadow-sm flex flex-col justify-between min-h-[88px]">
            <div className="flex items-center justify-between gap-1">
              <span className="text-[11px] font-bold text-marigold-deep leading-tight">
                {dict.stock.lowStock}
              </span>
              <span className="w-2.5 h-2.5 rounded-full bg-marigold shrink-0" />
            </div>
            <div className="mt-2">
              <span className="text-headline-md text-marigold-deep font-bold">
                {formatItemCount(lowItems.length)}
              </span>
            </div>
          </div>

          <div className="bg-coral-soft border border-coral-border rounded-[20px] p-3.5 shadow-sm flex flex-col justify-between min-h-[88px]">
            <div className="flex items-center justify-between gap-1">
              <span className="text-[11px] font-bold text-coral-deep leading-tight">
                Out of stock
              </span>
              <span className="w-2.5 h-2.5 rounded-full bg-coral shrink-0" />
            </div>
            <div className="mt-2">
              <span className="text-headline-md text-coral-deep font-bold">
                {formatItemCount(outItems.length)}
              </span>
            </div>
          </div>
        </div>

        {/* 3. Quick Reorder Banner */}
        {attentionItems.length > 0 && (
          <div className="bg-marigold-soft border border-marigold rounded-[20px] p-4 shadow-sm flex flex-col gap-3">
            <div className="flex items-start gap-3">
              <div className="w-11 h-11 rounded-full bg-surface-container-lowest text-marigold-deep flex items-center justify-center shrink-0 shadow-sm">
                <span className="material-symbols-outlined text-[24px]">inventory_2</span>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="text-label-md text-on-surface font-bold">
                    {attentionItems[0].name} is {Number(attentionItems[0].stock_qty) <= 0 ? "out of stock" : "running low"}
                  </span>
                </div>
                <p className="text-caption text-on-surface-variant mt-0.5 leading-snug">
                  {attentionItems[0].stock_qty} {attentionItems[0].unit} left (minimum{" "}
                  {attentionItems[0].reorder_level} {attentionItems[0].unit})
                </p>
              </div>
            </div>
            <div className="flex justify-end">
              <motion.button
                whileTap={{ scale: 0.97 }}
                type="button"
                onClick={() => void handleDraftPo(attentionItems[0].sku, attentionItems[0].reorder_qty)}
                className="min-h-[48px] px-5 rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center gap-2 shadow-sm"
              >
                <span className="material-symbols-outlined text-[18px]">add_shopping_cart</span>
                <span>
                  Reorder {attentionItems[0].reorder_qty} {attentionItems[0].unit}
                </span>
              </motion.button>
            </div>
          </div>
        )}

        {poMessage && (
          <div className="p-3.5 rounded-2xl bg-money-soft border border-money-border text-money text-caption font-bold">
            {poMessage}
          </div>
        )}

        {/* Inline Edit Modal Card */}
        {editingItem && (
          <form
            onSubmit={(e) => void handleSaveEdit(e)}
            className="p-4 rounded-[20px] bg-surface-container-lowest border-2 border-primary shadow-md space-y-3"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-label-md font-bold text-primary">
                Update stock: {editingItem.name}
              </h2>
              <button
                type="button"
                onClick={() => setEditingItem(null)}
                className="min-h-[48px] px-3 text-caption font-bold text-on-surface-variant"
              >
                Cancel
              </button>
            </div>
            <div className="flex gap-2">
              <input
                type="number"
                step="0.5"
                value={editQty}
                onChange={(e) => setEditQty(e.target.value)}
                className="flex-1 h-12 px-3.5 rounded-2xl bg-surface border border-surface-dim text-body-md font-bold"
              />
              <button
                type="submit"
                className="min-h-[48px] px-5 rounded-2xl bg-primary text-on-primary text-caption font-bold"
              >
                Save qty
              </button>
            </div>
          </form>
        )}

        {/* 4. Stock Items List with Stock-Level Bars */}
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between px-1">
            <span className="text-headline-md font-bold text-on-surface">Stock list</span>
            <span className="text-caption font-medium text-on-surface-variant">
              {formatItemCount(filtered.length)}
            </span>
          </div>

          {filtered.map((item) => {
            const qty = Math.max(0, Number(item.stock_qty) || 0);
            const reorderAt = Math.max(1, Number(item.reorder_level) || 10);
            const isOut = qty <= 0;
            const isLow = !isOut && qty <= reorderAt;
            const healthyTarget = Math.max(reorderAt * 3, qty, 10);
            const levelPct = isOut
              ? 0
              : Math.min(100, Math.max(10, Math.round((qty / healthyTarget) * 100)));

            const iconBg = isOut
              ? "bg-coral-soft text-coral-deep"
              : isLow
                ? "bg-marigold-soft text-marigold-deep"
                : "bg-money-soft text-money";
            const badgeClass = isOut
              ? "bg-coral-soft text-coral-deep"
              : isLow
                ? "bg-marigold-soft text-marigold-deep"
                : "bg-money-soft text-money";
            const trackClass = isOut
              ? "bg-coral-soft"
              : isLow
                ? "bg-marigold-soft"
                : "bg-money-soft";
            const fillClass = isOut ? "bg-coral" : isLow ? "bg-marigold" : "bg-money";

            return (
              <div
                key={item.sku}
                className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-4 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col gap-3"
              >
                <div className="flex items-start justify-between gap-2.5">
                  <div className="flex items-start gap-3 min-w-0">
                    <div
                      className={`w-12 h-12 rounded-2xl flex items-center justify-center shrink-0 ${iconBg}`}
                    >
                      <span className="material-symbols-outlined text-[24px]">
                        {pickCategoryIcon(item.name)}
                      </span>
                    </div>
                    <div className="flex flex-col min-w-0">
                      <h2 className="text-bilingual-primary font-bold text-on-surface truncate">
                        {item.name}
                      </h2>
                      <span className="text-caption text-on-surface-variant mt-0.5">
                        {formatRupees(item.price_paise)}/{item.unit} · Reorder at{" "}
                        {item.reorder_level} {item.unit}
                      </span>
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-1 rounded-full text-[11px] font-bold shrink-0 ${badgeClass}`}
                  >
                    {isOut ? "Out of stock" : isLow ? dict.stock.lowStock : "In stock"}
                  </span>
                </div>

                {/* Stock-Level Bar */}
                <div className="space-y-1">
                  <div className="flex items-center justify-between text-caption">
                    <span
                      className={`font-bold ${
                        isOut ? "text-coral-deep" : isLow ? "text-marigold-deep" : "text-on-surface"
                      }`}
                    >
                      {item.stock_qty} {item.unit} left
                    </span>
                    <span className="text-on-surface-variant text-[11px]">
                      Min {item.reorder_level} {item.unit}
                    </span>
                  </div>
                  <div className={`w-full h-2.5 rounded-full overflow-hidden ${trackClass}`}>
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${fillClass}`}
                      style={{ width: `${levelPct}%` }}
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-0.5">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingItem(item);
                      setEditQty(String(item.stock_qty));
                    }}
                    className="min-h-[48px] px-4 rounded-full bg-surface-container-low border border-surface-dim text-on-surface text-caption font-bold flex items-center gap-1.5"
                  >
                    <span className="material-symbols-outlined text-[16px]">edit</span>
                    <span>Edit qty</span>
                  </button>

                  {isOut || isLow ? (
                    <div className="flex items-center gap-2">
                      {isOut && (
                        <a
                          href="tel:+919880011223"
                          aria-label={`Call supplier for ${item.name}`}
                          className="min-h-[48px] min-w-[48px] px-3 rounded-full bg-coral-soft text-coral-deep text-caption font-bold flex items-center justify-center"
                        >
                          <span className="material-symbols-outlined text-[18px]">call</span>
                        </a>
                      )}
                      <motion.button
                        whileTap={{ scale: 0.96 }}
                        type="button"
                        onClick={() => void handleDraftPo(item.sku, item.reorder_qty)}
                        className="min-h-[48px] px-4 rounded-full bg-primary text-on-primary text-caption font-bold flex items-center gap-1.5 shadow-sm"
                      >
                        <span className="material-symbols-outlined text-[17px]">
                          add_shopping_cart
                        </span>
                        <span>Reorder {item.reorder_qty} {item.unit}</span>
                      </motion.button>
                    </div>
                  ) : (
                    <motion.button
                      whileTap={{ scale: 0.96 }}
                      type="button"
                      onClick={() => void handleDraftPo(item.sku, item.reorder_qty)}
                      className="min-h-[48px] px-4 rounded-full bg-primary-fixed text-primary text-caption font-bold flex items-center gap-1.5"
                    >
                      <span className="material-symbols-outlined text-[17px]">
                        add_shopping_cart
                      </span>
                      <span>Reorder</span>
                    </motion.button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* 5. Add New Item Form or Bottom Actions */}
        {addingItem ? (
          <form
            onSubmit={(e) => void handleAddItem(e)}
            className="p-4 rounded-[20px] bg-surface-container-lowest border border-surface-dim shadow-sm space-y-2.5"
          >
            <p className="text-label-md font-bold text-primary">Add New Inventory Item</p>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={newSku}
                onChange={(e) => setNewSku(e.target.value)}
                placeholder="SKU (e.g. DAL_TOOR)"
                className="h-12 px-3 rounded-xl bg-surface border border-surface-dim text-caption"
              />
              <input
                type="text"
                value={newUnit}
                onChange={(e) => setNewUnit(e.target.value)}
                placeholder="Unit (kg / litre)"
                className="h-12 px-3 rounded-xl bg-surface border border-surface-dim text-caption"
              />
            </div>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Item name"
              className="w-full h-12 px-3 rounded-xl bg-surface border border-surface-dim text-caption"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                value={newPriceRupees}
                onChange={(e) => setNewPriceRupees(e.target.value)}
                placeholder="Price ₹"
                className="h-12 px-3 rounded-xl bg-surface border border-surface-dim text-caption"
              />
              <input
                type="number"
                value={newQty}
                onChange={(e) => setNewQty(e.target.value)}
                placeholder="Initial Stock Qty"
                className="h-12 px-3 rounded-xl bg-surface border border-surface-dim text-caption"
              />
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                className="flex-1 min-h-[48px] rounded-full bg-primary text-on-primary text-caption font-bold"
              >
                Save Item
              </button>
              <button
                type="button"
                onClick={() => setAddingItem(false)}
                className="px-5 min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-caption font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="w-full flex items-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={() => setAddingItem(true)}
              className="flex-1 min-h-[52px] rounded-full bg-primary text-on-primary text-label-md font-bold flex items-center justify-center gap-2 shadow-sm"
            >
              <span className="material-symbols-outlined text-[20px]">add</span>
              <span>Add item</span>
            </button>
            <button
              type="button"
              onClick={() => void openVoice()}
              className="min-h-[52px] px-5 rounded-full bg-primary-fixed border border-primary-fixed-dim text-primary text-label-md font-bold flex items-center justify-center gap-2 shadow-sm"
            >
              <span className="material-symbols-outlined text-[20px]">mic</span>
              <span className="whitespace-nowrap">Voice update</span>
            </button>
          </div>
        )}
      </div>
    </AppShell>
  );
};

/**
 * More & Settings (/more):
 * Cleanly grouped settings cards with warm cream surfaces and 48px+ touch targets.
 * Staff do not see "Edit Shop Profile" (owner-only action).
 */
export const SettingsScreen: React.FC = () => {
  const {
    dict,
    user,
    shop,
    token,
    language,
    setLanguage,
    setToken,
    devModeOpen,
    setDevModeOpen,
    demoModeOpen,
    setDemoModeOpen,
    refreshDashboard,
  } = useApp();
  const navigate = useNavigate();

  const [voiceSpeed, setVoiceSpeed] = useState<"0.85" | "1.0" | "1.2">("1.0");
  const [readbackOn, setReadbackOn] = useState(true);
  const [editingShop, setEditingShop] = useState(false);
  const [shopName, setShopName] = useState(shop?.name || "Sri Lakshmi Traders");
  const [shopAddress, setShopAddress] = useState(shop?.address || "Shop #14, Grain Mandi Road");
  const [saveNote, setSaveNote] = useState("");
  const [teamInviteCode, setTeamInviteCode] = useState(shop?.invite_code || "");
  const [teamMembers, setTeamMembers] = useState<ApiUser[]>([]);
  const [addingStaff, setAddingStaff] = useState(false);
  const [newStaffName, setNewStaffName] = useState("");
  const [newStaffPhone, setNewStaffPhone] = useState("");
  const [newStaffEmail, setNewStaffEmail] = useState("");
  const [teamError, setTeamError] = useState("");
  const [teamNote, setTeamNote] = useState("");
  const isOwner = user?.role === "owner";

  const loadTeam = useCallback(async () => {
    if (!isOwner) return;
    try {
      const res = await apiFetch<{ invite_code: string; members: ApiUser[] }>(
        "/api/shop/staff",
        token
      );
      setTeamInviteCode(res.invite_code);
      setTeamMembers(res.members);
    } catch {
      // Ignore if backend unavailable
    }
  }, [isOwner, token]);

  useEffect(() => {
    void loadTeam();
  }, [loadTeam]);

  const handleAddStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    setTeamError("");
    setTeamNote("");
    try {
      await apiFetch("/api/shop/staff", token, {
        method: "POST",
        body: JSON.stringify({
          name: newStaffName.trim(),
          phone: newStaffPhone.trim(),
          email: newStaffEmail.trim(),
        }),
      });
      setNewStaffName("");
      setNewStaffPhone("");
      setNewStaffEmail("");
      setAddingStaff(false);
      setTeamNote("Staff member added! They can sign in with their phone/email right away.");
      await loadTeam();
    } catch (err) {
      setTeamError(err instanceof Error ? err.message : "Could not add staff member");
    }
  };

  const handleRemoveStaff = async (userId: string) => {
    setTeamError("");
    setTeamNote("");
    try {
      await apiFetch(`/api/shop/staff/${userId}`, token, { method: "DELETE" });
      await loadTeam();
      setTeamNote("Staff member removed.");
    } catch (err) {
      setTeamError(err instanceof Error ? err.message : "Could not remove staff member");
    }
  };

  const handleRotateCode = async () => {
    setTeamError("");
    try {
      const res = await apiFetch<{ invite_code: string }>("/api/shop/invite-code/rotate", token, {
        method: "POST",
      });
      setTeamInviteCode(res.invite_code);
      setTeamNote("Generated a new shop invite code.");
    } catch (err) {
      setTeamError(err instanceof Error ? err.message : "Could not rotate code");
    }
  };

  const speakSampleVoice = () => {
    if (!("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(
      `${APP_NAME} is ready in ${language.toUpperCase()} at ${voiceSpeed}x speed.`
    );
    utter.rate = Number(voiceSpeed);
    window.speechSynthesis.speak(utter);
  };

  const handleSaveShop = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/shop", token, {
      method: "PATCH",
      body: JSON.stringify({
        name: shopName,
        address: shopAddress,
        gstin: shop?.gstin || "29AAACS1234F1Z5",
        default_language: language,
      }),
    });
    setEditingShop(false);
    setSaveNote("Shop profile updated!");
    await refreshDashboard();
  };

  return (
    <AppShell subtitle={dict.nav.more}>
      <div className="space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-headline-lg text-on-surface font-bold tracking-tight">
              {dict.settings.title}
            </h1>
            <p className="text-caption text-on-surface-variant font-medium">
              {dict.settings.subtitle}
            </p>
          </div>
          <div className="w-11 h-11 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm">
            <span className="material-symbols-outlined text-[20px]">tune</span>
          </div>
        </div>

        {/* Group 1: Shop & Account */}
        <section className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col gap-4">
          <div className="flex items-start gap-3.5">
            <div className="relative shrink-0">
              <div className="w-14 h-14 rounded-full bg-primary text-on-primary text-headline-md font-bold flex items-center justify-center">
                {(user?.name || "R").slice(0, 1).toUpperCase()}
              </div>
              <div className="absolute -bottom-1 -right-1 bg-marigold-soft text-marigold-deep w-6 h-6 rounded-full flex items-center justify-center shadow-sm border border-white">
                <span className="material-symbols-outlined material-symbols-filled text-[14px]">
                  verified
                </span>
              </div>
            </div>
            <div className="flex flex-col min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-body-lg text-on-surface font-bold truncate">
                  {user?.name || "Raju"}
                </span>
                <span
                  className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full uppercase shrink-0 ${
                    isOwner
                      ? "bg-primary text-on-primary"
                      : "bg-primary-fixed text-primary"
                  }`}
                >
                  {isOwner ? "Owner" : "Staff"}
                </span>
              </div>
              <p className="text-body-md text-on-surface-variant truncate mt-0.5 font-medium">
                {shop?.name || "Sri Lakshmi Traders"}
              </p>
              <div className="flex items-center gap-1.5 mt-1 text-on-surface-variant">
                <span className="material-symbols-outlined text-[16px] text-primary">call</span>
                <span className="text-caption font-semibold">
                  {shop?.owner_phone || "+91 98765 43210"}
                </span>
              </div>
            </div>
          </div>

          {isOwner &&
            (editingShop ? (
              <form
                onSubmit={(e) => void handleSaveShop(e)}
                className="space-y-2.5 pt-3 border-t border-surface-dim"
              >
                <input
                  type="text"
                  value={shopName}
                  onChange={(e) => setShopName(e.target.value)}
                  placeholder="Shop name"
                  className="w-full h-12 px-3.5 rounded-2xl bg-surface border border-surface-dim text-caption font-semibold"
                />
                <input
                  type="text"
                  value={shopAddress}
                  onChange={(e) => setShopAddress(e.target.value)}
                  placeholder="Shop address"
                  className="w-full h-12 px-3.5 rounded-2xl bg-surface border border-surface-dim text-caption"
                />
                <div className="flex gap-2">
                  <button
                    type="submit"
                    className="flex-1 min-h-[48px] rounded-full bg-primary text-on-primary text-caption font-bold"
                  >
                    Save Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingShop(false)}
                    className="px-5 min-h-[48px] rounded-full bg-surface-container-low border border-surface-dim text-caption font-bold"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <button
                type="button"
                onClick={() => setEditingShop(true)}
                className="w-full min-h-[48px] bg-surface-container-low border border-surface-dim rounded-full px-4 flex items-center justify-between"
              >
                <div className="flex items-center gap-2.5 text-primary">
                  <span className="material-symbols-outlined text-[20px]">storefront</span>
                  <span className="text-label-md font-bold">Edit Shop Profile</span>
                </div>
                <span className="material-symbols-outlined text-primary text-[20px]">
                  chevron_right
                </span>
              </button>
            ))}

          {!isOwner && (
            <div className="px-3.5 py-2.5 rounded-xl bg-surface-container-low text-caption text-on-surface-variant flex items-center gap-2">
              <span className="material-symbols-outlined text-[16px] text-primary">info</span>
              <span>Only the shop owner can edit shop details.</span>
            </div>
          )}

          {saveNote && <p className="text-caption font-bold text-money">{saveNote}</p>}
        </section>

        {/* Group 1B: Team & Staff (Owner Only) */}
        {isOwner && (
          <section>
            <div className="flex items-center justify-between mb-2 px-1">
              <div className="flex items-center gap-2">
                <span className="material-symbols-outlined text-primary text-[20px]">group</span>
                <h2 className="text-label-md font-bold text-on-surface uppercase tracking-wider">
                  Team &amp; Staff
                </h2>
              </div>
              <button
                type="button"
                onClick={() => {
                  setAddingStaff((v) => !v);
                  setTeamError("");
                }}
                className="text-caption font-bold text-primary"
              >
                {addingStaff ? "Close" : "+ Add Staff"}
              </button>
            </div>
            <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-4 shadow-[0_4px_18px_rgba(37,49,133,0.06)] space-y-3">
              {/* Shop Invite Code */}
              <div className="p-3 rounded-2xl bg-primary-fixed/50 border border-primary-fixed-dim flex items-center justify-between gap-2">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-on-surface-variant block">
                    Shop Invite Code
                  </span>
                  <span className="text-headline-md font-extrabold tracking-widest text-primary">
                    {teamInviteCode || shop?.invite_code || "------"}
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      const code = teamInviteCode || shop?.invite_code || "";
                      if (code && navigator.clipboard) {
                        void navigator.clipboard.writeText(code);
                        setTeamNote(`Copied code ${code}`);
                      }
                    }}
                    className="px-3 min-h-[36px] rounded-full bg-primary text-on-primary text-[11px] font-bold"
                  >
                    Copy
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleRotateCode()}
                    className="px-3 min-h-[36px] rounded-full bg-surface border border-surface-dim text-on-surface text-[11px] font-bold"
                  >
                    New Code
                  </button>
                </div>
              </div>
              <p className="text-[11px] text-on-surface-variant">
                Add your worker&apos;s phone/email below, or share this Shop Code so they can join
                as Counter Staff.
              </p>

              {addingStaff && (
                <form
                  onSubmit={(e) => void handleAddStaff(e)}
                  className="p-3 rounded-2xl bg-surface-container-low border border-surface-dim space-y-2"
                >
                  <input
                    type="text"
                    value={newStaffName}
                    onChange={(e) => setNewStaffName(e.target.value)}
                    placeholder="Staff name (e.g. Ravi)"
                    className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md"
                  />
                  <input
                    type="tel"
                    value={newStaffPhone}
                    onChange={(e) => setNewStaffPhone(e.target.value)}
                    placeholder="Mobile number (+91 98...)"
                    className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md"
                  />
                  <input
                    type="email"
                    value={newStaffEmail}
                    onChange={(e) => setNewStaffEmail(e.target.value)}
                    placeholder="Email (optional, if using Google login)"
                    className="w-full h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md"
                  />
                  <button
                    type="submit"
                    className="w-full min-h-[44px] rounded-full bg-primary text-on-primary text-label-md font-bold"
                  >
                    Save Staff Member
                  </button>
                </form>
              )}

              {teamError && (
                <p className="text-caption font-semibold text-coral-deep">{teamError}</p>
              )}
              {teamNote && <p className="text-caption font-semibold text-money">{teamNote}</p>}

              <div className="divide-y divide-surface-dim">
                {teamMembers.map((m) => (
                  <div key={m.user_id} className="py-2.5 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-label-md font-bold text-on-surface truncate">{m.name}</p>
                      <p className="text-[11px] text-on-surface-variant truncate">
                        {m.phone || m.email || "Active member"}
                      </p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          m.role === "owner"
                            ? "bg-primary text-on-primary"
                            : "bg-primary-fixed text-primary"
                        }`}
                      >
                        {m.role}
                      </span>
                      {m.role !== "owner" && (
                        <button
                          type="button"
                          onClick={() => void handleRemoveStaff(m.user_id)}
                          aria-label={`Remove ${m.name}`}
                          className="px-2.5 py-1 rounded-full bg-coral-soft text-coral-deep text-[11px] font-bold"
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </section>
        )}

        {/* Group 2: Voice & Language */}
        <section>
          <div className="flex items-center gap-2 mb-2 px-1">
            <span className="material-symbols-outlined text-primary text-[20px]">
              record_voice_over
            </span>
            <h2 className="text-label-md font-bold text-on-surface uppercase tracking-wider">
              {dict.settings.voiceAndLang}
            </h2>
          </div>
          <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col gap-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex flex-col pr-2 min-w-0">
                <span className="text-bilingual-primary text-on-surface font-semibold">
                  {dict.settings.appLang}
                </span>
                <span className="text-caption text-on-surface-variant">
                  Language for speaking and display
                </span>
              </div>
              <select
                value={language}
                onChange={(e) => void setLanguage(e.target.value)}
                className="min-h-[48px] bg-surface-container-low border border-surface-dim px-3.5 py-2 rounded-full text-label-md text-primary font-bold shrink-0"
              >
                {LANGUAGE_OPTIONS.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.englishName}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-2">
              <div className="flex justify-between items-center">
                <span className="text-bilingual-primary text-on-surface font-semibold">
                  Voice Read-back Speed
                </span>
                <span className="text-caption text-primary font-bold">{voiceSpeed}x</span>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-1">
                {[
                  { id: "0.85" as const, label: "Slow" },
                  { id: "1.0" as const, label: "Normal" },
                  { id: "1.2" as const, label: "Fast" },
                ].map((sp) => (
                  <button
                    key={sp.id}
                    type="button"
                    onClick={() => setVoiceSpeed(sp.id)}
                    className={`min-h-[48px] rounded-full text-caption font-bold flex items-center justify-center ${
                      voiceSpeed === sp.id
                        ? "bg-primary text-on-primary shadow-sm"
                        : "bg-surface-container-low border border-surface-dim text-on-surface-variant"
                    }`}
                  >
                    {sp.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <div className="flex flex-col pr-3">
                <span className="text-bilingual-primary text-on-surface font-semibold">
                  Voice Read-back
                </span>
                <span className="text-caption text-on-surface-variant">
                  Read entry details aloud before saving
                </span>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={readbackOn}
                onClick={() => {
                  setReadbackOn((v) => !v);
                  speakSampleVoice();
                }}
                className={`w-14 h-9 rounded-full p-1 transition-colors flex items-center shrink-0 ${
                  readbackOn ? "bg-primary" : "bg-surface-dim"
                }`}
              >
                <div
                  className={`w-7 h-7 rounded-full bg-on-primary transition-transform shadow-sm flex items-center justify-center ${
                    readbackOn ? "translate-x-5" : "translate-x-0"
                  }`}
                >
                  <span className="material-symbols-outlined text-[15px] text-primary">
                    volume_up
                  </span>
                </div>
              </button>
            </div>
          </div>
        </section>

        {/* Group 3: Shop Rules & Mode Switcher */}
        <section>
          <div className="flex items-center gap-2 mb-2 px-1">
            <span className="material-symbols-outlined text-primary text-[20px]">gavel</span>
            <h2 className="text-label-md font-bold text-on-surface uppercase tracking-wider">
              Shop Rules &amp; Role
            </h2>
          </div>
          <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] p-5 shadow-[0_4px_18px_rgba(37,49,133,0.06)] flex flex-col gap-4">
            <div className="flex flex-col gap-1.5 p-3.5 bg-surface-container-low border border-surface-dim rounded-2xl">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-full bg-marigold-soft flex items-center justify-center text-marigold-deep">
                    <span className="material-symbols-outlined text-[18px]">verified_user</span>
                  </div>
                  <span className="text-bilingual-primary text-on-surface font-semibold">
                    Owner Approval Limit
                  </span>
                </div>
                <span className="text-headline-md font-bold text-primary">₹5,000</span>
              </div>
              <p className="text-caption text-on-surface-variant mt-1">
                Credit above a customer&apos;s limit always needs owner approval first.
              </p>
            </div>

            {shop?.shop_id === "shop_sri_lakshmi" && (
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => {
                    setToken("mock:user_staff_raju");
                    void refreshDashboard("mock:user_staff_raju");
                    navigate("/staff");
                  }}
                  className={`min-h-[48px] rounded-full text-caption font-bold border ${
                    user?.role === "staff"
                      ? "bg-primary text-on-primary border-primary shadow-sm"
                      : "bg-surface-container-low text-on-surface border-surface-dim"
                  }`}
                >
                  Staff (Raju)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setToken("mock:user_owner_suresh");
                    void refreshDashboard("mock:user_owner_suresh");
                    navigate("/owner");
                  }}
                  className={`min-h-[48px] rounded-full text-caption font-bold border ${
                    user?.role === "owner"
                      ? "bg-primary text-on-primary border-primary shadow-sm"
                      : "bg-surface-container-low text-on-surface border-surface-dim"
                  }`}
                >
                  Owner (Suresh)
                </button>
              </div>
            )}
          </div>
        </section>

        {/* Group 4: Support & Demo Tools */}
        <section>
          <div className="flex items-center gap-2 mb-2 px-1">
            <span className="material-symbols-outlined text-primary text-[20px]">build</span>
            <h2 className="text-label-md font-bold text-on-surface uppercase tracking-wider">
              Tools &amp; Help
            </h2>
          </div>
          <div className="bg-surface-container-lowest border border-surface-dim rounded-[20px] px-4 py-1 shadow-[0_4px_18px_rgba(37,49,133,0.06)] divide-y divide-surface-dim">
            <button
              type="button"
              onClick={() => setDevModeOpen(!devModeOpen)}
              className="w-full min-h-[48px] flex items-center justify-between py-2 text-left"
            >
              <span className="text-label-md text-on-surface">{dict.settings.devLatency}</span>
              <span className="text-caption font-bold text-primary">
                {devModeOpen ? "ON" : "OFF"}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setDemoModeOpen(!demoModeOpen)}
              className="w-full min-h-[48px] flex items-center justify-between py-2 text-left"
            >
              <span className="text-label-md text-on-surface">{dict.settings.demoMode}</span>
              <span className="text-caption font-bold text-primary">OPEN</span>
            </button>
          </div>
        </section>

        <div className="text-center text-caption text-on-surface-variant">
          {APP_NAME} — {TAGLINE}
        </div>

        <button
          type="button"
          onClick={() => {
            setToken("");
            navigate("/login");
          }}
          className="w-full min-h-[52px] rounded-full bg-coral-soft border border-coral-border text-coral-deep text-label-md font-bold flex items-center justify-center gap-2"
        >
          <span className="material-symbols-outlined text-[18px]">logout</span>
          <span>{dict.settings.logout}</span>
        </button>
      </div>
    </AppShell>
  );
};
