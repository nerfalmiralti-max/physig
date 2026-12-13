import Link from "next/link";
import Contents from "./contents";
import { Icon } from "../../components/instruments";
import s from "./guide.module.css";

export const metadata = {
  title: "Scientific documentation",
  description: "Record a pendulum, locate the pivot, interpret model decisions and run PHYSIQ offline.",
};

function PivotFigure() {
  return <figure className={s.figure}>
    <svg viewBox="0 0 384 252" role="img" aria-label="Synthetic example diagram. The pivot is 96 pixels from the left and 19 pixels down. The bob swings to the right of the downward vertical.">
      <g fill="none" stroke="#a39ab9" strokeWidth="1.3">
        <path d="M0 39H193V225M42 135A178 178 0 0 0 342 136" strokeDasharray="4 6"/>
        <path d="M0 0H193V39M0 0V39" strokeDasharray="2 4"/>
        <path d="M193 39L342 136" stroke="#ded7ef" strokeWidth="2"/>
        <path d="M193 97A58 58 0 0 0 242 71" stroke="#c5abff"/>
        <circle cx="342" cy="136" r="12" stroke="#ded6ff" fill="#926dec"/>
        <circle cx="193" cy="39" r="10" stroke="#d4c1ff" strokeWidth="1.75"/>
        <path d="M177 39H209M193 23V55" stroke="#d4c1ff" strokeWidth="2"/>
      </g>
      <g fill="#cdc1f2" fontFamily="var(--mono)" fontSize="15">
        <text x="13" y="24">0, 0</text><text x="219" y="36">Pivot (96, 19)</text>
        <text x="326" y="171">Bob</text><text x="221" y="107">θ</text>
        <text x="143" y="238">Vertical</text>
      </g>
    </svg>
    <figcaption>Example diagram · Coordinates in pixels</figcaption>
  </figure>;
}

