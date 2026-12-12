import { useMemo } from "react";
import type { SavedExperiment } from "../../components/experiment-store";
import { human, measured } from "../../components/scientific-lens";
import styles from "./library.module.css";

// Plot only measured samples. Unequal frame rates and gaps need no interpolation.
function traces(records: SavedExperiment[]) {
  const series = records.map(({data}) => {
    const first = data.trajectory[0]?.time_s;
    return data.trajectory.flatMap(row => row.theta_rad === null ? [] :
      [{t: row.time_s - first, angle: row.theta_rad}]);
  });
  const duration = Math.max(...records.map(({data}) =>
    (data.trajectory.at(-1)?.time_s ?? 0) - (data.trajectory[0]?.time_s ?? 0)));
  const points = series.flat();
  if (!points.length || duration <= 0) return null;
  const peak = Math.max(0.001, ...points.map(point => Math.abs(point.angle)));
  const paths = series.map(samples => samples.map(({ t, angle }) =>
    `M${(600 * t / duration).toFixed(2)} ${(74 - 74 * angle / peak).toFixed(2)}v0`).join(""));
  return {duration, peak, paths};
}

function Observations({records}: {records: SavedExperiment[]}) {
  const plot = useMemo(() => traces(records), [records]);
  if (!plot) return <p>No observed angle series to plot.</p>;
  return <figure className={styles.plot}>
    <figcaption>Observed angle <span>θ / rad</span></figcaption>
    <div className={styles.axes}>
      <div><span>{plot.peak.toFixed(3)}</span><span>0</span><span>−{plot.peak.toFixed(3)}</span></div>
      <svg role="img" aria-label="Tracked angles in radians against elapsed seconds" viewBox="0 0 600 148" preserveAspectRatio="none">
        <path d="M0 0h600M0 74h600M0 148h600M0 0v148M150 0v148M300 0v148M450 0v148M600 0v148" stroke="var(--line)" fill="none"/>
        {plot.paths.map((d, i) => <path key={records[i].id} d={d} stroke={i ? "#f9c88e" : "var(--lavender)"}
          strokeWidth={i === 0 && records.length === 2 ? 5 : 2.75} vectorEffect="non-scaling-stroke" strokeLinecap="round" fill="none"/>)}
      </svg>
      <div><span>0</span><span>Elapsed time / s</span><span>{plot.duration.toFixed(2)}</span></div>
    </div>
    <div className={styles.legend}>
      {records.map(({id, name, data}) =>
        <span key={id}>{name} · {data.trajectory.filter(row => row.theta_rad !== null).length}/{data.trajectory.length} observed</span>)}
    </div>
  </figure>;
}

function summary({ data: { report }, synthetic }: SavedExperiment) {
  const { scientific_decision: decision, parameters, forecast_model, evaluation, input } = report;
  return {
    "Input": synthetic ? "Synthetic example" : "Unverified upload",
    "Pivot (px)": input.pivot_px.join(", "),
    "Model decision": human(decision.model_status),
    "Forecast model": forecast_model ? human(forecast_model) : "Withheld",
    "k (s⁻²)": measured(parameters.k, 4),
    "c (s⁻¹)": forecast_model === "damped" ? measured(parameters.damping, 4) : "Not fitted",
    "Held-out RMSE (rad)": measured(evaluation.future_observed_rmse_rad, 5),
    "Paired future frames": `${evaluation.future_observed_count} / ${evaluation.future_frame_count}`,
    "Clock": human(decision.clock),
    "Geometry": human(decision.geometry),
  };
}

export function ReportComparison({ records }: { records: SavedExperiment[] }) {
  const values = records.map(summary);
  const sameInput = records.length === 2 && records[0].data.report.input.sha256 === records[1].data.report.input.sha256;
  return <>
    <Observations records={records}/>
    {sameInput && <p>Both reports use the same video. These runs are not independent trials.</p>}
    <table className={styles.measurements} aria-label={records.length === 2 ? "Experiment comparison" : "Report summary"}>
      {records.length === 2 && <thead><tr><th scope="col">Measure</th>
        {records.map(item => <th scope="col" key={item.id}>{item.name}</th>)}
      </tr></thead>}
      <tbody>
        {(Object.keys(values[0]) as (keyof ReturnType<typeof summary>)[]).map(key => <tr key={key}>
          <th scope="row">{key}</th>
          {values.map((value, i) => <td key={records[i].id}>{value[key]}</td>)}
        </tr>)}
      </tbody>
    </table>
    <p>Each fit depends on its equation, clock and camera geometry. RMSE covers paired future frames only.
      Reopen a report to inspect its uncertainty and diagnostics.</p>
  </>;
}
