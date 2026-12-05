import React from "react";

/** Warm, original shopkeeper ledger illustration for empty entry states. */
export const EmptyCounterIllustration: React.FC = () => (
  <svg
    aria-hidden="true"
    viewBox="0 0 180 120"
    className="w-40 h-28 mx-auto"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <ellipse cx="90" cy="108" rx="64" ry="8" fill="#EFE4CE" />
    {/* Open ledger book */}
    <rect x="42" y="26" width="96" height="72" rx="14" fill="#FFFFFF" stroke="#E6DDD0" strokeWidth="2.5" />
    <rect x="42" y="26" width="14" height="72" rx="7" fill="#253185" />
    <line x1="68" y1="45" x2="122" y2="45" stroke="#E9ECF9" strokeWidth="5" strokeLinecap="round" />
    <line x1="68" y1="59" x2="114" y2="59" stroke="#FEF3C7" strokeWidth="5" strokeLinecap="round" />
    <line x1="68" y1="73" x2="104" y2="73" stroke="#DCFCE7" strokeWidth="5" strokeLinecap="round" />
    {/* Friendly floating mic badge */}
    <circle cx="136" cy="34" r="18" fill="#F59E0B" stroke="#FFFFFF" strokeWidth="3" />
    <rect x="132" y="25" width="8" height="12" rx="4" fill="#FFFFFF" />
    <path d="M128 34a8 8 0 0 0 16 0" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" />
    <line x1="136" y1="42" x2="136" y2="45" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" />
  </svg>
);

/** Calm sunny check illustration when all approvals/alerts are cleared. */
export const AllClearIllustration: React.FC = () => (
  <svg
    aria-hidden="true"
    viewBox="0 0 140 100"
    className="w-32 h-24 mx-auto"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <circle cx="70" cy="48" r="34" fill="#DCFCE7" />
    <circle cx="70" cy="48" r="24" fill="#15803D" />
    <path
      d="M59 48.5L66.5 56L82 40.5"
      stroke="#FFFFFF"
      strokeWidth="4"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <circle cx="32" cy="28" r="5" fill="#F59E0B" />
    <circle cx="110" cy="32" r="4" fill="#253185" />
  </svg>
);
