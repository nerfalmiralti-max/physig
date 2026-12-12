"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { PointerEvent, KeyboardEvent } from "react";
import type { Frame } from "./analysis-client";
import { Icon } from "./instruments";

// The CSV columns are preserved by the API. Older reports may omit tracking diagnostics.
type LensFrame = Frame & {
  residual_rad?: number | null;
  status?: string;
  observation_state?: string;
  camera_state?: string;
  frame_index?: number;
};

export const human = (value: string) => value.replaceAll("_", " ");
export const measured = (value: number | null | undefined, digits: number, unit = "") =>
  typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(digits)}${unit ? ` ${unit}` : ""}` : "Unavailable";

export function nearest(rows: LensFrame[], time: number) {
  let lo = 0;
  let hi = rows.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (rows[mid].time_s < time) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && time - rows[lo - 1].time_s < rows[lo].time_s - time) return lo - 1;
  return lo;
}

function segmentLabel(segment: string) {
  return ({ train: "Training", validation: "Validation", future: "Held-out future" })[segment] ?? human(segment);
}

function trackingLabel(row: LensFrame) {
  return row.observation_state ? human(row.observation_state) : row.status ? human(row.status) : null;
}

function SampleReadout({ row }: { row: LensFrame }) {
  const values = [
    ["Observed", measured(row.theta_rad, 4, "rad")],
    ["Predicted", measured(row.simulation_rad, 4, "rad")],
    ["Residual (pred. − obs.)", measured(row.residual_rad, 4, "rad")],
  ];
  const tracking = trackingLabel(row);
  if (tracking) values.push(["Tracking", tracking]);
  if (row.camera_state) values.push(["Camera", human(row.camera_state)]);
  return <dl className="sci-readout">{values.map(([label, value]) =>
    <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>;
}

type PlotMode = "angle" | "residual";

function Chart({ rows, cursor, onSelect, mode, tall }: {
  rows: LensFrame[]; cursor: number; onSelect: (index: number) => void; mode: PlotMode; tall: boolean;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(820);
  const [hover, setHover] = useState<number | null>(null);
  const pattern = useId();
  useEffect(() => {
    if (!container.current) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width) setWidth(Math.max(160, Math.round(entry.contentRect.width)));
    });
    observer.observe(container.current);
    return () => observer.disconnect();
  }, []);
  const height = tall ? (width < 600 ? 274 : 354) : (width < 540 ? 208 : 244);
  const left = width < 480 ? 47 : 57;
  const right = width - 18;
  const top = 24;
  const bottom = height - 37;
  const start = rows[0].time_s;
  const end = rows[rows.length - 1].time_s;
  const geometry = useMemo(() => {
    let extent = 0;
    for (const row of rows) {
      const magnitudes = mode === "angle" ? [row.theta_rad, row.simulation_rad] : [row.residual_rad];
      for (const v of magnitudes) if (v != null) extent = Math.max(extent, Math.abs(v));
    }
    // Rounded display bounds keep the grid readable without altering any sample.
    const power = 10 ** Math.floor(Math.log10(extent || 0.001));
    extent = Math.ceil((extent || 0.001) / power * 2) / 2 * power;
    const x = (t: number) => left + (right - left) * (t - start) / (end - start || 1);
    const y = (v: number) => (top + bottom) / 2 - (bottom - top - 12) / 2 * v / extent;
    const future = rows.find(row => row.segment === "future");
    const points: string[] = [], simulation: string[] = [], missing: string[] = [];
    let continuous = false;
    for (const row of rows) {
      const px = x(row.time_s).toFixed(2);
      const sample = mode === "angle" ? row.theta_rad : row.residual_rad;
      // A zero-length rounded stroke draws a dot, including isolated measurements.
      if (sample != null) points.push(`M${px},${y(sample).toFixed(2)}h0`);
      if (row.theta_rad == null) missing.push(`M${px},${bottom - 4}v5`);
      if (mode === "angle" && row.simulation_rad != null) {
        simulation.push(`${continuous ? "L" : "M"}${px},${y(row.simulation_rad).toFixed(2)}`);
        continuous = true;
      } else continuous = false;
    }
    return { x, y, extent, future: future && x(future.time_s), points: points.join(" "),
      simulation: simulation.join(" "), missing: missing.join(" ") };
  }, [rows, mode, start, end, left, right, top, bottom]);

  function pointerIndex(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const px = (event.clientX - box.left) * width / box.width;
    return nearest(rows, start + Math.max(0, Math.min(1, (px - left) / (right - left))) * (end - start));
  }
  function onKey(event: KeyboardEvent<SVGSVGElement>) {
    const positions: Record<string, number> = { ArrowLeft: cursor - 1, ArrowDown: cursor - 1, ArrowRight: cursor + 1,
      ArrowUp: cursor + 1, Home: 0, End: rows.length - 1, PageDown: cursor - 10, PageUp: cursor + 10 };
    if (!(event.key in positions)) return;
    event.preventDefault(); setHover(null);
    onSelect(Math.max(0, Math.min(rows.length - 1, positions[event.key])));
  }
  const row = rows[cursor];
  const { x, y, extent, future } = geometry;
  const hoverRow = hover == null ? null : rows[hover];
  const horizontalTicks = width < 540 ? 4 : 8;
  return <div className="sci-plot" ref={container}>
    <svg viewBox={`0 0 ${width} ${height}`} width="100%" height={height} role="slider" tabIndex={0}
      aria-label={mode === "angle" ? "Inspect angular trajectory" : "Inspect signed residuals"}
      aria-valuemin={0} aria-valuemax={rows.length - 1} aria-valuenow={cursor}
      aria-valuetext={`${measured(row.time_s, 3, "s")}, observed ${measured(row.theta_rad, 4, "rad")}, predicted ${measured(row.simulation_rad, 4, "rad")}`}
      onKeyDown={onKey} onPointerMove={event => { const i = pointerIndex(event); if (event.buttons === 1) onSelect(i); if (event.pointerType === "mouse") setHover(i); }}
      onPointerDown={event => { if (event.button === 0) { onSelect(pointerIndex(event)); event.currentTarget.setPointerCapture(event.pointerId); } }}
      onPointerLeave={() => setHover(null)} onBlur={() => setHover(null)}>
      <defs><pattern id={pattern} width="6" height="6" patternUnits="userSpaceOnUse"><path d="M-1 1l2-2m-1 7 6-6m-1 7 2-2" stroke="#ae91ff" strokeOpacity=".1"/></pattern></defs>
      {future != null && <g><rect x={future} y={top} width={right - future} height={bottom - top} fill="#9980f410"/><rect x={future} y={top} width={right - future} height={bottom - top} fill={`url(#${pattern})`}/><path d={`M${future},${top}V${bottom}`} className="sci-boundary"/></g>}
      {[-1, -.5, 0, .5, 1].map(f => <g key={f}><line x1={left} x2={right} y1={y(extent * f)} y2={y(extent * f)} className={f === 0 ? "sci-zero" : "sci-gridline"}/><text x={left - 8} y={y(extent * f) + 3} textAnchor="end">{Number((extent * f).toPrecision(3))}</text></g>)}
      {Array.from({ length: horizontalTicks + 1 }, (_, i) => {
        const t = start + (end - start) * i / horizontalTicks;
        return <g key={i}><line x1={x(t)} x2={x(t)} y1={top} y2={bottom} className="sci-gridline"/><text x={x(t)} y={bottom + 20} textAnchor="middle">{Number(t.toFixed(2))}</text></g>;
      })}
      <text x={left} y={13}>{mode === "angle" ? "θ (rad)" : "Δθ (rad)"}</text><text x={right} y={height - 2} textAnchor="end">Time (s)</text>
      {geometry.simulation && <path d={geometry.simulation} className="sci-predicted"/>}
      <path d={geometry.points} className="sci-observed"/><path d={geometry.missing} className="sci-missing"/>
      <path d={`M${x(row.time_s)},${top}V${bottom}`} className="sci-selection"/>
      {(mode === "angle" ? row.theta_rad : row.residual_rad) != null && <circle cx={x(row.time_s)} cy={y((mode === "angle" ? row.theta_rad : row.residual_rad)!)} r="4" className="sci-dot"/>}
      {hoverRow && <path d={`M${x(hoverRow.time_s)},${top}V${bottom}`} className="sci-hover-line"/>}
    </svg>
    {hoverRow && <div className="sci-tooltip" aria-hidden="true" style={{left: x(hoverRow.time_s) > width / 2 ? undefined : Math.min(width - 188, x(hoverRow.time_s) + 9), right: x(hoverRow.time_s) > width / 2 ? width - x(hoverRow.time_s) + 9 : undefined}}>
      <b>{measured(hoverRow.time_s, 3, "s")} · {segmentLabel(hoverRow.segment)}</b>
      <span>Observed <strong>{measured(hoverRow.theta_rad, 4, "rad")}</strong></span><span>Predicted <strong>{measured(hoverRow.simulation_rad, 4, "rad")}</strong></span>
      <span>Residual <strong>{measured(hoverRow.residual_rad, 4, "rad")}</strong></span>
    </div>}
  </div>;
}

