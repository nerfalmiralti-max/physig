"use client";

import { useEffect, useRef, useState } from "react";
import type { Analysis, Report } from "./analysis-client";
import { Icon } from "./instruments";
import { human, measured, ScientificLens } from "./scientific-lens";
import "./results.css";
import { exportAnalysis } from "./report-export";
import { useExperiment } from "./experiment-session";

const models: Record<string, { name: string; equation: string }> = {
  linear: { name: "Small-angle", equation: "θ̈ = −kθ" },
  ideal: { name: "Nonlinear ideal", equation: "θ̈ = −k sin θ" },
  damped: { name: "Nonlinear damped", equation: "θ̈ = −k sin θ − cθ̇" },
};

const classes: Record<string, string> = {
  ambiguous_models: "ambiguous", supported_model: "supported", conditional_fixed_model: "conditional",
  insufficient_observations: "inconclusive", optimization_failure: "inconclusive", unsupported_dynamics_suspected: "suspect",
};

function allWarnings(report: Report) {
  return [...new Set([...(report.input.warnings??[]), ...(report.calibration?.warnings??[]), ...report.warnings, ...report.evaluation_warnings, ...report.reliability.warnings])];
}

function ModelDecision({ report }: { report: Report }) {
  const decision = report.scientific_decision;
  const status = decision.model_status;
  return <div className={`sci-decision ${classes[status] ?? "conditional"}`}>
    <span className="sci-minor"><i/>Model decision</span>
    <h3>{decision.model ? models[decision.model]?.name ?? human(decision.model) : human(status)}</h3>
    <p>{decision.reason}</p>
    {status==="insufficient_observations" && <p>Use a clearly visible, contrasting bob and a fixed camera. Inspect missing points and record several uninterrupted swings.</p>}
    {status==="unsupported_dynamics_suspected" && <p>Check the pivot and camera angle. Avoid interpreting the fit as a physical measurement.</p>}
    {!!report.input.camera_state_counts?.background_unobservable && <p className="budget-note">Camera stability could not be checked throughout. Use a tripod and a background with fixed details.</p>}
  </div>;
}

function Equation({ report }: { report: Report }) {
  const id = report.forecast_model;
  if (!id) return <p className="sci-note">The engine withheld the forecast for this recording.</p>;
  return <div className="sci-equation">
    <div className="sci-minor">Forecast equation</div>
    <strong>{models[id]?.equation ?? human(id)}</strong>
    <span>{models[id]?.name ?? human(id)} · conditional fit</span>
    <dl><div><dt>k</dt><dd>{measured(report.parameters.k, 4, "s⁻²")}</dd></div>
      {id === "damped" && <div><dt>c</dt><dd>{measured(report.parameters.damping, 4, "s⁻¹")}</dd></div>}</dl>
  </div>;
}

function Calibration({ report }: { report: Report }) {
  const { clock, geometry, physical_interpretation } = report.scientific_decision;
  const gravity=report.calibration?.derived?.gravity_m_s2;
  return <dl className="sci-calibration">
    <div><dt>Tracker</dt><dd>{report.input.method==="nut"?"nut-v1 · experimental":"Standard SVM"}</dd></div>
    {[["Clock", clock], ["Geometry", geometry], ["Physical interpretation", physical_interpretation]].map(([key, value]) =>
      <div key={key}><dt>{key}</dt><dd>{human(value)}</dd></div>)}
    {report.input.measurements?.length_m!=null && <div><dt>Conditional g</dt><dd>{gravity?measured(gravity.value,4,"m/s²"):"Withheld"}</dd></div>}
    {gravity && <div><dt>g range (m/s²)</dt><dd>{gravity.range?gravity.range.map(v=>measured(v,4)).join(" – "):"Unavailable"}</dd></div>}
  </dl>;
}

