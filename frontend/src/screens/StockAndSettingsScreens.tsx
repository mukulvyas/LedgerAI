import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AppShell } from "../components/AppShell";
import { APP_NAME, TAGLINE } from "../config/brand";
import { LANGUAGE_OPTIONS } from "../i18n";
import { ItemRecord, apiFetch, formatRupees } from "../state/api";
import { useApp } from "../state/AppContext";

/**
 * Stitch Screen 11: Stock (/stock)
 * Matches Stitch layout: pill search bar with Barcode + circular mic button,
 * 3 compact Stock Overview KPI tiles, warm peach Reorder Alert banner with Draft PO CTA,
 * clean Stock List cards with category icon, Status pill, remaining qty, and single clean contextual action,
 * plus bottom Add New Item + Voice Update buttons. Uses Warm Parchment + Deep Indigo + Terracotta tokens.
 */
export const StockScreen: React.FC = () => {
  const { dict, token, items, refreshDashboard, startVoiceSession } = useApp();
  const navigate = useNavigate();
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
  const filtered = items.filter((i) =>
    !query.trim()
      ? true
      : i.name.toLowerCase().includes(query.toLowerCase()) ||
        i.sku.toLowerCase().includes(query.toLowerCase())
  );

  const handleDraftPo = async (sku: string, qty: string) => {
    const res = await apiFetch<{ message_text: string }>("/api/purchase-orders", token, {
      method: "POST",
      body: JSON.stringify({ sku, qty: Number(qty) || 25 }),
    });
    setPoMessage(`${res.message_text} (Added to Owner Stock Approvals)`);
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
        {/* 1. Header & Search Bar (Stitch 11) */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-headline-lg text-primary tracking-tight">{dict.stock.title}</h1>
            <p className="text-caption text-on-surface-variant">{dict.stock.subtitle}</p>
          </div>
          <div className="w-10 h-10 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm">
            <span className="material-symbols-outlined text-[20px]">warehouse</span>
          </div>
        </div>

        <div className="flex items-center bg-surface-container-lowest border border-surface-dim rounded-xl shadow-sm px-3.5 py-2 gap-2">
          <span className="material-symbols-outlined text-outline text-[22px]">search</span>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={dict.stock.searchPlaceholder}
            className="bg-transparent flex-1 text-body-md text-on-surface placeholder:text-outline focus:outline-none min-w-0"
          />
          <button
            type="button"
            onClick={() => setQuery(query ? "" : "OIL")}
            aria-label="Scan barcode"
            className="w-9 h-9 rounded-full bg-surface-container-low flex items-center justify-center text-on-surface-variant"
          >
            <span className="material-symbols-outlined text-[20px]">barcode_scanner</span>
          </button>
          <button
            type="button"
            onClick={() => {
              void startVoiceSession();
              navigate("/listen");
            }}
            aria-label="Voice search stock"
            className="w-9 h-9 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm"
          >
            <span className="material-symbols-outlined text-[20px]">mic</span>
          </button>
        </div>

        {/* 2. Stock Overview Pill Summary */}
        <div className="grid grid-cols-3 gap-2">
          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3.5 shadow-sm flex flex-col justify-between">
            <span className="text-caption text-on-surface-variant">{dict.stock.totalItems}</span>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-headline-md text-primary font-bold">{items.length}</span>
              <span className="text-caption text-on-surface-variant">SKUs</span>
            </div>
            <span className="text-[11px] text-outline mt-1">All active</span>
          </div>

          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3.5 shadow-sm flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <span className="text-caption text-on-surface-variant">{dict.stock.lowStock}</span>
              <span className="w-2.5 h-2.5 rounded-full bg-secondary" />
            </div>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-headline-md text-secondary font-bold">{lowItems.length}</span>
              <span className="text-caption text-secondary">items</span>
            </div>
            <span className="text-[11px] text-secondary font-medium mt-1">Reorder soon</span>
          </div>

          <div className="bg-surface-container-low border border-surface-dim rounded-xl p-3.5 shadow-sm flex flex-col justify-between">
            <div className="flex items-center justify-between">
              <span className="text-caption text-on-surface-variant">{dict.stock.outOfStock}</span>
              <span className="w-2.5 h-2.5 rounded-full bg-tertiary" />
            </div>
            <div className="flex items-baseline gap-1 mt-1">
              <span className="text-headline-md text-tertiary font-bold">{outItems.length}</span>
              <span className="text-caption text-tertiary">item</span>
            </div>
            <span className="text-[11px] text-tertiary font-medium mt-1">Restock now</span>
          </div>
        </div>

        {/* 3. Reorder Draft Urgent Action Banner (Warm Terracotta/Peach) */}
        {lowItems.length > 0 && (
          <div className="bg-secondary-fixed border border-secondary/20 rounded-xl p-4 shadow-sm flex flex-col gap-3">
            <div className="flex items-start gap-3">
              <div className="w-11 h-11 rounded-full bg-surface-container-lowest text-secondary flex items-center justify-center shrink-0 shadow-sm">
                <span className="material-symbols-outlined text-[24px]">inventory_2</span>
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="text-label-md text-on-secondary-fixed font-bold">
                    {dict.stock.reorderAlert}
                  </span>
                  <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-surface-container-lowest text-secondary">
                    WhatsApp
                  </span>
                </div>
                <p className="text-body-md text-on-secondary-fixed mt-1 leading-snug">
                  {lowItems[0].name} is below threshold ({lowItems[0].stock_qty}{" "}
                  {lowItems[0].unit} left). Draft a supplier purchase order?
                </p>
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => void handleDraftPo(lowItems[0].sku, lowItems[0].reorder_qty)}
                className="px-4 py-2.5 rounded-full bg-primary text-on-primary text-label-md flex items-center gap-2 shadow-md"
              >
                <span className="material-symbols-outlined text-[18px]">send</span>
                <span>{dict.stock.draftPo}</span>
              </button>
            </div>
          </div>
        )}

        {poMessage && (
          <div className="p-3 rounded-xl bg-primary-fixed border border-primary-fixed-dim text-primary text-caption font-semibold">
            {poMessage}
          </div>
        )}

        {/* Inline Edit Modal Card */}
        {editingItem && (
          <form
            onSubmit={(e) => void handleSaveEdit(e)}
            className="p-4 rounded-xl bg-surface-container-lowest border border-primary shadow-md space-y-3"
          >
            <div className="flex items-center justify-between">
              <h2 className="text-label-md font-bold text-primary">
                Update Stock: {editingItem.name}
              </h2>
              <button
                type="button"
                onClick={() => setEditingItem(null)}
                className="text-caption font-semibold text-on-surface-variant"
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
                className="flex-1 h-11 px-3 rounded-xl bg-surface border border-surface-dim text-body-md font-bold"
              />
              <button
                type="submit"
                className="px-5 h-11 rounded-xl bg-primary text-on-primary text-caption font-bold"
              >
                Save Qty
              </button>
            </div>
          </form>
        )}

        {/* 4. Stock Items List (Stitch 11 Clean Card Style) */}
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between px-1">
            <span className="text-headline-md text-primary">Stock List</span>
            <div className="flex items-center gap-1 text-on-surface-variant text-caption">
              <span className="material-symbols-outlined text-[16px]">sort</span>
              <span>Recent first</span>
            </div>
          </div>

          {filtered.map((item) => {
            const isOut = Number(item.stock_qty) <= 0;
            const isLow = Number(item.stock_qty) <= Number(item.reorder_level);
            return (
              <div
                key={item.sku}
                className="bg-surface-container-low border border-surface-dim rounded-xl p-4 shadow-sm flex flex-col gap-2.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-3 min-w-0">
                    <div
                      className={`w-12 h-12 rounded-xl flex items-center justify-center shrink-0 ${
                        isOut || isLow
                          ? "bg-secondary-fixed text-secondary"
                          : "bg-primary-fixed text-primary"
                      }`}
                    >
                      <span className="material-symbols-outlined text-[24px]">
                        {pickCategoryIcon(item.name)}
                      </span>
                    </div>
                    <div className="flex flex-col min-w-0">
                      <h2 className="text-bilingual-primary text-on-surface truncate">
                        {item.name}
                      </h2>
                      <span className="text-caption text-on-surface-variant mt-0.5">
                        Warehouse #1 • Per {item.unit}
                      </span>
                    </div>
                  </div>
                  <span
                    className={`px-2.5 py-1 rounded-full text-caption font-semibold shrink-0 ${
                      isOut || isLow
                        ? "bg-secondary-fixed text-on-secondary-fixed"
                        : "bg-primary-fixed text-primary"
                    }`}
                  >
                    {isOut ? "Out of Stock" : isLow ? dict.stock.lowStock : "In Stock"}
                  </span>
                </div>

                <div className="flex items-baseline justify-between pt-1">
                  <div className="flex flex-col">
                    <span
                      className={`text-headline-md font-bold ${
                        isOut || isLow ? "text-secondary" : "text-primary"
                      }`}
                    >
                      {item.stock_qty} {item.unit} remaining
                    </span>
                    <span className="text-bilingual-sub text-on-surface-variant">
                      Rate: {formatRupees(item.price_paise)}/{item.unit} • Reorder at{" "}
                      {item.reorder_level} {item.unit}
                    </span>
                  </div>

                  {isOut ? (
                    <a
                      href="tel:+919880011223"
                      className="px-3 py-1.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-label-md flex items-center gap-1 shadow-sm"
                    >
                      <span className="material-symbols-outlined text-[16px]">call</span>
                      <span>Supplier</span>
                    </a>
                  ) : isLow ? (
                    <button
                      type="button"
                      onClick={() => void handleDraftPo(item.sku, item.reorder_qty)}
                      className="px-3 py-1.5 rounded-full bg-secondary-fixed text-on-secondary-fixed text-label-md flex items-center gap-1 shadow-sm"
                    >
                      <span className="material-symbols-outlined text-[16px]">
                        add_shopping_cart
                      </span>
                      <span>Draft PO</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      aria-label={`Edit ${item.name} stock`}
                      onClick={() => {
                        setEditingItem(item);
                        setEditQty(String(item.stock_qty));
                      }}
                      className="w-8 h-8 rounded-full bg-surface-container-lowest border border-surface-dim flex items-center justify-center text-primary"
                    >
                      <span className="material-symbols-outlined text-[18px]">edit</span>
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* 5. Add New Item Form or Bottom Sticky Actions */}
        {addingItem ? (
          <form
            onSubmit={(e) => void handleAddItem(e)}
            className="p-4 rounded-xl bg-surface-container-lowest border border-surface-dim shadow-sm space-y-2.5"
          >
            <p className="text-label-md font-bold text-primary">Add New Inventory Item</p>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={newSku}
                onChange={(e) => setNewSku(e.target.value)}
                placeholder="SKU (e.g. DAL_TOOR)"
                className="h-10 px-3 rounded-lg bg-surface border border-surface-dim text-caption"
              />
              <input
                type="text"
                value={newUnit}
                onChange={(e) => setNewUnit(e.target.value)}
                placeholder="Unit (kg / litre)"
                className="h-10 px-3 rounded-lg bg-surface border border-surface-dim text-caption"
              />
            </div>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Item name"
              className="w-full h-10 px-3 rounded-lg bg-surface border border-surface-dim text-caption"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                value={newPriceRupees}
                onChange={(e) => setNewPriceRupees(e.target.value)}
                placeholder="Price ₹"
                className="h-10 px-3 rounded-lg bg-surface border border-surface-dim text-caption"
              />
              <input
                type="number"
                value={newQty}
                onChange={(e) => setNewQty(e.target.value)}
                placeholder="Initial Stock Qty"
                className="h-10 px-3 rounded-lg bg-surface border border-surface-dim text-caption"
              />
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                className="flex-1 h-10 rounded-xl bg-primary text-on-primary text-caption font-bold"
              >
                Save Item
              </button>
              <button
                type="button"
                onClick={() => setAddingItem(false)}
                className="px-4 h-10 rounded-xl bg-surface-container-low border border-surface-dim text-caption font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="w-full flex items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => setAddingItem(true)}
              className="flex-1 min-h-[54px] rounded-full bg-primary text-on-primary text-label-md flex items-center justify-center gap-2 shadow-lg"
            >
              <span className="material-symbols-outlined text-[20px]">add</span>
              <span>Add New Item</span>
            </button>
            <button
              type="button"
              onClick={() => {
                void startVoiceSession();
                navigate("/listen");
              }}
              className="h-[54px] px-5 rounded-full bg-primary-fixed text-primary text-label-md flex items-center justify-center gap-2 shadow-md"
            >
              <span className="material-symbols-outlined text-[22px]">mic</span>
              <span className="whitespace-nowrap">Voice Update</span>
            </button>
          </div>
        )}
      </div>
    </AppShell>
  );
};

/**
 * Stitch Screen 12: More & Settings (/more)
 * Clean rounded-[20px] Stitch blocks with Warm Parchment + Indigo tokens.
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
            <h1 className="text-headline-lg text-primary tracking-tight">{dict.settings.title}</h1>
            <p className="text-caption text-on-surface-variant">{dict.settings.subtitle}</p>
          </div>
          <div className="w-10 h-10 rounded-full bg-primary-fixed flex items-center justify-center text-primary shadow-sm">
            <span className="material-symbols-outlined text-[20px]">tune</span>
          </div>
        </div>

        {/* Block 1: Merchant Profile Card */}
        <section className="bg-surface-container-low border border-surface-dim rounded-[20px] p-5 shadow-sm flex flex-col gap-4">
          <div className="flex items-start gap-3.5">
            <div className="relative shrink-0">
              <div className="w-16 h-16 rounded-full bg-primary text-on-primary text-headline-lg font-bold flex items-center justify-center">
                {(user?.name || "S").slice(0, 1).toUpperCase()}
              </div>
              <div className="absolute -bottom-1 -right-1 bg-secondary-container text-on-secondary-container w-6 h-6 rounded-full flex items-center justify-center shadow-sm">
                <span className="material-symbols-outlined material-symbols-filled text-[14px]">
                  verified
                </span>
              </div>
            </div>
            <div className="flex flex-col min-w-0 flex-1">
              <div className="flex items-center justify-between gap-1">
                <span className="text-headline-md text-on-surface font-bold truncate">
                  {user?.name || "Suresh"}
                </span>
                <span className="bg-primary-fixed text-on-primary-fixed text-caption px-2.5 py-0.5 rounded-full uppercase">
                  {user?.role || "staff"}
                </span>
              </div>
              <p className="text-body-md text-on-surface-variant truncate mt-0.5 font-medium">
                {shop?.name || "Sri Lakshmi Traders"}
              </p>
              <div className="flex items-center gap-1.5 mt-1 text-on-surface-variant">
                <span className="material-symbols-outlined text-[16px] text-primary">call</span>
                <span className="text-label-md tracking-tight">
                  {shop?.owner_phone || "+91 98765 43210"}
                </span>
              </div>
            </div>
          </div>

          {editingShop ? (
            <form onSubmit={(e) => void handleSaveShop(e)} className="space-y-2 pt-2 border-t border-surface-dim">
              <input
                type="text"
                value={shopName}
                onChange={(e) => setShopName(e.target.value)}
                className="w-full h-10 px-3 rounded-xl bg-surface-container-lowest border border-surface-dim text-caption font-semibold"
              />
              <input
                type="text"
                value={shopAddress}
                onChange={(e) => setShopAddress(e.target.value)}
                className="w-full h-10 px-3 rounded-xl bg-surface-container-lowest border border-surface-dim text-caption"
              />
              <div className="flex gap-2">
                <button
                  type="submit"
                  className="flex-1 h-9 rounded-full bg-primary text-on-primary text-caption font-bold"
                >
                  Save Profile
                </button>
                <button
                  type="button"
                  onClick={() => setEditingShop(false)}
                  className="px-4 h-9 rounded-full bg-surface text-caption font-bold"
                >
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <button
              type="button"
              onClick={() => setEditingShop(true)}
              className="w-full min-h-[48px] bg-surface-container-lowest border border-surface-dim rounded-full px-4 flex items-center justify-between"
            >
              <div className="flex items-center gap-2.5 text-primary">
                <span className="material-symbols-outlined text-[20px]">storefront</span>
                <span className="text-label-md">Edit Shop Profile</span>
              </div>
              <span className="material-symbols-outlined text-primary text-[20px]">chevron_right</span>
            </button>
          )}
          {saveNote && <p className="text-caption font-bold text-primary">{saveNote}</p>}
        </section>

        {/* Block 2: Voice & Language */}
        <section>
          <div className="flex items-center gap-2 mb-2.5 px-1">
            <span className="material-symbols-outlined text-primary text-[20px]">
              record_voice_over
            </span>
            <h2 className="text-bilingual-primary text-on-surface">Voice &amp; Language</h2>
          </div>
          <div className="bg-surface-container-low border border-surface-dim rounded-[20px] p-5 shadow-sm flex flex-col gap-5">
            <div className="flex items-center justify-between">
              <div className="flex flex-col pr-2">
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
                className="bg-surface-container-lowest border border-surface-dim px-3.5 py-2 rounded-full text-label-md text-primary font-semibold"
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
                <span className="text-caption text-primary font-medium">{voiceSpeed}x</span>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-1">
                {[
                  { id: "0.85" as const, label: "Slow" },
                  { id: "1.0" as const, label: "Normal (1.0x)" },
                  { id: "1.2" as const, label: "Fast (1.2x)" },
                ].map((sp) => (
                  <button
                    key={sp.id}
                    type="button"
                    onClick={() => setVoiceSpeed(sp.id)}
                    className={`min-h-[42px] rounded-full text-caption font-semibold flex items-center justify-center ${
                      voiceSpeed === sp.id
                        ? "bg-primary text-on-primary shadow-sm"
                        : "bg-surface-container-lowest border border-surface-dim text-on-surface-variant"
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
                className={`w-14 h-8 rounded-full p-1 transition-colors flex items-center shrink-0 ${
                  readbackOn ? "bg-primary" : "bg-surface-dim"
                }`}
              >
                <div
                  className={`w-6 h-6 rounded-full bg-on-primary transition-transform shadow-sm flex items-center justify-center ${
                    readbackOn ? "translate-x-6" : "translate-x-0"
                  }`}
                >
                  <span className="material-symbols-outlined text-[14px] text-primary">volume_up</span>
                </div>
              </button>
            </div>
          </div>
        </section>

        {/* Block 3: Shop Rules & Role Switcher */}
        <section>
          <div className="flex items-center gap-2 mb-2.5 px-1">
            <span className="material-symbols-outlined text-primary text-[20px]">gavel</span>
            <h2 className="text-bilingual-primary text-on-surface">Shop Rules</h2>
          </div>
          <div className="bg-surface-container-low border border-surface-dim rounded-[20px] p-5 shadow-sm flex flex-col gap-4">
            <div className="flex flex-col gap-1.5 p-3.5 bg-surface-container-lowest border border-surface-dim rounded-xl">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <div className="w-8 h-8 rounded-full bg-secondary-fixed flex items-center justify-center text-on-secondary-fixed">
                    <span className="material-symbols-outlined text-[18px]">verified_user</span>
                  </div>
                  <span className="text-bilingual-primary text-on-surface font-semibold">
                    Credit Limit Approval
                  </span>
                </div>
                <span className="text-headline-md font-bold text-primary">₹5,000</span>
              </div>
              <p className="text-caption text-on-surface-variant mt-1">
                Entries above this limit strictly require owner approval before saving.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  setToken("mock:user_staff_raju");
                  void refreshDashboard();
                  navigate("/staff");
                }}
                className={`h-10 rounded-full text-caption font-bold border ${
                  user?.role === "staff"
                    ? "bg-primary text-on-primary border-primary"
                    : "bg-surface-container-lowest text-on-surface border-surface-dim"
                }`}
              >
                Staff (Raju)
              </button>
              <button
                type="button"
                onClick={() => {
                  setToken("mock:user_owner_suresh");
                  void refreshDashboard();
                  navigate("/owner");
                }}
                className={`h-10 rounded-full text-caption font-bold border ${
                  user?.role === "owner"
                    ? "bg-secondary text-on-secondary border-secondary"
                    : "bg-surface-container-lowest text-on-surface border-surface-dim"
                }`}
              >
                Owner (Suresh)
              </button>
            </div>
          </div>
        </section>

        {/* Block 4: Security & Help */}
        <div className="bg-surface-container-low border border-surface-dim rounded-[20px] p-4 shadow-sm space-y-2">
          <button
            type="button"
            onClick={() => setDevModeOpen(!devModeOpen)}
            className="w-full flex items-center justify-between py-2 text-left"
          >
            <span className="text-label-md text-on-surface">{dict.settings.devLatency}</span>
            <span className="text-caption font-semibold text-primary">
              {devModeOpen ? "ON" : "OFF"}
            </span>
          </button>
          <button
            type="button"
            onClick={() => setDemoModeOpen(!demoModeOpen)}
            className="w-full flex items-center justify-between py-2 text-left border-t border-surface-dim"
          >
            <span className="text-label-md text-on-surface">{dict.settings.demoMode}</span>
            <span className="text-caption font-semibold text-primary">
              {demoModeOpen ? "OPEN" : "OPEN"}
            </span>
          </button>
        </div>

        <div className="text-center text-caption text-on-surface-variant">
          {APP_NAME} — {TAGLINE}
        </div>

        <button
          type="button"
          onClick={() => navigate("/login")}
          className="w-full h-12 rounded-full bg-secondary-fixed text-on-secondary-fixed text-label-md font-bold flex items-center justify-center gap-2"
        >
          <span className="material-symbols-outlined text-[18px]">logout</span>
          <span>{dict.settings.logout}</span>
        </button>
      </div>
    </AppShell>
  );
};
