import { useId } from "react";

/** Znak ScienceNet: planeta na nachylonej orbicie z satelitą — minimalistyczny motyw eksploracji. */
export function LogoMark({ size = 30 }: { size?: number }) {
  const gid = useId().replace(/:/g, "");
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false" className="logo-mark">
      <defs>
        <linearGradient id={`${gid}-orbit`} x1="2" y1="26" x2="30" y2="6" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#6366F1" />
          <stop offset="1" stopColor="#22D3EE" />
        </linearGradient>
        <radialGradient id={`${gid}-planet`} cx="0.35" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#F8FAFC" />
          <stop offset="0.55" stopColor="#94A3B8" />
          <stop offset="1" stopColor="#334155" />
        </radialGradient>
      </defs>
      <circle cx="16" cy="16" r="6" fill={`url(#${gid}-planet)`} />
      <ellipse cx="16" cy="16" rx="13.5" ry="5" fill="none" stroke={`url(#${gid}-orbit)`} strokeWidth="1.6"
        transform="rotate(-24 16 16)" />
      <circle cx="27.6" cy="10.6" r="1.9" fill="#22D3EE" />
    </svg>
  );
}
