"use client";

import { memo, useEffect, useMemo, useRef, useState } from "react";
import { useExperiment } from "../../components/experiment-session";
import { Icon } from "../../components/instruments";
import { BOUNDS, DEFAULTS, HZ, MODELS, RAD, compareModels, fromExperiment, validParameters,
  type Model, type Parameters } from "./dynamics";
import { Graph, PLOTS, type Plot } from "./graphs";
import { INK, Pendulum } from "./pendulum";
import styles from "./simulation.module.css";

const speeds = [0.25, 0.5, 1, 1.5, 2, 4];
const labels = { linear: "Linear", ideal: "Ideal", damped: "Damped" };
const rhs = { linear: "−kθ", ideal: "−k sin θ", damped: "−k sin θ − cω" };
const fields: [keyof Parameters, string, string, number][] = [
  ["theta0", "Initial angle", "°", 1],
  ["velocity0", "Angular velocity", "rad/s", .05],
  ["length", "Length", "m", .01],
  ["gravity", "Gravity", "m/s²", .01],
  ["damping", "Damping", "s⁻¹", .01],
  ["duration", "Duration", "s", 1],
];
const storageKey = "physiq.simulation.v1";
type Settings = {
  params: Parameters; model: Model; compare: boolean; history: boolean;
  speed: number; plot: Plot; source: string | null;
};
const initial: Settings = {
  params: DEFAULTS, model: "damped", compare: true, history: true, speed: 1, plot: "theta", source: null,
};

function restore() {
  const value = JSON.parse(sessionStorage.getItem(storageKey) || "null");
  return value && validParameters(value.params) && MODELS.includes(value.model) && speeds.includes(value.speed)
    && Number.isInteger(value.index) && value.index >= 0 && value.index <= value.params.duration * HZ
    && typeof value.compare === "boolean" && typeof value.history === "boolean" && Object.hasOwn(PLOTS, value.plot)
    && (value.source === null || typeof value.source === "string") ? value as Settings & { index: number } : null;
}

const Parameter = memo(function Parameter({ field, value, disabled, change }: {
  field: typeof fields[number]; value: number; disabled: boolean; change: (value: number) => void;
}) {
  const [key, label, unit, step] = field;
  const scale = key === "theta0" ? RAD : 1;
  const [min, max] = BOUNDS[key].map(v => v / scale);
  const actual = value / scale;
  const [draft, setDraft] = useState<string | null>(null);
  const valid = draft === null || (draft.trim() && Number(draft) >= min && Number(draft) <= max
    && (key !== "duration" || Number.isInteger(Number(draft))));
  const log = key === "length";
  const exact = Number(actual.toPrecision(6));
  return <div className={styles.parameter} data-disabled={disabled}>
    <label htmlFor={key}>{label}</label>
    <input type="number" aria-label={label + " value"} min={min} max={max} step={key === "duration" ? 1 : "any"}
      value={draft ?? exact} disabled={disabled} aria-invalid={!valid} title={`${min} to ${max} ${unit}`}
      onChange={e => setDraft(e.target.value)}
      onBlur={() => { if (valid && draft !== null) change(Number(draft) * scale); setDraft(null); }}
      onKeyDown={e => { if (e.key === "Enter") e.currentTarget.blur(); if (e.key === "Escape") setDraft(null); }}/>
    <span>{unit}</span>
    <input id={key} type="range" disabled={disabled} aria-valuetext={exact + " " + unit}
      min={log ? Math.log(min) : min} max={log ? Math.log(max) : max} step={log ? .002 : step}
      value={log ? Math.log(actual) : actual}
      onChange={e => change((log ? Number(Math.exp(e.target.valueAsNumber).toFixed(2)) : e.target.valueAsNumber) * scale)}/>
    {!valid && <small role="alert">{key === "duration" ? "Whole seconds" : "Range"} · {min} to {max} {unit}</small>}
  </div>;
});

