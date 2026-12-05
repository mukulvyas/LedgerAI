/**
 * LedgerAI Friendly Design Tokens
 * Warm cream canvas, deep indigo primary, marigold accent,
 * green for money received, soft coral for dues and alerts.
 */
export const TOKENS = {
  colors: {
    cream: "#FDF8EE",
    creamTint: "#FBF4E4",
    creamCard: "#FFFFFF",
    borderWarm: "#E6DDD0",
    indigo: "#253185",
    indigoDark: "#1A2364",
    indigoSoft: "#E9ECF9",
    indigoBorder: "#C2CBEE",
    marigold: "#F59E0B",
    marigoldDeep: "#B45309",
    marigoldSoft: "#FEF3C7",
    marigoldBorder: "#FCD34D",
    green: "#15803D",
    greenSoft: "#DCFCE7",
    greenBorder: "#86EFAC",
    coral: "#E11D48",
    coralDeep: "#BE123C",
    coralSoft: "#FFE4E6",
    coralBorder: "#FDA4AF",
    ink: "#1E1B18",
    inkMuted: "#645C52",
  },
  spacing: {
    xs: "0.25rem", // 4px
    sm: "0.5rem", // 8px
    md: "1rem", // 16px
    lg: "1.25rem", // 20px
    xl: "1.75rem", // 28px
  },
  radius: {
    md: "0.75rem", // 12px
    lg: "1rem", // 16px
    card: "1.25rem", // 20px
    sheet: "1.75rem", // 28px
    pill: "9999px",
  },
  touchTargetMin: "48px",
  shadows: {
    card: "0 4px 18px rgba(37, 49, 133, 0.06)",
    floatingMic: "0 10px 24px rgba(37, 49, 133, 0.32)",
    sheet: "0 -8px 32px rgba(30, 27, 24, 0.14)",
  },
  motion: {
    pressScale: 0.97,
    transitionFast: "150ms cubic-bezier(0.22, 1, 0.36, 1)",
  },
} as const;
