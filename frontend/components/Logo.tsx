export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <circle cx="16" cy="16" r="6.5" fill="#f2b84b" />
      <ellipse cx="16" cy="16" rx="14" ry="5.5" fill="none" stroke="#7cc4ff" strokeWidth="1.8"
        transform="rotate(-28 16 16)" />
      <circle cx="27.2" cy="10" r="2.1" fill="#e8eefc" />
    </svg>
  );
}
