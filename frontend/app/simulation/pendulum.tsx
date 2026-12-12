import { memo, useId } from "react";
import { HZ, RAD, type Model, type Runs } from "./dynamics";

export const INK = { linear: "#f7be78", ideal: "#70d7d5", damped: "#ba9eff" };
export type View = { runs: Runs; model: Model; visible: readonly Model[]; index: number };

const arm = 224;
const point = (a: number, radius = arm) => [+(radius * Math.sin(a)).toFixed(5), +(radius * Math.cos(a)).toFixed(5)];
const arc = (a: number, b: number, radius = arm) =>
  `M${point(a, radius)} A${radius} ${radius} 0 ${Math.abs(b - a) > Math.PI ? 1 : 0} ${b < a ? 1 : 0} ${point(b, radius)}`;

const Scale = memo(function Scale({ extent, id }: { extent: number; id: string }) {
  return <>
    <defs>
      <radialGradient id={id} cx=".32" cy=".24" r=".82">
        <stop stopColor="white"/><stop offset=".15" stopColor="#eeeafb"/>
        <stop offset=".4" stopColor="#b8adce"/><stop offset=".67" stopColor="#5c536e"/>
        <stop offset=".85" stopColor="#2a2539"/><stop offset="1" stopColor="#d0bff7"/>
      </radialGradient>
    </defs>
    <path d="M0 0V249" stroke="#a8a3bc" strokeDasharray="3 5" opacity=".65"/>
    <path d="M-5 224h10" stroke="#dedbee"/>
    {extent === 180 ? <circle r={arm + 30} stroke="#554e66" fill="none"/> :
      <path d={arc(-extent * RAD, extent * RAD, arm + 30)} stroke="#554e66" fill="none"/>}
    {Array.from({ length: 2 * extent / 3 + (extent === 180 ? 0 : 1) }, (_, i) => {
      const degree = i * 3 - extent;
      const a = degree * RAD;
      const [x, y] = point(a, arm + 61);
      return <g key={degree}>
        <path d={`M${point(a, arm + 30)} L${point(a, arm + (degree % 15 === 0 ? 41 : 35))}`}
          stroke={degree % 15 ? "#655d77" : "#afa5c5"}/>
        {degree % 30 === 0 && <text x={x} y={y} fontSize={extent === 180 ? 19 : 15} fill="#b5afc6"
          fontFamily="var(--mono)" textAnchor="middle" dominantBaseline="middle">{degree === -180 ? "±180" : degree}°</text>}
      </g>;
    })}
  </>;
});

export function Pendulum({ runs, model, visible, index, history }: View & { history: boolean }) {
  const id = useId();
  const { theta, min, max } = runs[model];
  const angle = theta[index];
  const principal = Math.atan2(Math.sin(angle), Math.cos(angle));
  const largest = Math.max(...visible.map(m => Math.max(Math.abs(runs[m].min), Math.abs(runs[m].max))));
  const extent = largest <= Math.PI / 2 ? 90 : 180;
  const [x, y] = point(angle);
  const [tx, ty] = point(principal / 2, 104);
  return <svg viewBox={extent === 90 ? "-322 -39 644 352" : "-325 -317 650 634"} role="img"
    aria-label="Fixed pivot, simulated bob, displacement from the downward vertical and angular scale in degrees">
    <Scale extent={extent} id={id}/>
    <g fill="none" stroke={INK[model]} strokeWidth="2" opacity=".8">
      {max - min >= 2 * Math.PI ? <circle r={arm}/> : <path d={arc(min, max)}/>}
    </g>
    <path d={arc(0, principal, 78) + " L0 0Z"} fill={INK[model]} opacity=".13"/>
    <path d={arc(0, principal, 78)} fill="none" stroke={INK[model]} strokeWidth="1.7"/>
    {Math.abs(principal) > .24 && <text x={tx} y={ty} textAnchor="middle" dominantBaseline="middle"
      fontSize="20" fill={INK[model]}>θ</text>}
    {history && Array.from({ length: 8 }, (_, i) => {
      const sample = index - (i + 1) * (HZ / 12);
      if (sample < 0) return null;
      const [sx, sy] = point(theta[sample]);
      return <circle key={i} cx={sx} cy={sy} r={10 - i} fill={INK[model]} opacity={.36 - .04 * i}/>;
    })}
    {visible.filter(m => m !== model).map(m => {
      const [bx, by] = point(runs[m].theta[index]);
      return <g key={m} stroke={INK[m]} strokeWidth="2">
        <path d={`M0 0L${bx} ${by}`} strokeDasharray="5 5" opacity=".75"/>
        <circle cx={bx} cy={by} r="18" fill={INK[m]} fillOpacity=".2"/>
      </g>;
    })}
    <path d={`M0 0L${x} ${y}`} stroke="#e5dafc" strokeWidth="2.5"/>
    <path d="M-27 -17h54l-6 5h-42ZM-6 -12h12L4 0h-8Z" fill="#a39cb5"/>
    <circle r="6" fill="#413a53" stroke="#d9d5e4" strokeWidth="1.5"/><circle r="2" fill="#fff"/>
    <g transform={`translate(${x} ${y})`}>
      <circle r="28" fill={`url(#${id})`} stroke={INK[model]} strokeWidth="1.3"/>
      <ellipse cx="-5" cy="-15" rx="13" ry="6" transform="rotate(-27)" fill="#fff" opacity=".44"/>
      <path d="M-18 16Q0 32 18 16" stroke={INK[model]} fill="none" opacity=".48"/>
    </g>
  </svg>;
}
