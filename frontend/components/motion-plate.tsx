"use client";

import { memo, useEffect, useId, useMemo, useRef, useState } from "react";
import type { CSSProperties, PointerEvent } from "react";
import "./motion-plate.css";

const HZ = 120;
const DURATION = 8;
const FORECAST_START = 4;
const GRAVITY = 9.81;
const RAD = Math.PI / 180;
const PIVOT_X = 305;
const PIVOT_Y = 24;
const ARM = 219;
const stages = [
  { time: 0, title: "Motion", note: "Release from rest in a uniform gravitational field." },
  { time: 0.8, title: "Observation points", note: "Sample the simulated bob at 8 Hz and round each angle to 1°." },
  { time: 1.7, title: "Angular trace", note: "Each sample on the arc maps to its angle at the same time below." },
  { time: 2.7, title: "Candidate equations", note: "θ̈ = −kθ  ·  θ̈ = −k sin θ  ·  θ̈ = −k sin θ − cθ̇" },
  { time: 4, title: "Prediction", note: "Compare the dashed ideal-model forecast with later simulated samples." },
  { time: 5.6, title: "Length sensitivity", note: "Shading spans 9 forecasts with lengths from 0.95 to 1.05 m." },
] as const;

type State = { theta: number; omega: number };

// Symplectic velocity Verlet for an ideal, planar pendulum on a massless 1 m link.
function integrate(initial: State, length: number, seconds: number) {
  const result = new Float64Array(Math.round(seconds * HZ) + 1);
  result[0] = initial.theta;
  let forecastOmega = initial.omega;
  let { theta, omega } = initial;
  let acceleration = -GRAVITY / length * Math.sin(theta);
  for (let i = 0; i < result.length - 1; i++) {
    omega += acceleration / (2 * HZ);
    theta += omega / HZ;
    acceleration = -GRAVITY / length * Math.sin(theta);
    omega += acceleration / (2 * HZ);
    result[i + 1] = theta;
    if (i + 1 === FORECAST_START * HZ) forecastOmega = omega;
  }
  return { angles: result, forecastOmega };
}

function point(theta: number, radius = ARM) {
  // Stabilize SVG projection across server and browser math libraries.
  return { x: +(PIVOT_X + radius * Math.sin(theta)).toFixed(5), y: +(PIVOT_Y + radius * Math.cos(theta)).toFixed(5) };
}

function arc(radius: number, start: number, end: number) {
  const a = point(start, radius);
  const b = point(end, radius);
  return `M${a.x} ${a.y} A${radius} ${radius} 0 0 ${end < start ? 1 : 0} ${b.x} ${b.y}`;
}

const graph = { left: 32, right: 578, center: 31, halfHeight: 23 };
const gx = (time: number) => graph.left + (graph.right - graph.left) * time / DURATION;
const gy = (theta: number, range: number) => graph.center - graph.halfHeight * theta / range;
const svgPoint = (x: number, y: number) => x.toFixed(2) + "," + y.toFixed(2);

