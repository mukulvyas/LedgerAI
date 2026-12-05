# LedgerAI Design System

Extracted from the Google Stitch design system (**Physical Ledger & Vocal Assistant**) and aligned to LedgerAI's English-first, high-contrast, light-mode-only mobile PWA guidelines.

## 1. Visual Philosophy
- **Tactile Digital Ledger:** High-contrast light mode engineered for outdoor legibility at busy shop counters and wholesale mandis.
- **No Traditional SaaS Green for Success:** Deep Indigo (`#152270` / `#2e3a87`) with crisp checkmarks marks confirmed entries and settlements, echoing traditional stamp-ink blue on physical account books.
- **Warm Marigold (`#feb64e` / `#835400`)** highlights pending owner approvals, low inventory, and credit limit warnings.
- **Muted Brick / Crimson (`#7d1e16` / `#ba1a1a`)** is reserved for out-of-stock alerts, rejections, undo actions, and validation errors.
- **One-Handed Thumb Reach:** 24px (`1.5rem`) horizontal page margins, 44px–56px minimum touch targets, bottom-anchored mic and confirmation controls.

## 2. Color Tokens
| Token | Hex | Role |
|---|---|---|
| `primary` | `#152270` | Brand wordmark, primary ink headers, verified badges |
| `primary-container` | `#2e3a87` | Primary pill CTA buttons, 84px voice mic trigger, active bottom nav |
| `primary-fixed` | `#dfe0ff` | Soft tint pills, avatar circles, mic breathing ring |
| `secondary` | `#835400` | Pending approval text, warning icons |
| `secondary-container` | `#feb64e` | Left margin ledger accent stripe, status dots, over-limit badges |
| `secondary-fixed` | `#ffddb5` | Pending approval pill background |
| `tertiary-container` | `#7d1e16` | Undo button text, out-of-stock / rejection action |
| `error` | `#ba1a1a` | Validation errors & critical failures |
| `surface` / `background` | `#f8f9fd` | Base page canvas |
| `surface-container-lowest` | `#ffffff` | Elevated cards and bottom sheets |
| `surface-container-low` | `#f2f3f7` | Recessed summary boxes and input wells |
| `surface-container` | `#eceef2` | Secondary pills & icon button backgrounds |
| `surface-container-high` | `#e7e8ec` | Language chip & subtle dividers |
| `on-surface` | `#191c1f` | Primary high-contrast body & currency ink |
| `on-surface-variant` | `#454651` | Secondary labels & timestamps |
| `outline` | `#767682` | Eyebrow uppercase labels & captions |

## 3. Typography
Primary Latin font: **Plus Jakarta Sans** (weights 400, 500, 600, 700), paired with **Noto Sans** regional script fallbacks (`Devanagari`, `Tamil`, `Telugu`, `Kannada`, `Bengali`) when users switch UI or invoice languages.
- `display-currency`: 32px / 40px, 700, `-0.02em`
- `display-currency-mobile`: 28px / 36px, 700, `-0.02em`
- `headline-lg`: 24px / 32px, 700, `-0.01em`
- `headline-md`: 20px / 28px, 600
- `body-lg`: 18px / 26px, 500
- `body-md`: 16px / 24px, 400
- `bilingual-primary`: 16px / 22px, 600 (primary UI label)
- `label-md`: 14px / 20px, 600 (buttons & form labels)
- `caption`: 12px / 16px, 500
- `bilingual-sub`: 12px / 16px, 400 (supporting gloss / metadata)

Icons use **Material Symbols Outlined** (`20..48`, `wght 400`, `FILL 0/1`).

## 4. Layout, Radii, Elevation & Motion
- **Margins & Gutters:** `px-margin` (`1.5rem` / `24px`), `gap-gutter` (`1rem` / `16px`).
- **Radii:** `DEFAULT` (`0.25rem`), `lg` (`0.5rem`), `xl` (`0.75rem`), cards `18px–20px`, pills `9999px`.
- **Elevation:** Soft translucent header (`bg-surface/85 backdrop-blur-xl`), white cards with `shadow-sm`, floating mic with `shadow-xl`.
- **Motion:** Respects `prefers-reduced-motion`; includes mic breathing pulse, animated SVG checkmark stroke (`drawCheck`), live waveform bars, and 30-second circular SVG undo countdown ring.
