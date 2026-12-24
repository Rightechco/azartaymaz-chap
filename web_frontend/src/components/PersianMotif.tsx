"use client";

export function PersianBrandEmblem({ size = 34 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="lapisGrad" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop stopColor="#1d4ed8" />
          <stop offset="1" stopColor="#0d9488" />
        </linearGradient>
      </defs>
      {/* Subtle Persian Octagram (Shamseh 2026 Modern Geometry) */}
      <rect x="7" y="7" width="26" height="26" rx="7" fill="url(#lapisGrad)" />
      <rect
        x="11"
        y="11"
        width="18"
        height="18"
        rx="4"
        transform="rotate(45 20 20)"
        stroke="rgba(255,255,255,0.45)"
        strokeWidth="1.2"
      />
      {/* Packaging Roll & Web Core */}
      <circle cx="20" cy="20" r="6" fill="rgba(255,255,255,0.16)" stroke="#ffffff" strokeWidth="1.5" />
      <circle cx="20" cy="20" r="2.3" fill="#ffffff" />
      <path d="M26 20H32.5" stroke="#ffffff" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export function PersianCornerPattern() {
  return (
    <svg
      viewBox="0 0 220 220"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      style={{
        position: "absolute",
        insetBlockStart: -24,
        insetInlineEnd: -24,
        width: 190,
        height: 190,
        opacity: 0.09,
        pointerEvents: "none",
      }}
    >
      <circle cx="110" cy="110" r="95" stroke="#1d4ed8" strokeWidth="1.2" strokeDasharray="4 6" />
      <rect x="44" y="44" width="132" height="132" stroke="#0d9488" strokeWidth="1.2" />
      <rect
        x="44"
        y="44"
        width="132"
        height="132"
        transform="rotate(45 110 110)"
        stroke="#1d4ed8"
        strokeWidth="1.2"
      />
      <circle cx="110" cy="110" r="38" stroke="#0d9488" strokeWidth="1.2" />
    </svg>
  );
}
