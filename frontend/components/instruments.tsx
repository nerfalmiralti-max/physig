import type { ReactNode } from "react";

const paths: Record<string, ReactNode> = {
  home: <path d="m3 10 9-7 9 7v10h-6v-6H9v6H3z"/>,
  menu: <path d="M3 6h18M3 12h18M3 18h18"/>,
  panel: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></>,
  library: <path d="M4 4v16m5-16v16m4-16 6 16"/>,
  hardware: <><rect x="5" y="5" width="14" height="14" rx="1"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3M9 9h6v6H9z"/></>,
  command: <path d="M8 8h8v8H8zm0 0H5a3 3 0 1 1 3-3zm8 0V5a3 3 0 1 1 3 3zm0 8h3a3 3 0 1 1-3 3zm-8 0v3a3 3 0 1 1-3-3z"/>,
  scan: <path d="M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5M3 12h18"/>,
  equation: <path d="M18 5q-5-4-6 3l-2 9q-1 6-6 2M7 11h10"/>,
  trend: <path d="M2 20V4m0 16h20M4 15c5 0 5-11 10-8s4 7 8 2"/>,
  external: <path d="M5 19 19 5M6 5h13v13"/>,
  focus: <path d="M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5"/>,
  reset: <path d="M4 10a8 8 0 1 1 1 8M4 4v6h6"/>,
  upload: <><path d="M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5"/></>,
  wave: <path d="M1 12h4l3-9 5 18 3-13 2 4h5"/>,
  scope: <><circle cx="12" cy="12" r="7"/><path d="M12 1v6m0 10v6M1 12h6m10 0h6"/></>,
  arrow: <path d="M4 12h15m-6-6 6 6-6 6"/>,
  file: <><path d="M5 2h9l5 5v15H5zM14 2v5h5M8 13h8m-8 4h6"/></>,
  book: <><path d="M3 3h7l2 2 2-2h7v16h-7l-2 2-2-2H3zM12 5v16"/></>,
  play: <path d="m7 3 13 9-13 9z"/>,
  pause: <path d="M8 4v16m8-16v16"/>,
  down: <path d="M12 3v13m-5-5 5 5 5-5M4 20h16"/>,
};
export function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>;
}

export function Mark() {
  return <svg className="brand-mark" width="36" height="36" viewBox="0 0 40 40" fill="none" aria-hidden="true"><path d="M30 28a14 14 0 1 1 2-11" stroke="#b8a5ff" strokeWidth="3.2" strokeLinecap="round"/><path d="m17 9 10 19 7 6" stroke="#9975ff" strokeWidth="2.6" strokeLinecap="round"/><circle cx="17" cy="9" r="2.4" fill="#f3ecff"/><circle cx="27" cy="28" r="4.4" fill="#b8a5ff"/></svg>;
}

export function SetupDiagram() {
  return <svg className="setup-diagram" role="img" aria-label="Setup schematic. A pendulum bob swings around a fixed pivot. The angle is measured from downward vertical." viewBox="0 0 640 290">
    <defs>
      <radialGradient id="bob" cx=".33" cy=".26" r=".85"><stop stopColor="#f8f1ff"/><stop offset=".33" stopColor="#c4b0f2"/><stop offset=".7" stopColor="#876da8"/><stop offset="1" stopColor="#383142"/></radialGradient>
      <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse"><path d="m0 7 7-7" stroke="#aabbcf" strokeWidth="1"/></pattern>
    </defs>
    <g fill="none" stroke="#88a4bd" strokeWidth="1.2">
        <path d="M320 53V268" strokeDasharray="3 6"/><path d="M190 200A196.237 196.237 0 0 0 450 200" strokeDasharray="4 6"/>
        <path d="M320 53L190 200" strokeDasharray="4 6" opacity=".5"/>
        <circle cx="190" cy="200" r="16" opacity=".6" strokeDasharray="3 3"/>
      <rect x="296" y="34" width="48" height="8" fill="url(#hatch)" stroke="none"/><path d="M295 43h50" stroke="#d4e5ee" strokeWidth="2"/>
        <path d="M320 53l130 147" stroke="#dcd3ed" strokeWidth="2.5"/><circle cx="320" cy="53" r="5" fill="#c7dbe6"/>
        <circle cx="320" cy="53" r="13" stroke="#b8a5ff" opacity=".7"/>
        <path d="M320 105A52 52 0 0 0 354.45 91.95" stroke="#c0a3f2"/><path d="M343 53h48m76 147h33" stroke="#a8bac6"/>
      <circle cx="450" cy="200" r="16" fill="url(#bob)" stroke="#a699c6"/>
    </g>
    <g fill="#d4d4e8" fontFamily="Geist, Arial, sans-serif" fontSize="16"><text x="399" y="59">Pivot</text><text x="507" y="206">Bob</text><text x="338" y="128" fill="#c0a3f2">θ</text><text x="328" y="274">Vertical</text></g>
  </svg>;
}
