import React from "react";

export function NovaLogo({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="shrink-0"
      aria-label="Nova 8515 Logo"
    >
      <rect width="48" height="48" rx="14" fill="#0F172A" />
      <rect x="1.5" y="1.5" width="45" height="45" rx="12.5" stroke="#1E293B" strokeWidth="1" />
      {/* 85 outgoing (top row, crisp white + blue outgoing arrow) */}
      <text
        x="8"
        y="21"
        fill="#FFFFFF"
        fontFamily="Plus Jakarta Sans, Inter, system-ui, sans-serif"
        fontSize="13.5"
        fontWeight="700"
        letterSpacing="-0.5"
      >
        85
      </text>
      <path
        d="M28 19L37 10M37 10H30.5M37 10V16.5"
        stroke="#60A5FA"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* 15 incoming (bottom row, emerald incoming arrow + crisp 15) */}
      <path
        d="M19 29L10 38M10 38H16.5M10 38V31.5"
        stroke="#34D399"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <text
        x="22"
        y="38"
        fill="#E2E8F0"
        fontFamily="Plus Jakarta Sans, Inter, system-ui, sans-serif"
        fontSize="13.5"
        fontWeight="700"
        letterSpacing="-0.5"
      >
        15
      </text>
    </svg>
  );
}