export function ResultInspector({ data }: { data: Analysis | null }) {
  const warnings = data ? allWarnings(data.report) : [];
  return <aside className="sci-inspector sci-surface" aria-label="Scientific inspector">
    <div className="sci-inspector-bar"><Icon name="scope" size={16}/><h2>Scientific inspector</h2></div>
    {data ? <div className="sci-inspector-body"><ModelDecision report={data.report}/><Equation report={data.report}/><FutureScore report={data.report}/>
      <Calibration report={data.report}/>
      <details className="sci-details"><summary>Diagnostics <span>{warnings.length}</span></summary>
        {warnings.length ? <ul>{warnings.map(warning => <li key={warning}>{warning}</li>)}</ul> : <p>The engine returned no diagnostic warnings.</p>}
      </details>
    </div> : <div className="sci-inspector-body sci-idle">
      <div className="sci-minor"><i/>Awaiting analysis</div>
      <p>Run the recording to compare the three pendulum equations.</p>
      <div className="sci-library">{Object.entries(models).map(([id, model]) => <div key={id}><span>{model.name}</span><strong>{model.equation}</strong></div>)}</div>
    </div>}
  </aside>;
}

function Uncertainty({ report }: { report: Report }) {
  return <section className="sci-uncertainty"><h3>Coefficient uncertainty</h3>
    <p className="sci-note">These ranges depend on the fitted equations, camera geometry and recording clock. The engine issues no trajectory prediction band.</p>
    <div className="sci-intervals">{(["k", "damping"] as const).map(key => {
      const ranges = [["Single-model HAC", report.uncertainty[key]], ["Admissible-model envelope", report.reliability.intervals[key]]] as const;
      const values = ranges.flatMap(([, pair]) => pair ?? []);
      const min = Math.min(...values), max = Math.max(...values);
      const offset = (v: number) => min === max ? 50 : (v - min) / (max - min) * 100;
      return <div key={key}><h4>{key === "k" ? "Restoring coefficient" : "Damping coefficient"} <span>{key === "k" ? "s⁻²" : "s⁻¹"}</span></h4>
        {ranges.map(([label, pair]) => <div key={label} className="sci-range"><div><span>{label}</span><strong>{pair ? `${measured(pair[0], 4)} – ${measured(pair[1], 4)}` : "Unavailable"}</strong></div>
          {pair && <div aria-hidden="true" className="sci-track"><i style={{left: `${offset(pair[0])}%`, right: `${100 - offset(pair[1])}%`}}/></div>}</div>)}</div>;
    })}</div>
  </section>;
}

function Comparison({ report }: { report: Report }) {
  const entries = Object.entries(report.candidates);
  if (!entries.length) return <p className="sci-note">The engine returned no fitted candidate equations.</p>;
  const reliability = report.reliability as Report["reliability"] & { admissible_models?: string[] };
  return <details className="sci-details sci-comparison"><summary>Candidate comparison <span>{entries.length} equations</span></summary>
    <div className="sci-candidates">{entries.map(([id, fit]) => <div key={id}>
      <div><h4>{models[id]?.name ?? human(id)}</h4><strong>{models[id]?.equation ?? human(id)}</strong></div>
      <div><span>Validation RMSE</span><b>{measured(fit.validation_rmse, 4, "rad")}</b></div>
      <small>{fit.success === false ? "Fit unavailable" : reliability.admissible_models?.includes(id) ? "Admissible" : reliability.admissible_models ? "Outside admissible set" : ""}</small>
    </div>)}</div>
  </details>;
}

function FutureScore({ report }: { report: Report }) {
  const { future_observed_rmse_rad: error, future_observed_count: count, future_frame_count: total } = report.evaluation;
  return <div className="sci-score"><div><span className="sci-minor">Held-out RMSE</span><strong>{measured(error, 4, "rad")}</strong></div>
    <p>{count} of {total} future frames have paired observed and predicted angles.</p></div>;
}

function ScreenIcon() {
  return <svg width="15" height="15" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true"><rect x="2" y="3" width="16" height="11" rx="1.5"/><path d="M10 14v3m-3 0h6"/></svg>;
}

