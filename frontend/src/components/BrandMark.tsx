import React from "react";
import { APP_NAME } from "../config/brand";

export const BrandHeroMark: React.FC = () => (
  <svg
    aria-label={APP_NAME}
    className="w-20 h-20 relative z-10 transition-transform duration-300 hover:scale-105"
    viewBox="0 0 80 80"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <rect x="10" y="10" width="60" height="60" rx="16" fill="#253185" />
    <rect x="10" y="10" width="8" height="60" rx="4" fill="#F59E0B" />
    <path d="M40 24a6 6 0 0 1 6 6v10a6 6 0 0 1-12 0V30a6 6 0 0 1 6-6Z" fill="#ffffff" />
    <path d="M29 39a11 11 0 0 0 22 0" stroke="#ffffff" strokeWidth="3" strokeLinecap="round" />
    <path d="M40 50v7m-6 0h12" stroke="#ffffff" strokeWidth="3" strokeLinecap="round" />
  </svg>
);

export const BrandWordmark: React.FC = () => (
  <svg
    aria-label={APP_NAME}
    className="h-7 sm:h-8 w-auto"
    viewBox="0 0 132 32"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
  >
    <rect x="0" y="2" width="28" height="28" rx="8" fill="#253185" />
    <rect x="0" y="2" width="4.5" height="28" rx="2.25" fill="#F59E0B" />
    <path d="M15 8.5a3 3 0 0 1 3 3v4.5a3 3 0 0 1-6 0v-4.5a3 3 0 0 1 3-3Z" fill="#ffffff" />
    <path d="M9.5 16a5.5 5.5 0 0 0 11 0" stroke="#ffffff" strokeWidth="1.8" strokeLinecap="round" />
    <path d="M15 21.5v3m-3 0h6" stroke="#ffffff" strokeWidth="1.8" strokeLinecap="round" />
    <text
      x="36"
      y="22"
      fill="#253185"
      fontFamily="Plus Jakarta Sans, sans-serif"
      fontSize="18"
      fontWeight="700"
      letterSpacing="-0.02em"
    >
      {APP_NAME}
    </text>
  </svg>
);