function study(angle: number) {
  const range = (angle + 1) * RAD;
  const { angles: states, forecastOmega } = integrate({ theta: angle * RAD, omega: 0 }, 1, DURATION);
  // Start every forecast at the same known state. Only length varies.
  const start = { theta: states[FORECAST_START * HZ], omega: forecastOmega };
  // Retain only the plotted samples of the envelope, one trial at a time.
  const high = new Float64Array((states.length - 1 - FORECAST_START * HZ) / 4 + 1).fill(-Infinity);
  const low = new Float64Array(high.length).fill(Infinity);
  const middle = new Float64Array(high.length);
  for (let i = 0; i < 9; i++) {
    const run = integrate(start, 0.95 + i * 0.0125, DURATION - FORECAST_START).angles;
    for (let j = 0; j < run.length; j += 4) {
      if (i === 4) middle[j / 4] = run[j];
      high[j / 4] = Math.max(high[j / 4], run[j]);
      low[j / 4] = Math.min(low[j / 4], run[j]);
    }
  }
  const reference: string[] = [];
  const forecast: string[] = [];
  const upper: string[] = [];
  const lower: string[] = [];
  for (let i = 0; i < states.length; i += 4) {
    const x = gx(i / HZ);
    reference.push(svgPoint(x, gy(states[i], range)));
    const j = (i - FORECAST_START * HZ) / 4;
    if (j < 0) continue;
    forecast.push(svgPoint(x, gy(middle[j], range)));
    upper.push(svgPoint(x, gy(high[j], range)));
    lower.push(svgPoint(x, gy(low[j], range)));
  }
  const samples = Array.from({ length: DURATION * 8 + 1 }, (_, index) => {
    const time = index / 8;
    const theta = Math.round(states[index * (HZ / 8)] / RAD) * RAD;
    return { time, theta, x: gx(time), y: gy(theta, range), spatial: point(theta) };
  });
  return { states, range, samples, reference: reference.join(" "), forecast: forecast.join(" "), band: upper.concat(lower.reverse()).join(" ") };
}

type Study = ReturnType<typeof study>;

const Sphere = memo(function Sphere({ id }: { id: string }) {
  return <defs>
    <radialGradient id={id + "silk"} cx="33%" cy="23%" r="82%">
      <stop stopColor="#fffffe"/><stop offset=".14" stopColor="#e6e3f4"/>
      <stop offset=".32" stopColor="#c2c7e9"/><stop offset=".5" stopColor="#797fac"/>
      <stop offset=".69" stopColor="#393c68"/><stop offset=".84" stopColor="#171833"/>
      <stop offset=".92" stopColor="#38365e"/><stop offset="1" stopColor="#b5a8dc"/>
    </radialGradient>
    <radialGradient id={id + "reflex"} cx="31%" cy="20%" r="74%">
      <stop stopColor="#fff"/><stop offset=".55" stopColor="#ddd4ff"/>
      <stop offset="1" stopColor="#b7a7e4" stopOpacity="0"/>
    </radialGradient>
    <radialGradient id={id + "halo"}>
      <stop stopColor="#c5b2fa" stopOpacity=".17"/><stop offset="1" stopColor="#9577df" stopOpacity="0"/>
    </radialGradient>
    <linearGradient id={id + "rim"} x1="0" y1="0" x2=".7" y2="1">
      <stop stopColor="#f9f9ff"/><stop offset=".57" stopColor="#9b91cc"/>
      <stop offset=".8" stopColor="#352a63"/><stop offset="1" stopColor="#c5b7ff"/>
    </linearGradient>
    <linearGradient id={id + "mount"} x2="0" y2="1">
      <stop stopColor="#f5edf9"/><stop offset=".36" stopColor="#b0a6c5"/>
      <stop offset="1" stopColor="#443f52"/>
    </linearGradient>
    <g id={id + "ball"}>
      <circle r="28" fill={`url(#${id}silk)`} stroke={`url(#${id}rim)`} strokeWidth="1.2"/>
      <ellipse cx="-7" cy="-14" rx="14" ry="5.6" transform="rotate(-32 -7 -14)" fill={`url(#${id}reflex)`} opacity=".56"/>
      <path d="M-21 14 C-11 30 11 30 22 13" fill="none" stroke="#c8b9ff" strokeOpacity=".55" strokeWidth="1"/>
      <path d="M-16 -17 Q-9 -24 1 -23" stroke="#fff" strokeLinecap="round" strokeWidth="1.7" opacity=".85" fill="none"/>
    </g>
  </defs>;
});

