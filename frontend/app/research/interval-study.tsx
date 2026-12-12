"use client";

import { useState, type PointerEvent } from "react";
import { Icon } from "../../components/instruments";
import source from "./intervals.json";
import s from "./research.module.css";

type Trial = (typeof source)[number];
type Method = "envelope" | "jackknife" | "hac";

const families = ["linear", "ideal", "damped"].map(model => ({
  model, rows: source.filter(t => t.model === model).sort((a, b) => a.k - b.k),
}));
const trials = families.flatMap(group => group.rows);
const methods = [
  ["hac", "HAC", "Approximate covariance for the forecast equation, allowing for correlated residuals."],
  ["jackknife", "Block refit", "Refit the forecast equation after leaving out one consecutive block of observations at a time."],
  ["envelope", "Envelope", "Combine the block-refit intervals for all admissible equations into one range."],
] as const;
const contains = (row: Trial, key: Method) => row[key][0] <= row.k && row.k <= row[key][1];

function summarize(key: Method) {
  const widths = trials.map(t => t[key][1] - t[key][0]).sort((a, b) => a - b);
  const mid = Math.floor(widths.length / 2);
  const median = (widths[mid] + widths[widths.length - 1 - mid]) / 2;
  return { count: trials.filter(t => contains(t, key)).length, median };
}

const x = (i: number) => (i + .5) * 5;
const y = (k: number) => +(240 - k * 10).toFixed(3);

function marks(key: Method) {
  let bars = "", misses = "", truth = "";
  trials.forEach((trial, i) => {
    const [lo, hi] = trial[key];
    const line = "M" + x(i) + " " + y(lo) + "V" + y(hi);
    if (contains(trial, key)) {
      bars += line;
      truth += "M" + x(i) + " " + y(trial.k) + "h.01";
    } else {
      misses += line + "M" + x(i) + " " + y(trial.k) + "m-2.4 -2.4l4.8 4.8m0 -4.8l-4.8 4.8";
    }
  });
  return { bars, misses, truth };
}

const studies = methods.map(([key, label, description]) => ({
  key, label, description, ...summarize(key), ...marks(key),
}));

export default function IntervalStudy() {
  const [method, selectMethod] = useState<Method>("envelope");
  const [index, selectTrial] = useState(() => trials.findIndex(t => !contains(t, "envelope")));
  const study = studies.find(item => item.key === method)!;
  const trial = trials[index];
  const [lo, hi] = trial[method];
  const covered = contains(trial, method);
  function inspect(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const position = Math.floor((event.clientX - box.left) / box.width * trials.length);
    selectTrial(Math.min(trials.length - 1, Math.max(0, position)));
  }
  function nextMiss() {
    const offset = trials.findIndex((_, j) => !contains(trials[(index + j + 1) % trials.length], method));
    if (offset >= 0) selectTrial((index + offset + 1) % trials.length);
  }
  return <section aria-labelledby="interval-title" className={s.study}>
    <header className={s.head}>
      <div><span className="kicker">v0.2 · Locked synthetic study</span>
        <h2 id="interval-title">Does the interval contain the true k?</h2>
      </div>
      <div role="group" aria-label="Interval method" className={s.switcher}>
        {studies.map(item => <button key={item.key} aria-pressed={item.key === method}
          onClick={() => selectMethod(item.key)}>{item.label}</button>)}
      </div>
    </header>
    <div className={s.chart}>
      <div className={s.figure}>
        <div className={s.legend}>
          <span>k (s⁻²)</span><span>● True k</span><span>┃ Interval</span><span>× Miss</span>
        </div>
        <div className={s.graph} onPointerDown={inspect} onPointerMove={e => {
          if (e.buttons === 1) inspect(e);
        }}>
          {[0, 6, 12, 18, 24].map(tick => <span key={tick} className={s.tick} style={{ bottom: tick / 24 * 100 + "%" }}><span>{tick}</span></span>)}
          <div className={s.groups}>{families.map(({ model, rows }) =>
            <span key={model} style={{ width: 100 * rows.length / trials.length + "%" }}><b>{model}</b></span>)}</div>
          <svg width="100%" height="100%" viewBox={`0 0 ${trials.length * 5} 240`} preserveAspectRatio="none" fill="none"
            role="img" aria-label={`${study.label} intervals cover the generating coefficient in ${study.count} of ${trials.length} paired cases. Cases are sorted by true k within each generating model.`}>
            <g strokeLinecap="round">
              <path d={study.bars} stroke="var(--lavender)" strokeWidth="3.2"/>
              <path d={study.truth} stroke="var(--ink)" strokeWidth="2.4"/>
              <path d={study.misses} stroke="var(--miss)" strokeWidth="2.1"/>
              <path d={`M${x(index)} 0V240`} stroke="var(--ink)" strokeDasharray="3 5" strokeOpacity=".7"/>
            </g>
          </svg>
          <i className={s.cursor} style={{ left: 100 * (index + .5) / trials.length + "%", bottom: 100 * trial.k / 24 + "%" }}/>
        </div>
        <div className={s.scrub}>
          <label htmlFor="study-case">Case {index + 1} / {trials.length}</label>
          <input id="study-case" type="range" min="1" max={trials.length} value={index + 1}
            onChange={e => selectTrial(Number(e.target.value) - 1)} aria-label="Inspect benchmark case"/>
          <button onClick={nextMiss}>Next miss <Icon name="arrow" size={15}/></button>
        </div>
      </div>
      <div className={s.readout} aria-live="polite" aria-atomic="true">
        <h3>Seed {trial.seed} <span data-miss={!covered}>{covered ? "Covered" : "Missed"}</span></h3>
        <dl>
          <dt>Generator</dt><dd>{trial.model}</dd>
          <dt>True k</dt><dd>{trial.k.toFixed(4)} s⁻²</dd>
          <dt>Interval (s⁻²)</dt><dd>{lo.toFixed(4)} – {hi.toFixed(4)}</dd>
          <dt>Decision</dt><dd>{trial.ambiguous ? "Ambiguous" : "Unique"}</dd>
          <dt>Forecast</dt><dd>{trial.forecast}</dd>
          <dt>Future RMSE</dt><dd>{trial.rmse.toFixed(5)} rad</dd>
        </dl>
        <p>{study.description}</p>
      </div>
    </div>
    <div className={s.summary}>
      <table>
        <caption>Matched trajectories</caption>
        <thead><tr><th>Method</th><th>Covered</th><th>Median width (s⁻²)</th></tr></thead>
        <tbody>{studies.map(row => <tr key={row.key} data-active={row.key === method}>
          <th scope="row">{row.label}</th><td>{row.count} / {trials.length}</td><td>{row.median.toFixed(3)}</td>
        </tr>)}</tbody>
      </table>
      <p>Of 180 trajectories generated by the three candidate models, 124 received intervals from all three methods.
        Each column is one case, sorted by true k within each model. The envelope covers more cases at the cost of wider intervals.
        Coverage here describes this synthetic sample.</p>
    </div>
  </section>;
}
