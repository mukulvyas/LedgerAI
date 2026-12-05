# Changes from Original Google Stitch Screens

All untouched originals from the Google Stitch project (referenced in `design/SCREEN_INDEX.md`) are preserved in `design/stitch_raw/`.  
Working copies in `design/stitch/` (and all generated frontend/backend code) apply the following brand and language updates while keeping the layout, color palette, typography scale, spacing, radii, and animations intact.

## 1. Brand & Identity Renames (Applied Everywhere)
- **Product Name:** Legacy Stitch product name (including hyphenated, spaced, uppercase, and Devanagari variants) → **`LedgerAI`**
- **Tagline:** Legacy Hindi tagline (`Bolo, likh jayega` / `(Speak, it gets written)`) → **`Speak. It's recorded.`**
- **Logo / Emblem Image:** Removed the external `<img>` emblem carrying the old brand name and replaced it with a crisp inline `<svg>` wordmark/emblem in primary Deep Indigo (`#152270`) with Marigold ledger spine accent (`#feb64e`).
- **Document UID Prefixes:** `BB-STMT-*`, `BB-2023-*` → `LA-STMT-*`, `LA-2023-*`
- **HTML `<title>`:** Added `<title>LedgerAI — <Screen Title></title>` to every working HTML file.

## 2. English-First UI Text Conversions
All primary labels, headings, CTAs, status pills, aria-labels, placeholders, and inline script messages were converted to simple everyday English, following the project language policy:

| Original Stitch Text | LedgerAI English-First UI Text |
|---|---|
| `Dabaiye aur boliye (Tap and speak)` | `Tap and speak` |
| `Namaste, Suresh ji` | `Hello, Suresh` |
| `Ghar / Home`, `Khata / Ledger`, `Maal / Stock`, `Aur / More` | `Home`, `Ledger`, `Stock`, `More` |
| `Udhaar (Credit)` / `Udhaar baaki` | `Credit` / `Credit due` |
| `Haan, likh do (Save to Khata)` | `Yes, save it` |
| `Sudhaar karo (Edit / Adjust)` / `Badle (Change)` | `Change` |
| `Sunna dobara` | `Hear again` |
| `Roko aur Likhein (Done)` | `Stop and Review` |
| `Wapas Lo` | `Undo` |
| `Awaaz saaf nahi aayi? Dobara bolein ya tap karein.` | `I couldn't hear that clearly. Could you say it again?` |
| `Khata Limit ₹15,000 paar ho rahi hai` / `Credit Limit Paar Ho Rahi Hai` | `Credit limit exceeded. Owner approval needed.` |
| `Entry ho gayi!` | `Entry saved` |
| `Kya Kya Hua` | `What happened` |
| `Sun rahe hain...` | `Listening...` |
| `Malik Ki Manzoori` / `Manzoori Chahiye` | `Owner Approval` / `Approval Needed` |
| `Udhaar Manzoor Karein` / `Manzoor Mat Karo` | `Approve Entry` / `Reject Entry` |
| `Aaj ka udhaar` / `Kam stock` / `Approval baaki` | `Credit entries` / `Low stock` / `Needs approval` |
| `Aaj ki entries (Recent)` / `Sab dekho` | `Today's entries` / `See all` |
| `+ Jama Karein` | `+ Payment In` / `Record Payment` |
| `Bhugtan Rasid` / `Parcha Preview` | `Payment Receipt` / `Receipt Print Preview` |
| `WhatsApp par Khata Bhejein` / `WhatsApp par Turant Bhejein` | `Send Statement on WhatsApp` / `Send on WhatsApp` |

## 3. Language Setup & Demo Alignment
- **Screen 02 (`02-language-setup`):** Reordered the 8-language grid so **English** appears first and is pre-selected as `Default` (Hindi remains selectable in slot 2 alongside Hinglish, Tamil, Telugu, Kannada, Marathi, and Bengali).
- **Primary Demo Data:** Updated example voice prompt and confirmation/approval/timeline sample copy to reflect the primary English demo flow (`Sri Lakshmi Traders`, Ramesh Naidu, 10 kg Sona Masoori rice + sunflower oil, credit limit check, owner approval).