export default function Results({ data, name, synthetic, onSeek, time }: {
  data: Analysis; name: string; synthetic: boolean; onSeek?: (time: number) => void; time?: number;
}) {
  const {presenting, setPresenting, save, saving, savedId, sourceName} = useExperiment();
  const [fullscreen, setFullscreen] = useState(false);
  const [fullscreenError, setFullscreenError] = useState("");
  const [localTime, setLocalTime] = useState(data.trajectory[0]?.time_s ?? 0);
  const dialog = useRef<HTMLDialogElement>(null);
  const screen = useRef<HTMLDivElement>(null);
  const source = synthetic ? "Synthetic example" : "Uploaded recording";
  const activeTime = time ?? localTime;
  const seek = onSeek ?? setLocalTime;
  useEffect(() => {
    if (presenting && !dialog.current?.open) dialog.current?.showModal();
    const update = () => setFullscreen(document.fullscreenElement === screen.current && !!screen.current);
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, [presenting]);
  async function toggleFullscreen() {
    setFullscreenError("");
    try {
      if (document.fullscreenElement === screen.current) await document.exitFullscreen();
      else await screen.current?.requestFullscreen();
    } catch {
      setFullscreenError("This browser could not switch to fullscreen.");
    }
  }
  async function closePresentation() {
    if (document.fullscreenElement === screen.current && screen.current) {
      try { await document.exitFullscreen(); } catch { /* The browser may have exited already. */ }
    }
    dialog.current?.close();
  }
  const lens = <ScientificLens rows={data.trajectory} time={activeTime} onSeek={seek} tall={presenting}/>;
  return <section id="results" className="sci-results sci-surface" tabIndex={-1} aria-label="Analysis results">
    <div className="sci-results-heading"><div className="sci-title"><div className="sci-kicker">{source}</div><h2>Experimental report</h2><span>{name}</span></div>
      <div className="sci-actions"><button type="button" className="sci-button" disabled={saving || !!savedId} onClick={save}><Icon name="file" size={15}/>{saving ? "Saving…" : savedId ? "Saved locally" : "Save experiment"}</button>
        <button type="button" className="sci-button" onClick={event => { event.currentTarget.focus(); setFullscreenError(""); setPresenting(true); }}><ScreenIcon/>Presentation mode</button>
        <button type="button" className="sci-button" onClick={() => exportAnalysis(data, sourceName || name, synthetic)}><Icon name="down" size={15}/>Export report</button></div></div>
    {!presenting && lens}
    <div className="sci-report-data"><FutureScore report={data.report}/><Uncertainty report={data.report}/><Comparison report={data.report}/></div>
    <dialog ref={dialog} className="sci-dialog" aria-label="Presentation mode" onClose={() => setPresenting(false)}>
      {presenting && <div className="sci-presentation" ref={screen}><div className="sci-presentation-inner">
        <div className="sci-present-bar"><div><strong>PHYSIQ</strong><span>Presentation mode</span></div><div className="sci-actions">
          {typeof document !== "undefined" && document.fullscreenEnabled && <button type="button" className="sci-button" onClick={toggleFullscreen}><ScreenIcon/>{fullscreen ? "Exit fullscreen" : "Fullscreen"}</button>}
          <button type="button" className="sci-button" onClick={closePresentation}>Close presentation</button></div></div>
        {fullscreenError && <p role="status" className="sci-note">{fullscreenError}</p>}
        <div className="sci-present-title"><div className="sci-kicker">{source}</div><h2>{name}</h2></div>
        <div className="sci-present-grid"><div>{lens}</div><aside><ModelDecision report={data.report}/><Equation report={data.report}/><FutureScore report={data.report}/><Calibration report={data.report}/></aside></div>
        <Uncertainty report={data.report}/>
      </div></div>}
    </dialog>
  </section>;
}
