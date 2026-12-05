import React, { useEffect, useState } from "react";
import { formatRupees } from "../state/api";

/** Smooth subtle rupee count-up animation respecting prefers-reduced-motion. */
export const CountUpRupees: React.FC<{ paise: number; className?: string }> = ({
  paise,
  className,
}) => {
  const [displayPaise, setDisplayPaise] = useState(paise);

  useEffect(() => {
    const reduced =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced || paise === 0) {
      setDisplayPaise(paise);
      return;
    }

    let raf = 0;
    const start = performance.now();
    const duration = 420;
    const from = 0;
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayPaise(Math.round(from + (paise - from) * eased));
      if (progress < 1) {
        raf = requestAnimationFrame(step);
      }
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [paise]);

  return <span className={className}>{formatRupees(displayPaise)}</span>;
};