export default function Documentation() {
  return <div className={s.guide}>
    <Contents/>
    <article>
      <header>
        <span className="kicker">Pendulum analysis · v0.2</span>
        <h1>Scientific documentation</h1>
        <p>From a fixed-camera recording to a test of the next swing.</p>
      </header>
      <section id="getting-started">
        <h2>Getting started</h2>
        <div className={s.start}>
          <div>
            <ol>
              <li>Open the laboratory and choose <strong>Load example</strong>. This gives you a synthetic 192 × 144 video.</li>
              <li>Set the fixed pivot to <strong>x = 96, y = 19</strong> or click the point where the thread hangs.</li>
              <li>Choose <strong>Run analysis</strong>. Inspect the decision, then move the timeline cursor to compare the tracked and simulated angles.</li>
            </ol>
            <Link className={s.action} href="/lab">Open laboratory <Icon name="arrow" size={16}/></Link>
          </div>
          <PivotFigure/>
        </div>
        <p>The example may support multiple equations. See <a href="#ambiguity">ambiguous decisions</a> before interpreting its forecast.</p>
      </section>
      <section id="recording">
        <h2>Recording a trial</h2>
        <p>Use one clearly visible round bob, a light thread and a fixed pivot. Measure from the pivot axis to the bob’s center of mass with the thread taut.
          Keep three separate length readings in metres and note the uncertainty at each endpoint.</p>
        <p>For a first trial, start recording before releasing the bob from about 25° without pushing. Aim for 12 full oscillations if feasible.
          Keep the original recording. For analysis, trim a copy to the continuous free swing immediately after release and preserve the timing.</p>
        <p>For independent checks, record multiple releases and have a second observer mark the pivot, bob centers and occlusions before seeing the predictions.
          The proposed <Link href="/hardware">Lab-01 Mini</Link> would allow a separate test of release repeatability.</p>
      </section>
      <section id="camera">
        <h2>Camera positioning</h2>
        <p>Keep the phone still, level and perpendicular to the swing plane. Use a plumb line to check vertical.
          Leave space around both turning points and keep the pivot in frame. A ruler in the swing plane can provide a local scale.</p>
        <p>Use steady lighting and a plain, contrasting background. Avoid digital zoom, artificial stabilization and slow motion.
          Record in real time at 30 fps or, with enough light, 60 fps. Verify elapsed time independently if absolute coefficients matter.</p>
      </section>
      <section id="video">
        <h2>Video requirements</h2>
        <p>The browser workflow accepts a non-empty clip up to <strong>32 MiB, 30 seconds and 3,600 frames</strong>.
          All three limits apply. Try H.264 MP4 or VP8 WebM. Playback and analysis both require a compatible decoder.</p>
        <p>For an online trial, start with a 5-second copy at 720p and 30 frames per second. Preserve the original timing.
          The server allows 60 seconds to upload and 120 seconds to compute. A 10-second vertical clip timed out in a controlled test.
          Use the offline lab for longer trials. Splitting a recording changes the data available for fitting and testing.</p>
        <p>The service processes video at up to 480 pixels wide. Keep the bob distinct at that scale.
          If the browser and service disagree about dimensions, export a copy with rotation applied to the pixels.</p>
      </section>
      <section id="pivot">
        <h2>Selecting the pivot</h2>
        <p>Select the stationary suspension point in the decoded video. Enter whole pixel coordinates if you measured it manually.
          The top-left pixel is (0, 0). Horizontal x increases to the right and y increases downward. Repeat the measurement to check placement.</p>
        <div className={s.formula}>θ = atan2(x<sub>b</sub> − x<sub>p</sub>, y<sub>b</sub> − y<sub>p</sub>)</div>
        <p>Here b denotes the bob center and p the pivot. The angle is zero straight down and positive to the right.
          A misplaced pivot or tilted camera can distort the angle even when the tracker follows the correct bob.</p>
      </section>
      <section id="models">
        <h2>Physical models</h2>
        <p>All candidates assume a free swing in one plane, a fixed support and constant length.
          Time t is in seconds, displacement θ in radians and angular velocity θ̇ in rad/s.</p>
        <dl className={s.models}>
          <dt>Small-angle</dt><dd>θ̈ = −kθ</dd>
          <dt>Nonlinear ideal</dt><dd>θ̈ = −k sin θ</dd>
          <dt>Nonlinear damped</dt><dd>θ̈ = −k sin θ − cθ̇</dd>
        </dl>
        <p>The first equation approximates sin θ by θ near zero. The second retains the full restoring term.
          The third adds drag proportional to angular velocity, with c in s⁻¹.</p>
        <p>The coefficient k in s⁻² is an effective squared frequency for the linear fit. Under the point-mass model with a light inextensible link, k = g/L.
          Scaling gravity g and length L together leaves the equation unchanged. A movie alone cannot determine both independently.</p>
        <Link href="/simulation">Compare theoretical models →</Link>
      </section>
      <section id="results">
        <h2>Reading the report</h2>
        <p>Start with the decision and warnings. The learned patch classifier helps locate the bob. Gaps represent missing or rejected measurements.
          The simulation can continue across a gap, but that supplies no observation.</p>
        <div className={s.split} aria-label="Chronological split by row count">
          <span>Fit · 60%</span><span>Validate · 20%</span><span>Test · 20%</span>
        </div>
        <p>The engine splits rows chronologically before filtering missing values. It estimates parameters on the first part, compares equations on the next and tests the forecast on the last.</p>
        <p>A signed residual is the simulated angle minus the measured angle. Future RMSE is the square root of the mean squared residual on available held-out observations, in radians.
          Check how many observations contributed. Missing frames can bias the score.</p>
      </section>
      <section id="uncertainty">
        <h2>Interpreting uncertainty</h2>
        <p>Coefficient intervals describe sensitivity to the available measurements. The block method refits after leaving out contiguous groups of training observations.
          The envelope spans the surviving models’ intervals and may include gaps between them. A missing interval means that uncertainty could not be estimated for that quantity.</p>
        <p>These ranges are approximate. They supply neither a probability that the selected equation is correct nor a prediction band for the trajectory.
          Clock and camera errors need separate checks. <Link href="/research">Inspect synthetic interval coverage →</Link></p>
      </section>
      <section id="ambiguity">
        <h2>Ambiguous model decisions</h2>
        <p>When several equations explain the observations, the report can keep a conditional forecast without selecting a unique model.
          Near zero, θ and sin θ are close enough to make this common. Compare a longer recording or a separate release at a larger angle.</p>
        <p>If the report suspects unsupported dynamics, withhold physical interpretation even when a simulated trajectory exists.
          Insufficient observations call for more usable motion. Check the time span, visibility and number of complete swings.</p>
      </section>
      <section id="troubleshooting">
        <h2>Troubleshooting</h2>
        <dl className={s.fixes}>
          <dt>Run analysis is unavailable</dt><dd>Wait for the video to load. Check both pivot coordinates against the decoded frame bounds.</dd>
          <dt>Analysis is busy or times out</dt><dd>One recording can run at a time. Wait until the service responds, then run analysis again. If the worker times out, trim a copy or use the offline setup below. Copy diagnostics to share the error stage and request ID when available. The copy excludes the file name and video.</dd>
          <dt>Tracking jumps or disappears</dt><dd>Inspect frames near each gap. Check for moving shadows, blur, an obscured bob, similar objects or a moving camera.</dd>
          <dt>Saved report has no video</dt><dd>Attach the original file for playback. Saved measurements and available simulations remain accessible separately.</dd>
        </dl>
      </section>
      <section id="offline">
        <h2>Offline setup</h2>
        <p>Prepare a local checkout on Windows with Python 3.14 and Node 24. Install and build while connected. In PowerShell, start at the repository root.</p>
        <pre><code>{String.raw`py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py314.txt
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
cd frontend
npm ci
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"
npm run build`}</code></pre>
        <p>Once installed, run the analysis service from the repository root.</p>
        <pre><code>{String.raw`.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000`}</code></pre>
        <p>Open a second terminal at the repository root for the application.</p>
        <pre><code>{`cd frontend
npm start`}</code></pre>
        <p>Keep both terminals open. Visit <a href="http://127.0.0.1:3000/lab">127.0.0.1:3000/lab</a> on the same computer and test the example.
          The local build uses these two services without an internet connection. External research links still need a connection.</p>
      </section>
      <section id="privacy">
        <h2>Privacy &amp; uploaded files</h2>
        <p>Choosing a file creates a browser preview. Running analysis sends the video directly to the configured service along with the pivot and dimensions.
          On the hosted application that service is remote. Use the <a href="#offline">local setup</a> to keep processing on your computer.</p>
        <p>The service uses a temporary working directory and removes files after normal completion, rejection or worker timeout. A hard stop can interrupt cleanup. Cancelling in the browser can leave a submitted job running until it finishes or times out.</p>
        <p>Saving an experiment stores the report, metadata and trajectory in this browser for this site. Raw video stays outside the library.
          Other devices and site addresses have separate storage. Clearing site data can remove records. Export important reports and keep the original videos separately.</p>
      </section>
      <section id="limitations">
        <h2>Known limitations</h2>
        <p>Only three pendulum equations are compared. External forcing, support motion, changing length and out-of-plane motion can break their assumptions.
          Predictions can look accurate over a short window even when the equation is wrong.</p>
        <p>Independent smartphone validation is pending. The browser uses the recording’s clock and the selected image pivot.
          For independent time and length calibration, see the repository’s <code>docs/REAL_WORLD_PROTOCOL.md</code> and <code>docs/CALIBRATION.md</code>.</p>
        <a href="#getting-started">Back to getting started ↑</a>
      </section>
    </article>
  </div>;
}
