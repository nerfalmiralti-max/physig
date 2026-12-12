import { useMemo, type PointerEvent } from "react";
import { HZ, MODELS, type Model } from "./dynamics";
import { INK, type View } from "./pendulum";
import styles from "./simulation.module.css";

export const PLOTS = {
  theta: "Angle",
  omega: "Velocity",
  delta: "Difference",
};
export type Plot = keyof typeof PLOTS;
type Axis = Plot | "phase";
const units = { theta: "θ · rad", omega: "ω · rad/s", delta: "Δθ · rad", phase: "ω · rad/s" };
const tick = (v: number) => Number(v.toPrecision(3)).toString();
const dashes = { linear: "6 4", ideal: "3 3", damped: "8 3 2 3" };

function axes({ runs, visible, model }: Omit<View, "index">, axis: Axis) {
  const phase = axis === "phase";
  const difference = axis === "delta";
  const models = difference ? MODELS.filter(m => m !== model) : visible;
  const n = runs[model].theta.length - 1;
  const x = (m: Model, i: number) => phase ? runs[m].theta[i] : i / HZ;
  const y = (m: Model, i: number) => difference ? runs[m].theta[i] - runs[model].theta[i]
    : phase || axis === "omega" ? runs[m].omega[i] : runs[m].theta[i];
  let top = 0, right = 0;
  for (const m of models) {
    for (let i = 0; i <= n; i++) {
      top = Math.max(top, Math.abs(y(m, i)));
      right = Math.max(right, Math.abs(x(m, i)));
    }
  }
  top = top || 1;
  right = right || 1;
  const left = phase ? -right : 0;
  const px = (m: Model, i: number) => 100 * (x(m, i) - left) / (right - left);
  const py = (m: Model, i: number) => 50 - 50 * y(m, i) / top;
  const traces = models.map(m => {
    const path: string[] = [];
    const stride = Math.ceil(n / 1800);
    const append = (i: number) => path.push(px(m, i).toFixed(3) + "," + py(m, i).toFixed(3));
    for (let i = 0; i < n; i += stride) append(i);
    append(n);
    return { m, path: path.join(" ") };
  });
  return { traces, n, top, right, left, px, py, y };
}

type Props = View & { axis: Axis; seek: (i: number) => void };
export function Graph({ runs, visible, index, model, axis, seek }: Props) {
  const phase = axis === "phase";
  const grid = useMemo(() => axes({ runs, visible, model }, axis), [runs, visible, model, axis]);
  const { traces, n, top, left, right, px, py, y } = grid;
  function inspect(e: PointerEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - box.left;
    if (!phase) return seek(Math.round(n * x / box.width));
    const v = e.clientY - box.top;
    let nearest = 0;
    let distance = Infinity;
    // Phase intersections can have more than one timestamp. Pick the closest drawn state.
    for (const { m } of traces) {
      for (let i = 0; i <= n; i++) {
        const d = (x - px(m, i) * box.width / 100) ** 2 + (v - py(m, i) * box.height / 100) ** 2;
        if (d < distance) { distance = d; nearest = i; }
      }
    }
    seek(nearest);
  }
  return <div className={styles.graph}>
    <div className={styles.legend}>
      <span>{units[axis]}</span>
      {traces.map(({ m }) => <span key={m} style={{ color: INK[m] }}>{m} {y(m, index).toFixed(3)}</span>)}
    </div>
    <div className={styles.plot} role="slider" tabIndex={0} aria-label={phase ? "Phase space" : PLOTS[axis]}
      aria-valuemin={0} aria-valuemax={n / HZ} aria-valuenow={index / HZ} aria-valuetext={`${(index / HZ).toFixed(3)} seconds`}
      onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); inspect(e); }}
      onPointerMove={e => { if (e.currentTarget.hasPointerCapture(e.pointerId)) inspect(e); }}
      onKeyDown={e => {
        const next: Record<string, number> = { ArrowRight: index + 1, ArrowLeft: index - 1,
          ArrowUp: index + 1, ArrowDown: index - 1, Home: 0, End: n, PageUp: index + HZ, PageDown: index - HZ };
        if (Object.hasOwn(next, e.key)) { e.preventDefault(); seek(next[e.key]); }
      }}>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 0H100V100H0ZM0 25H100M0 75H100M25 0V100M75 0V100" stroke="#ffffff1a"
          vectorEffect="non-scaling-stroke" fill="none"/>
        <path d="M0 50H100M50 0V100" vectorEffect="non-scaling-stroke" stroke="#ffffff38"/>
        {traces.map(({ m, path }) => <polyline key={m} points={path} stroke={INK[m]} fill="none"
          strokeWidth={m === model ? 2 : 1.5} strokeDasharray={m === model ? undefined : dashes[m]}
          vectorEffect="non-scaling-stroke" strokeLinejoin="round"/>)}
        {!phase && <path d={`M${index / n * 100} 0v100`} stroke="#f4edff" vectorEffect="non-scaling-stroke"/>}
      </svg>
      {traces.map(({ m }) => <i key={m} style={{ left: px(m, index) + "%", top: py(m, index) + "%", background: INK[m] }}/>)}
      {[top, 0, -top].map((v, i) => <span key={i} style={{ top: i * 50 + "%" }}>{tick(v)}</span>)}
      {(phase ? [0, .5, 1] : [0, .25, .5, .75, 1]).map(ratio =>
        <small key={ratio} style={{ left: ratio * 100 + "%" }}>{tick(left + (right - left) * ratio)}{phase ? "" : "s"}</small>)}
    </div>
  </div>;
}
