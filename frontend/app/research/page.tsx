import Link from "next/link";
import IntervalStudy from "./interval-study";
import s from "./research.module.css";

export const metadata = {
  title: "Research and validation",
  description: "Inspect synthetic pendulum benchmarks, per-case uncertainty, tracker comparisons and unresolved limitations.",
};

export default function Research() {
  return <div className={s.research}>
    <header className={s.title}>
      <div><h1>Research &amp; validation</h1>
        <p>Evidence for single-plane pendulum identification from synthetic trajectories and rendered video.</p></div>
      <Link href="#field">Physical trials pending ↓</Link>
    </header>
    <IntervalStudy/>
    <section className={s.notes} aria-label="Evaluation notes">
      <details open>
        <summary>Model identification, forecasts &amp; abstention</summary>
        <div>
          <p>The locked v0.2 run used 300 synthetic trajectories. Each candidate fit the first 60% of rows. The next 20% informed selection.
            The final 20% tested an uninterrupted forecast against the generating angles. Uploaded videos instead provide tracked observations for scoring.</p>
          <p>Of 180 in-library cases, 55 had unique decisions (54 correct), 69 were ambiguous, 52 had too few observations and 4 triggered a mismatch warning.
            Forecasts remained available in 128 cases, including those four warnings. Median future RMSE was <strong>0.00614 rad</strong> across the 128 forecasts.</p>
          <p>Of 96 cases outside the library, the residual checks flagged 71 mismatches. Twelve still received a unique incorrect interpretation, including nine with quadratic drag.
            The other 24 trajectories in the full suite tested clock or projection errors. <Link href="/docs#models">Read about the three equations →</Link></p>
          <code>docs/MODEL_MISMATCH.md · artifacts/reliability-v02-locked/summary.json</code>
        </div>
      </details>
      <details>
        <summary>Machine learning &amp; tracking benchmarks</summary>
        <div>
          <p>A linear support vector machine (SVM) trained on 4,800 synthetic patches scores proposed bob locations. Its margin measures visual compatibility.
            Motion checks use earlier frames to reject stationary clutter. The subsequent physical fit uses numerical equations.</p>
          <p>The first v0.1 run missed 29.22% of visible frames across four rendered clips. Mean position error on accepted visible frames was 15.10 px.
            The follow-up below compared trackers on the same 12 new clips. The error column excludes missed and hidden frames.</p>
          <table>
            <caption>Historical v0.1 paired audit · 12 synthetic videos</caption>
            <thead><tr><th>Tracker</th><th>Accepted / visible</th><th>False / hidden</th><th>Mean error (px)</th></tr></thead>
            <tbody>
              <tr><th scope="row">Classical</th><td>1,850 / 2,361</td><td>1 / 51</td><td>0.843</td></tr>
              <tr><th scope="row">Original SVM</th><td>2,155 / 2,361</td><td>2 / 51</td><td>0.503</td></tr>
              <tr><th scope="row">Revised tracker</th><td>2,361 / 2,361</td><td>0 / 51</td><td>0.406</td></tr>
            </tbody>
          </table>
          <p>The deployed v0.2 workflow also checks for camera movement. On one synthetic 201-frame WebM, the hosted workflow returned an ambiguous result
            with 0.00296 rad RMSE across 41 held-out observations. That run checks integration only. Independent visual accuracy remains unmeasured.</p>
          <code>docs/AI_COMPONENT.md · EXPERIMENTS.md · artifacts/video-audit-before/summary.json · artifacts/video-audit-after/summary.json · docs/WEB_DEPLOYMENT.md</code>
        </div>
      </details>
      <details>
        <summary>Reproduce the interval study</summary>
        <div>
          <p>Start in the repository root with the <Link href="/docs#offline">Python environment</Link> installed.
            Use fresh output paths. Development freezes code and configuration hashes before the locked run scores separate seeds.</p>
          <pre>{String.raw`.\.venv\Scripts\python.exe -m experiments.reliability_v02 --split development --out artifacts/my-dev
.\.venv\Scripts\python.exe -m experiments.reliability_v02 --split locked --lock artifacts/my-dev/manifest.json --out artifacts/my-locked`}</pre>
          <p>Compare the new <code>cases.csv</code> and <code>summary.json</code> with the archived results.
            The plot includes supported rows with an envelope for k. Run <code>python experiments/check_research_plot.py</code> to verify the plotted values against that archive.</p>
          <code>docs/UNCERTAINTY.md · configs/reliability_v02.json · artifacts/reliability-v02-locked/cases.csv</code>
        </div>
      </details>
      <details>
        <summary>Related research &amp; alternative approaches</summary>
        <div>
          <p><a href="https://opensourcephysics.github.io/tracker-website/index.html">Tracker ↗</a> supports manual video measurements and calibration.
            A blinded observer could use it to create reference labels for PHYSIQ.</p>
          <p><a href="https://doi.org/10.1073/pnas.1517384113">Brunton, Proctor &amp; Kutz (2016) ↗</a> use sparse regression to select terms from a candidate library.
            PHYSIQ compares three specified pendulum equations. Near zero, θ and sin θ can be hard to distinguish.</p>
          <p><a href="https://arxiv.org/abs/2211.10575">Gao &amp; Kutz ↗</a> combine learned representations with uncertain dynamics and include real pendulum footage.
            PHYSIQ has no independent head-to-head evaluation against these approaches.</p>
          <code>RESEARCH.md · Prior art and proposed comparisons</code>
        </div>
      </details>
      <section id="field">
        <h2>Real-world validation pending</h2>
        <p>Incorrect timing, perspective or pivot placement can bias k despite small forecast errors.
          Gravity and length require independent information to separate. The next test needs independently measured releases, blinded annotations and untouched recording sessions.</p>
        <Link href="/docs#recording">Recording protocol →</Link>
      </section>
    </section>
  </div>;
}