const Graticule = memo(function Graticule({ id, angle }: { id: string; angle: number }) {
  const ticks = (major: boolean) => Array.from({length: 61}, (_, i) => {
    const degrees = -60 + i * 2;
    if ((degrees % 10 === 0) !== major) return "";
    const a = point(degrees * RAD, ARM + 32);
    const b = point(degrees * RAD, ARM + (major ? 41 : 36));
    return `M${a.x} ${a.y}L${b.x} ${b.y}`;
  }).join("");
  return <g className="mp-graticule">
    <path d={`M${PIVOT_X} ${PIVOT_Y + 4}V270`} stroke="#b2a3c6" opacity=".43" strokeDasharray="3 5"/>
    <path d={arc(ARM, -60 * RAD, 60 * RAD)} stroke="#92839e" opacity=".46" fill="none" strokeDasharray="2 5"/>
    <path d={arc(ARM, -angle * RAD, angle * RAD)} stroke="#b28bff" opacity=".8" fill="none" strokeWidth="1.35"/>
    <path d={arc(ARM + 32, -61 * RAD, 61 * RAD)} stroke="#8f819f" opacity=".38" fill="none"/>
    <path d={ticks(false)} stroke="#b0a5d6" opacity=".44"/>
    <path d={ticks(true)} stroke="#c7bdf1" opacity=".86" strokeWidth="1.25"/>
    <g className="mp-svg-note">
      <text x="305" y="303" textAnchor="middle">0°</text>
      <text x="166" y="267" textAnchor="middle">−30°</text>
      <text x="444" y="267" textAnchor="middle">+30°</text>
      <path d="M65 24v219m-4-215 8-8m-8 227 8-8m4-215h45m-45 219h45" fill="none" stroke="#8e819c" opacity=".6"/>
      <text x="54" y="136" textAnchor="middle" transform="rotate(-90 54 136)">L = 1.00 m</text>
      <path d="M319 22h39l12-10h40" fill="none" stroke="#948b9f" opacity=".6"/>
      <text x="416" y="16">Fixed pivot</text>
    </g>
    <path d="M282 12h46l-5 4h-36z" fill={`url(#${id}mount)`}/>
    <path d="M298 15h14l-3.5 8h-7z" fill={`url(#${id}mount)`}/>
  </g>;
});

function Pendulum({ data, time, angle, stage, id }: { data: Study; time: number; angle: number; stage: number; id: string }) {
  const index = Math.round(time * HZ);
  const theta = data.states[index];
  const bob = point(theta);
  const label = point(theta / 2, 88);
  const sampleIndex = Math.floor(time * 8);
  const recent = data.samples.slice(Math.max(0, sampleIndex - 10), sampleIndex + 1);
  return <svg className="mp-scene" viewBox="30 0 550 314" role="img" aria-label="Simulated pendulum with a fixed pivot, angular scale and recent motion trail">
    <Sphere id={id}/>
    <Graticule id={id} angle={angle}/>
    {stage >= 1 && <path d={recent.map(s => `M${s.spatial.x} ${s.spatial.y}h.01`).join("")}
      fill="none" stroke="#ded7ff" strokeWidth="4" strokeLinecap="round"/>}
    <path d={`M${PIVOT_X} ${PIVOT_Y} L${point(0, 65).x} ${point(0, 65).y} ${arc(65, 0, theta).replace(/^M[^A]+/, "")}Z`} fill="#b29ae2" opacity=".09"/>
    <path d={arc(65, 0, theta)} fill="none" stroke="#ba9ae8" strokeWidth="1.2"/>
    {Math.abs(theta) > 0.15 && <text className="mp-theta" x={label.x} y={label.y} textAnchor="middle">θ</text>}
    <path d={`M${PIVOT_X} ${PIVOT_Y} L${bob.x} ${bob.y}`} stroke="#e1ddfa" strokeWidth="1.65" />
    <circle cx={PIVOT_X} cy={PIVOT_Y} r="4.8" fill="#58505f" stroke="#c9c1d1" strokeWidth=".9"/>
    <circle cx={PIVOT_X - .4} cy={PIVOT_Y - .6} r="1.8" fill="#f6eefe"/>
    <g transform={`translate(${bob.x} ${bob.y})`}>
      <circle r="56" fill={`url(#${id}halo)`}/>
      <use href={`#${id}ball`}/>
    </g>
  </svg>;
}

