"use client";
import { useEffect, useState } from "react";
import type { Analysis, Frame, Report } from "./analysis-client";
import { Icon } from "./instruments";

const models: Record<string, [string, string]> = {
  linear: ["Small-angle", "θ̈ = −kθ"],
  ideal: ["Nonlinear ideal", "θ̈ = −k sin θ"],
  damped: ["Nonlinear damped", "θ̈ = −k sin θ − cθ̇"],
};
const human = (value: string) => value.replaceAll("_", " ");
const number = (value: number | null | undefined, digits = 3) =>
  typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "Unavailable";

function Trajectory({ rows, cursor }: { rows: Frame[]; cursor: number }) {
  if (!rows.length) return <p>No trajectory was returned.</p>;
  const values = rows.flatMap(r => [r.theta_rad, r.simulation_rad]).filter((v): v is number => typeof v === "number");
  if (!values.length) return <p>No usable angles were recovered.</p>;
  const max = Math.max(.01, ...values.map(Math.abs));
  const start = rows[0].time_s, end = rows[rows.length - 1].time_s;
  const x = (t: number) => 57 + 653 * (t - start) / (end - start || 1);
  const y = (a: number) => 96 - 69 * a / max;
  const future = rows.find(r => r.segment === "future");
  let previous = false;
  const line = rows.map(r => {
    if (r.simulation_rad == null) { previous = false; return ""; }
    const cmd = previous ? "L" : "M";
    previous = true;
    return `${cmd}${x(r.time_s).toFixed(2)},${y(r.simulation_rad).toFixed(2)}`;
  }).join(" ");
  return <div className="chart"><svg viewBox="0 0 748 204" role="img" aria-label="Angle in radians against time in seconds. Points are measurements and the line is the conditional simulation. The shaded region is the held-out future.">
    {future && <rect x={x(future.time_s)} y="16" width={710 - x(future.time_s)} height="150" fill="#e9ebff"/>}
    {[-max, 0, max].map(v => <g key={v}><path d={`M57 ${y(v)}h653`} stroke="#cbd2df" strokeDasharray="3 4"/><text x="48" y={y(v)+4} textAnchor="end">{v.toFixed(2)}</text></g>)}
    {rows.map((r, i) => r.theta_rad == null ? null : <circle key={i} cx={x(r.time_s)} cy={y(r.theta_rad)} r="1.75" fill="#8c501a"/>)}
    <path d={line} stroke="#254bd5" strokeWidth="1.6" fill="none"/>
    <line x1={x(rows[cursor].time_s)} x2={x(rows[cursor].time_s)} y1="16" y2="166" stroke="#233650"/>
    <text x="57" y="190">{number(start, 2)} s</text><text x="710" y="190" textAnchor="end">{number(end, 2)} s</text>
  </svg><div className="legend"><span><b>●</b> Observed (rad)</span><span><i/> Simulation</span><span><em/> Held-out future</span></div></div>;
}

function IntervalPlot({ report, param, label }: { report: Report; param: "k" | "damping"; label: string }) {
  const series = [["Single-model HAC", report.uncertainty[param]], ["Admissible model envelope", report.reliability.intervals[param]]] as const;
  const values = series.flatMap(([,v]) => v ?? []);
  const min = Math.min(...values), max = Math.max(...values);
  return <div className="interval"><h4>{label}</h4>{series.map(([name, v]) =>
    <div className="interval-item" key={name}><div><span>{name}</span><strong>{v ? `${number(v[0])} – ${number(v[1])}` : "Unavailable"}</strong></div>
      {v && <div className="track"><b style={{left: `${max > min ? (v[0]-min)/(max-min)*98 : 49}%`,width: `${max > min ? (v[1]-v[0])/(max-min)*98 : 0}%`}}/></div>}
    </div>)}</div>;
}

