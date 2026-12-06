export interface ApiUser {
  user_id: string;
  name: string;
  role: "owner" | "staff";
  language: string;
  shop_id: string;
  phone?: string;
  email?: string;
  is_active?: boolean;
}

export interface ApiShop {
  shop_id: string;
  name: string;
  address: string;
  gstin: string;
  owner_phone: string;
  default_language: string;
  invite_code?: string;
}

export interface PartyRecord {
  party_id: string;
  name: string;
  phone: string;
  address: string;
  language: string;
  credit_limit_paise: number;
  outstanding_paise: number;
  on_time_score_pct: number;
  last_payment_paise: number;
}

export interface ItemRecord {
  sku: string;
  name: string;
  unit: string;
  price_paise: number;
  stock_qty: string;
  reorder_level: string;
  reorder_qty: string;
  gst_rate_bps: number;
  hsn: string;
}

export interface LedgerEntryRecord {
  entry_id: string;
  proposal_id?: string | null;
  party_id: string;
  party_name: string;
  txn_type: string;
  lines: Array<{
    sku: string;
    item_name: string;
    qty: string;
    unit: string;
    unit_price_paise: number;
    line_total_paise: number;
  }>;
  total_paise: number;
  balance_after_paise: number;
  reversal_of_entry_id?: string | null;
  reversed_by_entry_id?: string | null;
  approval_id?: string | null;
  created_by_user_id?: string;
  session_id: string;
  created_at: string;
}

export interface ApprovalItem {
  approval_id: string;
  proposal_id: string;
  party_id: string;
  party_name: string;
  amount_paise: number;
  over_limit_paise: number;
  reason: string;
  status: "pending" | "approved" | "rejected" | "expired";
  created_at: string;
  decision_note: string;
}

export interface PurchaseOrderItem {
  po_id: string;
  shop_id: string;
  sku: string;
  item_name: string;
  qty: string;
  unit: string;
  supplier_id: string;
  supplier_name: string;
  message_text: string;
  language: string;
  status: "draft_pending_owner_approval" | "approved" | "rejected";
  created_at: string;
}

export interface InvoiceRecordItem {
  invoice_id: string;
  entry_id: string;
  party_id: string;
  invoice_number: string;
  total_paise: number;
  pdf_path: string;
  whatsapp_status: string;
  language: string;
  created_at: string;
}

export interface SessionEventItem {
  event_id: string;
  session_id: string;
  step_type: string;
  title: string;
  detail: string;
  actor: string;
  human_approved: boolean;
  latency_ms?: number | null;
  created_at: string;
}

export const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function formatRupees(paise: number): string {
  const sign = paise < 0 ? "-" : "";
  const rupees = Math.round(Math.abs(paise) / 100);
  return `${sign}₹${rupees.toLocaleString("en-IN")}`;
}

export async function apiFetch<T>(
  path: string,
  token: string,
  options: RequestInit = {}
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...((options.headers as Record<string, string>) || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

export function buildWsUrl(token: string, language: string, sessionId?: string): string {
  const wsBase =
    import.meta.env.VITE_WS_BASE_URL ||
    `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;
  const params = new URLSearchParams({ token, language });
  if (sessionId) params.set("session_id", sessionId);
  return `${wsBase}/ws/voice?${params.toString()}`;
}

export async function downloadProtectedPdf(
  path: string,
  token: string,
  filename: string
): Promise<void> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    throw new Error(`Could not download PDF (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