const ChartPaths = memo(function ChartPaths({ data, id }: { data: Study; id: string }) {
  return <>
    <g className="mp-grid">
      {[0, 2, 4, 6, 8].map(t => <g key={t}>
        <path d={`M${gx(t)} 7v49`}/>
        <text x={gx(t)} y="70" textAnchor="middle">{t} s</text>
      </g>)}
      <path d={`M${graph.left} ${graph.center}H${graph.right}`}/>
      <text x="22" y={graph.center + 3} textAnchor="end">0°</text>
    </g>
    <polyline points={data.reference} fill="none" stroke="#9687af" strokeWidth="1.2" opacity=".55"/>
    <g className="mp-band"><polygon points={data.band} fill="#b99af6" opacity=".33"/></g>
    <polyline className="mp-forecast" points={data.forecast} fill="none" stroke="#ece0ff" strokeWidth="1.8" strokeDasharray="4 3"/>
    <g clipPath={`url(#${id}seen)`}>
      <polyline points={data.reference} fill="none" stroke="#bd92ff" strokeWidth="1.8"/>
    </g>
    <g className="mp-graph-samples" clipPath={`url(#${id}samples)`}>
      <path d={data.samples.map(s => "M"+svgPoint(s.x,s.y)+"h.01").join("")} fill="none" stroke="#cfabfc" strokeWidth="3.8" strokeLinecap="round"/>
    </g>
  </>;
});

function Trace({ data, time, stage, id, seek }: { data: Study; time: number; stage: number; id: string; seek: (t: number) => void }) {
  const current = data.states[Math.round(time * HZ)];
  const x = gx(time);
  function scrub(event: PointerEvent<SVGSVGElement>) {
    const svg = event.currentTarget;
    const matrix = svg.getScreenCTM();
    if (!matrix) return;
    const local = new DOMPoint(event.clientX, event.clientY).matrixTransform(matrix.inverse());
    seek(Math.max(0, Math.min(DURATION, (local.x - graph.left) * DURATION / (graph.right - graph.left))));
  }
  return <div className="mp-trace" data-stage={stage}>
    <div className="mp-trace-heading"><span>Angle over time</span><output>{(current / RAD).toFixed(1)}° <b>/</b> {time.toFixed(2)} s</output></div>
    <svg className="mp-chart" viewBox="0 0 600 74" role="slider" tabIndex={0} aria-label="Illustrative pendulum timeline" aria-valuemin={0} aria-valuemax={DURATION} aria-valuenow={Number(time.toFixed(2))} aria-valuetext={`${time.toFixed(2)} seconds, ${(current / RAD).toFixed(1)} degrees`}
      onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); scrub(e); }}
      onPointerMove={e => { if (e.currentTarget.hasPointerCapture(e.pointerId)) scrub(e); }}
      onKeyDown={e => {
        const step = e.shiftKey ? 0.5 : 0.1;
        const positions: Record<string, number> = { ArrowRight: time + step, ArrowUp: time + step, ArrowLeft: time - step, ArrowDown: time - step, Home: 0, End: DURATION };
        if (!(e.key in positions)) return;
        e.preventDefault();
        seek(Math.max(0, Math.min(DURATION, positions[e.key])));
      }}>
      <defs>
        <clipPath id={id + "seen"}><rect width={gx(Math.min(time, FORECAST_START))} height="60"/></clipPath>
        <clipPath id={id + "samples"}><rect width={x + 2} height="60"/></clipPath>
      </defs>
      <ChartPaths data={data} id={id}/>
      <path d={`M${x} 6v51`} stroke="#d8c9eb" strokeWidth=".9" opacity=".85"/>
      <circle cx={x} cy={gy(current, data.range)} r="3.1" fill="#eee3ff" stroke="#9a71ce" strokeWidth="1.2"/>
    </svg>
  </div>;
}