function Playback({ rows, cursor, setCursor }: { rows: Frame[]; cursor: number; setCursor: (i: number) => void }) {
  const [playing, play] = useState(false);
  useEffect(() => {
    if (!playing || cursor >= rows.length-1) return;
    const next = cursor + 1;
    const timer = setTimeout(() => {setCursor(next); if (next === rows.length-1) play(false);},
      Math.max(1, (rows[next].time_s - rows[cursor].time_s) * 1000));
    return () => clearTimeout(timer);
  }, [cursor, playing, rows, setCursor]);
  const point = rows[cursor];
  if (!point || !rows.some(r => r.simulation_rad != null)) return <p>The engine withheld the simulation for this recording.</p>;
  const angle = point.simulation_rad;
  return <div className="playback"><svg viewBox="0 0 150 110" role="img" aria-label="Pendulum orientation from the numerical simulation, displayed at arbitrary length">
    <path d="M75 8v93" stroke="#aec0cc" strokeDasharray="3 4"/>
    {angle != null && <g transform={`rotate(${-angle*180/Math.PI} 75 10)`}><line x1="75" y1="10" x2="75" y2="87" stroke="#244de2" strokeWidth="2"/><circle cx="75" cy="87" r="7" fill="#c17548"/></g>}
    <circle cx="75" cy="10" r="3" fill="#30496a"/></svg>
    <div><button className="secondary" onClick={() => {if (cursor === rows.length-1) setCursor(0); play(!playing);}}><Icon size={14} name={playing?"pause":"play"}/>{playing?"Pause simulation":"Play simulation"}</button>
      <label className="readout" htmlFor="playhead">{number(point.time_s, 2)} s · {human(point.segment)} · {number(angle)} rad</label>
      <input id="playhead" aria-label="Simulation time" type="range" min="0" max={rows.length-1} value={cursor} onChange={e => {play(false);setCursor(Number(e.target.value));}}/></div>
  </div>;
}

export default function Results({ data, name, synthetic }: { data: Analysis; name: string; synthetic: boolean }) {
  const [cursor, setCursor] = useState(0);
  const { report, trajectory } = data, decision = report.scientific_decision;
  const conditional = report.forecast_model && models[report.forecast_model];
  function exportReport() {
    const file = new Blob([JSON.stringify({ ...data, browser_input: {name, source: synthetic ? "synthetic_example" : "user_upload_unverified"} }, null, 2)], {type:"application/json"});
    const url = URL.createObjectURL(file);
    const a = document.createElement("a"); a.href = url; a.download = name.replace(/\.[^.]+$/, "") + "-physiq.json"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 10000);
  }
  const warnings = [...new Set([...report.warnings,...report.evaluation_warnings,...report.reliability.warnings])];
  return <section id="results" className="results panel" tabIndex={-1} aria-label="Analysis results">
    <div className="panel-heading"><div><span className="eyebrow">{synthetic ? "Synthetic example" : "Uploaded recording"}</span><h2>Experimental report</h2></div><button className="secondary" onClick={exportReport}><Icon name="down"/>Export report</button></div>
    <div className="result-body"><div className="decision"><span className="eyebrow">Equation identification</span><h3>{decision.model ? models[decision.model]?.[0] ?? decision.model : human(decision.model_status)}</h3><p>{decision.reason}</p><p>Physical interpretation · {human(decision.physical_interpretation)}. Clock · {human(decision.clock)}. Geometry · {human(decision.geometry)}.</p></div>
      {conditional && <div className="parameters"><div><span>Forecast equation · {conditional[0]}</span><strong>{conditional[1]}</strong></div><div><span>Conditional k · s⁻²</span><strong>{number(report.parameters.k)}</strong></div>{report.forecast_model==="damped" && <div><span>Conditional c · s⁻¹</span><strong>{number(report.parameters.damping)}</strong></div>}</div>}
      <h3>Angular trajectory</h3><Trajectory rows={trajectory} cursor={cursor}/><Playback rows={trajectory} cursor={cursor} setCursor={setCursor}/>
      <div className="holdout"><b>Future error · {number(report.evaluation.future_observed_rmse_rad, 4)}{report.evaluation.future_observed_rmse_rad != null ? " rad" : ""}</b><span>RMSE against tracked angles across {report.evaluation.future_observed_count} of {report.evaluation.future_frame_count} future frames.</span></div>
      <h3>Coefficient uncertainty</h3><p>Conditional ranges depend on the camera geometry, timing and admitted equations. The forecast has no prediction band.</p>
      <div className="interval-grid"><IntervalPlot report={report} param="k" label="Restoring coefficient · s⁻²"/><IntervalPlot report={report} param="damping" label="Damping · s⁻¹"/></div>
      <details><summary>Candidate equations and diagnostic warnings</summary><ul>{Object.entries(report.candidates).map(([id,c])=><li key={id}>{models[id]?.[0] ?? id} · validation RMSE {number(c.validation_rmse)}{c.validation_rmse != null ? " rad" : ""}</li>)}</ul>{warnings.map(w=><p key={w}>{w}</p>)}</details>
    </div></section>;
}
