import type { ReactNode } from "react";

const paths: Record<string, ReactNode> = {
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
  return <svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#244de2"/><g fill="none" stroke="#fff" strokeWidth="1.9"><ellipse cx="20" cy="20" rx="14" ry="6.6" transform="rotate(-48 20 20)"/><ellipse cx="20" cy="20" rx="14" ry="6.6" transform="rotate(48 20 20)"/></g><circle cx="20" cy="20" r="2.5" fill="white"/></svg>;
}

export function SetupDiagram() {
  return <svg className="setup-diagram" role="img" aria-label="Setup schematic. A pendulum bob swings around a fixed pivot. The angle is measured from downward vertical." viewBox="0 0 640 290">
    <defs>
      <radialGradient id="bob" cx=".33" cy=".26" r=".85"><stop stopColor="#fff5d8"/><stop offset=".33" stopColor="#e5ad77"/><stop offset=".7" stopColor="#ab5a3d"/><stop offset="1" stopColor="#502f34"/></radialGradient>
      <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse"><path d="m0 7 7-7" stroke="#aabbcf" strokeWidth="1"/></pattern>
    </defs>
    <g fill="none" stroke="#88a4bd" strokeWidth="1.2">
      <path d="M320 51V268" strokeDasharray="3 6"/><path d="M177 188Q320 325 463 188" strokeDasharray="4 6"/>
      <path d="m320 53-143 135m143-135-75 182" strokeDasharray="4 6" opacity=".35"/>
      <circle cx="177" cy="188" r="10" opacity=".5"/><circle cx="245" cy="235" r="10" opacity=".35"/>
      <rect x="296" y="34" width="48" height="8" fill="url(#hatch)" stroke="none"/><path d="M295 43h50" stroke="#d4e5ee" strokeWidth="2"/>
      <path d="M320 53l130 147" stroke="#e2d3b7" strokeWidth="2.5"/><circle cx="320" cy="52" r="5" fill="#c7dbe6"/>
      <path d="M320 105q21 0 35-13" stroke="#ffb77d"/><path d="M343 52h48m76 149h43" stroke="#a8bac6"/>
      <circle cx="450" cy="200" r="16" fill="url(#bob)" stroke="#d3a983"/>
    </g>
    <g fill="#cbd6e1" fontFamily="monospace" fontSize="13"><text x="399" y="56">Pivot</text><text x="518" y="205">Bob</text><text x="335" y="124" fill="#ffba85">θ</text><text x="328" y="266">Vertical</text></g>
  </svg>;
}