function TransportIcon({ name }: { name: "play" | "pause" | "reset" }) {
  return <svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true" fill="none">
    {name === "play" && <path d="m6 3 10.3 7L6 17z" fill="currentColor"/>}
    {name === "pause" && <path d="M6.5 4v12m7-12v12" stroke="currentColor" strokeWidth="3"/>}
    {name === "reset" && <path d="M4.2 7a6.3 6.3 0 1 1-.2 5.5M3.8 3.3v4.2H8" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>}
  </svg>;
}

export default function MotionPlate() {
  const id = useId();
  const plate = useRef<HTMLElement>(null);
  const clock = useRef(0);
  const [time, setTime] = useState(0);
  const [angle, setAngle] = useState(40);
  const [playing, setPlaying] = useState(false);
  const [visible, setVisible] = useState(false);
  const data = useMemo(() => study(angle), [angle]);
  const stage = stages.reduce((active, item, i) => time >= item.time ? i : active, 0);

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPlaying(!preference.matches);
    const respectMotion = () => { if (preference.matches) setPlaying(false); };
    preference.addEventListener("change", respectMotion);
    let onScreen = false;
    const sync = () => setVisible(onScreen && !document.hidden);
    const observer = new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; sync(); });
    if (plate.current) observer.observe(plate.current);
    document.addEventListener("visibilitychange", sync);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", sync);
      preference.removeEventListener("change", respectMotion);
    };
  }, []);

  useEffect(() => {
    if (!playing || !visible) return;
    const startTime = performance.now();
    const from = clock.current;
    let lastPaint = -Infinity;
    let frame = 0;
    const animate = (now: number) => {
      if (now - lastPaint >= 1000 / 60 - .5) {
        lastPaint = now;
        clock.current = Math.min(DURATION, from + Math.max(0, now - startTime) / 1000);
        setTime(clock.current);
      }
      if (clock.current < DURATION) frame = requestAnimationFrame(animate);
      else setPlaying(false);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [playing, visible]);

  function seek(value: number) {
    setPlaying(false);
    clock.current = value;
    setTime(value);
  }
  function toggle() {
    if (clock.current >= DURATION) {
      clock.current = 0;
      setTime(0);
    }
    setPlaying(value => !value);
  }
  return <section id="simulation" ref={plate} className="motion-plate" aria-label="Illustrative pendulum simulation">
    <div className="mp-heading"><span>Simple pendulum</span><span className="mp-mode">Illustrative simulation</span></div>
    <Pendulum data={data} angle={angle} time={time} stage={stage} id={id}/>
    <div className="mp-controls">
      <div className="mp-transport">
        <button type="button" aria-label={playing ? "Pause pendulum" : "Play pendulum"} title={playing ? "Pause pendulum" : "Play pendulum"} onClick={toggle}><TransportIcon name={playing ? "pause" : "play"}/></button>
        <button type="button" aria-label="Reset pendulum" title="Reset pendulum to its release position" onClick={() => seek(0)}><TransportIcon name="reset"/></button>
      </div>
      <label className="mp-release" htmlFor={id + "angle"}>Initial angle</label>
      <input id={id + "angle"} type="range" min="5" max="55" value={angle} aria-valuetext={`${angle} degrees`} style={{ "--mp-fill": `${(angle - 5) * 2}%` } as CSSProperties}
        onChange={e => { seek(0); setAngle(Number(e.target.value)); }}/>
      <output htmlFor={id + "angle"} className="mp-angle">{angle}°</output>
    </div>
    <Trace data={data} time={time} stage={stage} id={id} seek={seek}/>
    <div className="mp-sequence">
      <div className="mp-step-head"><span>{stages[stage].title}</span>
        <div className="mp-steps" role="group" aria-label="Motion to equation stages">
          {stages.map((item, i) => <button type="button" key={item.title} aria-label={item.title} aria-pressed={stage === i} title={item.title} onClick={() => seek(item.time)} />)}
        </div>
      </div>
      <p className={stage === 3 ? "mp-equation" : undefined}>{stages[stage].note}</p>
    </div>
  </section>;
}