export default function Simulator() {
  const { result, name, time, setTime } = useExperiment();
  const fit = useMemo(() => fromExperiment(result), [result]);
  const [settings, configure] = useState(initial);
  const { params, model, compare, speed, history, plot, source } = settings;
  const runs = useMemo(() => compareModels(params), [params]);
  const visible = useMemo(() => compare ? [...MODELS.filter(m => m !== model), model] : [model], [model, compare]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [saved, setSaved] = useState(true);
  const [ready, setReady] = useState(false);
  const [requested, requestFit] = useState(false);
  const position = useRef(0);
  const end = params.duration * HZ;
  const tick = Math.min(index, end);
  const view = { model, visible, runs, index: tick };
  const linked = fit && source === fit.id;
  const delta = (tick / HZ).toFixed(3);
  const angle = runs[model].theta[tick];
  const omega = runs[model].omega[tick];

  useEffect(() => {
    try {
      const state = restore();
      if (state) {
        const { index: restored, ...preferences } = state;
        configure(preferences);
        position.current = restored;
        setIndex(restored);
      }
    } catch { setSaved(false); }
    requestFit(new URLSearchParams(window.location.search).get("source") === "fit");
    setReady(true);
  }, []);

  useEffect(() => {
    if (!ready) return;
    const persist = () => {
      try {
        sessionStorage.setItem(storageKey, JSON.stringify({ ...settings, index: position.current }));
      } catch { setSaved(false); }
    };
    if (!playing) persist();
    window.addEventListener("pagehide", persist);
    return () => { window.removeEventListener("pagehide", persist); persist(); };
  }, [ready, settings, playing, playing ? 0 : tick]);

  useEffect(() => {
    if (!playing) return;
    const origin = position.current;
    const start = performance.now();
    let frame = 0;
    function advance(now: number) {
      position.current = Math.min(end, origin + Math.round(Math.max(0, now - start) * speed * HZ / 1000));
      setIndex(position.current);
      if (position.current >= end) setPlaying(false);
      else frame = requestAnimationFrame(advance);
    }
    frame = requestAnimationFrame(advance);
    const pauseHidden = () => { if (document.hidden) setPlaying(false); };
    document.addEventListener("visibilitychange", pauseHidden);
    return () => { cancelAnimationFrame(frame); document.removeEventListener("visibilitychange", pauseHidden); };
  }, [playing, speed, end]);

  function stop(i = 0) {
    setPlaying(false);
    position.current = i;
    setIndex(i);
  }
  function seek(i: number) {
    const target = Math.max(0, Math.min(i, end));
    stop(target);
    if (linked && result) {
      const timestamp = result.trajectory[0].time_s + target / HZ;
      if (timestamp <= result.trajectory[result.trajectory.length - 1].time_s) setTime(timestamp);
    }
  }

  function importFit() {
    if (!fit || !result) return;
    const elapsed = time - result.trajectory[0].time_s;
    stop(Math.round(Math.min(fit.params.duration, Math.max(0, elapsed)) * HZ));
    configure(prev => ({ ...prev, model: fit.model, params: fit.params, source: fit.id }));
    if (requested) {
      window.history.replaceState(null, "", window.location.pathname);
      requestFit(false);
    }
  }

  useEffect(() => {
    if (requested && fit) importFit();
  }, [requested, fit]);

  function update(patch: Partial<Settings>) {
    configure(prev => ({ ...prev, ...patch }));
  }
  const dampingAvailable = compare || model === "damped" || plot === "delta";
  return <section className={styles.simulator} aria-label="Pendulum simulator">
    <div className={styles.heading}>
      <h1>{source ? "Counterfactual simulation" : "Theoretical simulation"}</h1>
      {fit && <button className="secondary" onClick={importFit}>{linked ? "Restore fitted model" : "Use fitted model"}</button>}
      {source && <button className="secondary" onClick={() => { stop(); configure(initial); }}>Standalone</button>}
    </div>
    {!saved && <p role="status">Browser storage unavailable. Settings may be lost on reload.</p>}
    {linked && fit && <p className={styles.notice}>Original fit · {name} · {fit.status.replaceAll("_", " ")} · {fit.model} · k = {fit.k.toPrecision(5)} s⁻² ·
      {" "}θ₀ = {fit.params.theta0.toFixed(4)} rad · ω₀ = {fit.params.velocity0.toFixed(4)} rad/s · c = {fit.params.damping.toFixed(4)} s⁻¹.
      {" "}Starting values assume g = 9.81 m/s² and L = g/k. Neither is independently measured. Edits leave the report unchanged.</p>}
    {source && !linked && <p className={styles.notice}>The original report is no longer active. These are saved simulation settings only.</p>}
    {(result || requested) && !fit && <p className={styles.notice}>No compatible fit available. The simulator can run independently.</p>}

    <div className={styles.workbench}>
      <div className={styles.scene} id="pendulum">
        <div className={styles.models}>
          <div className={styles.switches} role="group" aria-label="Primary model">
            {MODELS.map(m => <button aria-pressed={model === m} key={m} onClick={() => update({ model: m })}>
              <i style={{ background: INK[m] }}/>{labels[m]}</button>)}
          </div>
          <label><input type="checkbox" checked={compare} onChange={() => update({ compare: !compare })}/>Compare models</label>
          <label><input type="checkbox" checked={history} onChange={() => update({ history: !history })}/>Trail</label>
        </div>
        <div className={styles.stage}>
          <div className={styles.instrument}>
            <span>θ <b>{(angle / RAD).toFixed(2)}°</b></span>
            <span>ω <b>{omega.toFixed(3)}</b> rad/s</span>
          </div>
          <Pendulum {...view} history={history}/>
          <div className={styles.equation}>
            <b style={{ color: INK[model] }}>θ̈ = {rhs[model]}</b>
            <span>k = g/L = {(params.gravity / params.length).toPrecision(4)} s⁻²</span>
          </div>
        </div>
        <div className={styles.playback}>
          <button aria-label={playing ? "Pause simulation" : "Play simulation"} onClick={() => {
            if (tick >= end) stop();
            setPlaying(!playing);
          }}><Icon name={playing ? "pause" : "play"}/></button>
          <button aria-label="Reset simulation" title="Return to the initial state" onClick={() => seek(0)}><Icon name="reset"/></button>
          <output>{delta} s</output>
          <input type="range" min="0" max={end} value={tick} aria-label="Simulation time"
            aria-valuetext={delta + " seconds"} onChange={e => seek(e.target.valueAsNumber)}/>
          <select aria-label="Playback speed" value={speed} onChange={e => update({ speed: Number(e.target.value) })}>
            {speeds.map(s => <option key={s} value={s}>{s}×</option>)}
          </select>
        </div>
      </div>
      <aside className={styles.parameters} aria-label="Simulation parameters" id="parameters">
        <div className={styles.bar}><h2>Parameters</h2><button onClick={() => { stop(); configure(initial); }}>Defaults</button></div>
        <div className={styles.fields}>{fields.map(field => {
          const [key] = field;
          return <Parameter key={key} field={field} value={params[key]} disabled={key === "damping" && !dampingAvailable}
            change={value => { stop(); update({ params: { ...params, [key]: value } }); }}/>;
        })}</div>
        <a className={styles.jump} href="#pendulum">Back to pendulum ↑</a>
      </aside>
      <div className={styles.time}>
        <a className={styles.jump} href="#parameters">Edit parameters ↓</a>
        <div className={styles.bar}>
          <h2>Time series</h2>
          <div className={styles.switches} role="group" aria-label="Time series">
            {(Object.keys(PLOTS) as Plot[]).map(p => <button key={p} aria-pressed={p === plot}
              onClick={() => update({ plot: p })}>{PLOTS[p]}</button>)}
          </div>
        </div>
        {plot === "delta" && <small>Each alternative angle minus the {model} angle at the same time.</small>}
        <Graph {...view} axis={plot} seek={seek}/>
      </div>
      <div className={styles.phase}>
        <div className={styles.bar}><h2>Phase space</h2><span>θ (rad) →</span></div>
        <Graph {...view} axis="phase" seek={seek}/>
      </div>
    </div>
    <p className={styles.caption}>Select a point on either graph to inspect the same instant. All models share θ₀, ω₀ and k.
      Only the damped model uses c. The linear approximation requires small angles.
      {" "}The drawing scales to the link. Graphs use unwrapped angles. RK4 · {HZ} samples/s.</p>
  </section>;
}
