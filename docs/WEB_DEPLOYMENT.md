# Running the pendulum laboratory

## Current isolated candidate · 2026-12-17

Use the [branch site](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) and [stage health](https://physiq-engine-stage.onrender.com/health). The tested application and Docker revisions were both `4b2c7de6f42597e739a3cbfa7067e73c9a7bfd02`. A later documentation-only commit can refresh the branch alias. Vercel project `physig` uses Root Directory `frontend`, Application Preset `Next.js`, Node 24, standard Next build and Preview branch override `NEXT_PUBLIC_API_URL=https://physiq-engine-stage.onrender.com`. The Render settings and two exact origins below remain in use. Deployments are manual for this Docker service. Do not send the upload through a Vercel function.

After deployment verify `backend_revision`, `search=hybrid`, `uploads_per_minute=8` and both digests in the [actual response](../artifacts/rc-5-9/health-live.jsonl). During rollout one response [still served the previous revision](../artifacts/rc-5-9/health-release.jsonl). The [direct browser result](../artifacts/rc-5-9/mobile-release.json) had a matching server revision and export. Use the current revision in PHYSIQ_EXPECT_REVISION when repeating the historical commands below.

[Release reproduction and rollback](../competition/reproducibility/README.md) · [Operating measurements](../artifacts/rc-5-9/HOSTING.md) · [Prepared Windows launcher](OFFLINE_DEMO.md)

## Isolated engine verification · 2026-12-14

Vercel uses Root Directory `frontend` and Application Preset `Next.js`. Production remains separate at [physig.vercel.app](https://physig.vercel.app/) with `NEXT_PUBLIC_API_URL=https://physiq-api-6eft.onrender.com`. No production setting changed. The independently deployed [test service](https://physiq-engine-stage.onrender.com/health) uses Render Free, repository root, `backend/Dockerfile`, a single server process and manual deploys from `codex/motion-workspace`. Its `PHYSIQ_ORIGINS` contains the exact comma-separated origins `https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app,https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app`.

The [browser test](../artifacts/engine-v3/mobile-stage.json) used the existing public Preview with a test-only URL override for HTTPS health and analysis. The client sent a real file, parsed the response and exported identical data. Run from frontend with the matching synthetic codec fixtures and `PHYSIQ_EXPECT_REVISION=5a5bb0abba3c910f999782fa41f4386a3d5a7da7` using `node e2e/incident.mjs stage mp4-h264-portrait-long`. Test after other jobs finish. The test preserves the browser origin and never substitutes scientific responses.

The [branch Preview](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) has a branch-specific `NEXT_PUBLIC_API_URL=https://physiq-engine-stage.onrender.com` override for `codex/motion-workspace`. Run `node e2e/incident.mjs branch mp4-h264-portrait-long` with the same revision and fixture to test its configured destination without URL rewriting. The [direct test](../artifacts/engine-v3/mobile-branch.json) at `d9e6eab` passed with HTTP 200 and identical response and downloaded data. Do not broaden production CORS. Check the actual health revision, the POST response revision and a report download. A dashboard status alone was insufficient during this deployment. The [operating limits](../backend/README.md) and [results](../artifacts/engine-v3/REPORT_RU.md) apply to the measured service. Free services share a workspace allowance and may sleep after 15 minutes of inactivity under [Render's free instance terms](https://render.com/docs/free).

## Local demonstration

Use the repository's scientific environment and Node 24. The two processes can run on the same computer. From the repository root start the service in one terminal.

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

In another terminal start the built site.

```powershell
cd frontend
npm ci
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"
npm run build
npm start -- --hostname 127.0.0.1 --port 3000
```

Open [the laboratory](http://127.0.0.1:3000/lab), choose **Load example**, and select the suspension point at (96, 19) in the 192 × 144 image. Run the analysis, inspect the decision and uncertainty, then play the simulation or export the report. The example is a VP8 transcode of the project's synthetic demo. The API analyzes the actual uploaded bytes on every run. The browser sends the video when the user runs the analysis. After installation, both services and the existing CLI can operate locally without internet access. On subsequent starts run only the Uvicorn and npm start commands from their respective directories. Keep both windows open. Use the same browser and origin to reopen local reports.

## Incident reproduction

The service limits cap intake. They do not guarantee processing in time. For a first hosted trial use a short, clearly framed clip around five seconds at 720p and 30 FPS. Preserve the unmodified file for the offline workflow. A controlled ten-second portrait file exceeded the 120-second hosted worker limit. Keep the original timing and review tracking before interpreting a fit. Choosing a shorter interval changes the scientific question.

With the local processes running, from the repository root run the following separately. The optional FFmpeg utility is used only to generate synthetic tests.

```powershell
.\.venv\Scripts\python.exe -m pip install --target frontend/test-results/codecs/tools imageio-ffmpeg
.\.venv\Scripts\python.exe experiments/codec_probe.py
.\.venv\Scripts\python.exe experiments/service_probe.py
.\.venv\Scripts\python.exe experiments/restart_probe.py
cd frontend
$env:PHYSIQ_TEST_BROWSER = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
npm run test:simulation
npm run test:e2e
npm run test:recovery
node e2e/incident.mjs local
```

The separate public probe `node e2e/incident.mjs public` opens both sites in new contexts and submits two synthetic videos to Production. Use `node e2e/incident.mjs preview mp4-h264-portrait` to submit a single generated clip to Preview. Run sequentially, never during a live demonstration. Check each stage and status in test-results/incident. The probe records rejections and successful exports. A probe exit code alone does not certify an analysis.

The restart probe uses two temporary Uvicorn processes in succession, each bound only to loopback on a free port. The first waits through the real 60-second upload deadline before trying a complete video. It compares the resulting trajectory, decision and evaluation with a fresh process. It leaves the main local and hosted services running.

## Vercel project settings

| Dashboard field | Value |
| --- | --- |
| Project | `physig` |
| Root Directory | `frontend` |
| Application / Framework Preset | **Next.js** |
| Node.js | **24.x** |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | Framework default |
| Include source files outside the Root Directory | Off |
| Environment variable | Set `NEXT_PUBLIC_API_URL` to the HTTPS origin of the separately running API before building each connected environment |

The frontend contains the lockfile, Next configuration and Tailwind build. Python configuration stays at repository root. The application uploads directly to the API origin. On the API host set `PHYSIQ_ORIGINS` to the exact frontend origins, including the preview hostname for preview tests. Build again after changing a public environment variable. Loopback addresses only work for a browser on the machine running the service. [Vercel monorepo settings](https://vercel.com/docs/monorepos)

## Backend host

Use the supplied Linux container on an existing CPU server with HTTPS and writable temporary storage. The host must accept a 32 MiB raw body, allow 60 seconds to receive it and up to 120 seconds for the worker. One service process admits one analysis at a time. The engine limits the video to 30 seconds and 3,600 frames. Test the actual codecs and maximum accepted inputs on the selected host before opening public access. [Container commands, API contract and limits](../backend/README.md)

The documented Hobby Function limits with Fluid Compute are 4.5 MB per request, 300 seconds and 2 GB RAM. Python functions have a 500 MB uncompressed bundle limit. The request limit conflicts with the browser workflow's 32 MiB capacity. The local Windows installations of OpenCV, NumPy, SciPy, Matplotlib and the two scientific DLL directories together occupy approximately 337 MiB. Linux image size and peak service memory depend on platform and workload. [Vercel Function limits](https://vercel.com/docs/functions/limitations)

## Verification

Run `python -m pytest -q` in the scientific environment with the backend requirements installed. From `frontend`, run `npm run build` and `npm run typecheck`. With both services running and a compatible Playwright Chromium installed, run `npm run test:e2e`. Alternatively set `PHYSIQ_TEST_BROWSER` to an installed Chromium or Edge executable. This exercises submission, error recovery, pivot coordinates, model ambiguity, future scores, simulation playback and JSON export. Scientific trial calibration and manual reference annotations are documented in the [offline protocol](REAL_WORLD_PROTOCOL.md).

## Verification record, 2026-12-11

The scientific and HTTP suite passed 103 tests. Two Edge browser scenarios passed against the local production build, including a failed connection followed by a successful submission. The browser exported the full server report and every trajectory row. The same synthetic clip produced matching scientific decisions, evaluation and parameters through the API and directly through the worker. A single HTTP submission took 5.456 seconds for 201 frames. The standalone analysis process peaked at 152.1 MiB on this machine. The release branch is `preview/pendulum-lab`. Vercel marked the Next.js build of c805fdb Ready. Docker was unavailable on the verification machine. Render subsequently built and ran the Linux container. See the public release record below. [Preview build](https://vercel.com/nerfalmiralti-5552s-projects/physig/2DDCUKYV4JrWoGJfqKeLSVSJcaJB)

### Public release

On 2026-12-11 Vercel published main at `429de6e` to the [production laboratory](https://physig.vercel.app/). Both Vercel build environments use `NEXT_PUBLIC_API_URL=https://physiq-api-6eft.onrender.com`. Render tracks `preview/pendulum-lab`, builds `backend/Dockerfile` from the repository root and allows the named preview and production frontend origins through `PHYSIQ_ORIGINS`. The [API health endpoint](https://physiq-api-6eft.onrender.com/health) returned HTTP 200.

Two Edge scenarios passed on the public alias in 39.90 seconds. After a connection failure the browser resubmitted the original WebM with its selected pivot, displayed the conditional model result, played and scrubbed the simulation, and downloaded JSON matching the server response and every trajectory row. The downloaded preview report on the same 201-frame clip scored 41 held-out observations at 0.00295943 rad RMSE and reported ambiguous model identity. One hosted analysis used 169.14 MiB peak worker RSS, excluding the API parent. This measures one small synthetic clip. Capacity at the upload ceiling and accuracy on independently recorded physical trials remain open. An earlier health request timed out after 100 seconds.

Project workflows used: `vercel:deployments-cicd` for the preview and dashboard configuration, and `superpowers:verification-before-completion` for fresh build, test and deployment evidence.

### Audit and mobile Preview · 2026-12-13

[Preview laboratory](https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app/lab) serves `08c2c01` from `codex/motion-workspace` on the existing allowed hostname. Production and the Docker service remain on `429de6e`. Changing the Preview alias does not update the API. Keep the HTTPS API in both Vercel scopes. New API behavior, including request IDs and disconnect handling, is verified locally and in part on a [restricted Linux container](../artifacts/codec-probe/linux.json). Retest it on the destination host before making capacity claims. [Audit and release decision](../artifacts/codec-probe/AUDIT_RU.md).

The two site origins verified for `PHYSIQ_ORIGINS` are shown below. Keep any other separately authorized origins when adjusting an existing service.

```text
https://physig.vercel.app,https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app
```

The earlier API omits X-Request-ID. Read IDs only from [browser-visible response headers](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/getAllResponseHeaders). The new API exposes this header to allowed origins and the local recovery test checks that the copied value matches the server response.

Nine public browser scenarios passed against the first mobile revision `058abb4` in 66.76 s with no Vercel login or bypass. The tenth is a loopback-only comparison and passed locally. A disconnected submission, recovery, real upload, playback, download and library navigation took 37.71 s. The existing hosted worker spent 29.99 s on the WebM, reporting a peak of 161.86 MiB for the child process only. The downloaded trajectory and report equalled the service response. The decision remained ambiguous with 41 future observations and 0.0029594266 rad RMSE. These are synthetic regression measurements.

In a local follow-up one mobile browser reported a canceled download after the report was rendered. The same test then passed twice in 8.73 and 8.00 seconds. Five further consecutive downloads from one local analysis contained the exact server report and trajectory. The cancellation is unexplained. Check the downloaded file before a demonstration. The real upload deadline and clean process replacement are recorded in [restart.jsonl](../artifacts/codec-probe/restart.jsonl).

The final `08c2c01` run passed nine applicable anonymous scenarios in 64.62 s, with the loopback-only comparison covered separately. The [five-second portrait run](../artifacts/codec-probe/preview-mobile.json) recorded 82.309 s to HTTP 200 and a verified JSON download. Compared with the [first run](../artifacts/codec-probe/preview-mobile-before.json), the unavailable header warning disappeared and the synthetic RMSE and decision stayed the same.

#### Skills used in the audit and mobile work

- `superpowers:systematic-debugging` and `superpowers:test-driven-development` for isolating the failure stage and reproducing stale recording selection before fixing it.
- `frontend-design` for the phone workflow and accessible controls, with the workspace layout review recorded in [Motion workspace](MOTION_WORKSPACE.md).
- `computer-use:computer-use` for inspecting Render logs and Vercel settings, `vercel:deployments-cicd` and `vercel:access-protected-vercel-deployment` for separating deployment access from anonymous acceptance.
- `superpowers:verification-before-completion` for fresh tests, measured reports and checking the deployed revisions.