function Pendulum({ angle }: { angle: number | null }) {
  if (angle == null) return null;
  return <svg className="sci-pendulum" viewBox="0 0 108 84" role="img" aria-label="Simulated orientation at arbitrary display length">
    <path d="M54 15v58m-35-14q35 31 70 0" fill="none" stroke="#645979" strokeDasharray="2 3"/>
    <path d="M44 10h20" stroke="#b1a4ca"/>
    <g transform={`rotate(${-angle * 180 / Math.PI} 54 14)`}><path d="M54 14v52" stroke="#d9ccff" strokeWidth="1.6"/><circle cx="54" cy="66" r="5" fill="#ad92ff"/></g>
    <circle cx="54" cy="14" r="2.7" fill="#eee9ff"/>
  </svg>;
}

export function ScientificLens({ rows, time, onSeek, tall = false }: {
  rows: LensFrame[]; time?: number; onSeek?: (time: number) => void; tall?: boolean;
}) {
  const [localTime, setLocalTime] = useState(rows[0]?.time_s ?? 0);
  const [mode, setMode] = useState<PlotMode>("angle");
  const [playing, setPlaying] = useState(false);
  const cursor = nearest(rows, time ?? localTime);
  const row = rows[cursor];
  const missing = useMemo(() => rows.filter(r => r.theta_rad == null).length, [rows]);
  const hasSimulation = useMemo(() => rows.some(r => r.simulation_rad != null), [rows]);
  const hasResidual = useMemo(() => rows.some(r => r.residual_rad != null), [rows]);
  useEffect(() => {
    if (!playing || !row || cursor >= rows.length - 1) return;
    const next = rows[cursor + 1];
    const timer = window.setTimeout(() => {
      setLocalTime(next.time_s); onSeek?.(next.time_s);
      if (cursor + 1 === rows.length - 1) setPlaying(false);
    }, Math.max(1, 1000 * (next.time_s - row.time_s)));
    return () => clearTimeout(timer);
  }, [cursor, playing, rows, onSeek, row]);
  if (!row) return <p className="sci-note">The engine returned no time samples for this recording.</p>;
  function select(index: number) {
    const t = rows[index].time_s;
    setPlaying(false); setLocalTime(t); onSeek?.(t);
  }
  return <div className="sci-lens">
    <div className="sci-lens-heading"><div><div className="sci-kicker"><Icon name="scope" size={13}/>Scientific Lens</div><h3>{mode === "angle" ? "Angular trajectory" : "Signed residuals"}</h3></div>
      {hasResidual && <div className="sci-tabs" aria-label="Plotted quantity" role="group">{([['angle', 'Angle'], ['residual', 'Residual']] as const).map(([value, label]) =>
        <button key={value} type="button" aria-pressed={mode === value} onClick={() => setMode(value)}>{label}</button>)}</div>}
    </div>
    <div className="sci-legend"><span><i className="sci-key-observed"/>{mode === "angle" ? "Observed" : "Predicted − observed"}</span>
      {hasSimulation && mode === "angle" && <span><i className="sci-key-predicted"/>Conditional prediction</span>}
      {rows[rows.length - 1].segment === "future" && <span><i className="sci-key-holdout"/>Held-out future</span>}
      {missing > 0 && <span><i className="sci-key-missing"/>{missing} missing {missing === 1 ? 'observation' : 'observations'}</span>}</div>
    <Chart rows={rows} cursor={cursor} onSelect={select} mode={mode} tall={tall}/>
    <div className="sci-transport"><Pendulum angle={row.simulation_rad}/><div className="sci-transport-controls">
      <div className="sci-transport-label"><span>Experiment timeline</span><output>{measured(row.time_s, 3, "s")}</output></div>
      <input id="playhead" type="range" aria-label={hasSimulation ? "Simulation time" : "Observation time"} min={0} max={rows.length - 1} value={cursor} onChange={event => select(Number(event.target.value))}/>
      <div className="sci-frame"><span>{segmentLabel(row.segment)}</span>{row.frame_index != null && <span>Frame {row.frame_index}</span>}</div>
    </div>{hasSimulation && <button type="button" className="sci-button sci-play" disabled={rows.length < 2} onClick={() => {
      if (!playing && cursor === rows.length - 1) select(0);
      setPlaying(!playing);
    }}><Icon name={playing ? "pause" : "play"} size={14}/>{playing ? "Pause simulation" : "Play simulation"}</button>}</div>
    <SampleReadout row={row}/>
  </div>;
}
