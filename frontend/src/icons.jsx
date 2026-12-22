// Small line icons drawn inline, so no icon library is needed.
const PATHS = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  assistant: "M4 5h16v11H9l-5 4zM8 9h8M8 12h5",
  schemes: "M9 12l2 2 4-4M5 3h14v18l-7-3-7 3z",
  profile: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6",
  documents: "M6 2h8l4 4v16H6zM14 2v5h4M9 12h6M9 16h6",
  family: "M8 11a3 3 0 100-6 3 3 0 000 6zM17 12a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM2 20c0-3 3-5 6-5s6 2 6 5M15 15c3 0 7 1 7 5",
  saved: "M6 3h12v18l-6-4-6 4z",
  compare: "M8 3v18M16 3v18M3 8h5M16 8h5M3 16h5M16 16h5",
  search: "M11 18a7 7 0 100-14 7 7 0 000 14zM16 16l5 5",
  history: "M12 7v5l3 3M3 12a9 9 0 103-6.7M3 4v4h4",
  settings: "M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4",
  admin: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
  scan: "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M7 12h10",
  voice: "M12 3a3 3 0 013 3v5a3 3 0 01-6 0V6a3 3 0 013-3zM6 11a6 6 0 0012 0M12 17v4",
  check: "M5 13l4 4L19 7",
  language: "M4 5h9M8 3v2c0 5-2 8-5 10M6 10c2 3 4 4 6 5M13 21l4-10 4 10M14.5 18h5",
};

export function Icon({ name, size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
