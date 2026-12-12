# Spatial laboratory preview

The review branch is `codex/spatial-lab`. Production promotion requires the owner's visual approval.

## Interface

The overview combines a live service health check, a local numerical illustration and an interactive spatial dot field. The Q mark follows the pendulum from pivot to bob. Geist and Geist Mono are served locally. The original React Bits renderer, its source revision and the redistribution terms are recorded in [the included notice](../frontend/public/licenses/react-bits-dot-field.txt). The renderer mounts on demand, caps backing resolution and supports a static fallback.

The upload and pivot controls share the workspace with the decoded video and scientific inspector. The experiment timeline synchronizes the video, tracked bob, conditional simulation and angle or residual graph. Presentation mode uses the same report. Commands are available with Ctrl+K or Cmd+K. The offline CLI and the two-process local setup are documented in [the deployment guide](WEB_DEPLOYMENT.md).

The overview sensitivity illustration varies the pendulum length from 0.95 to 1.05 m. The experiment inspector displays only coefficient intervals supplied by the API. The engine does not issue a trajectory prediction band.

## Verification

The production frontend build and TypeScript check passed. The Python scientific and API regression suite passed 103 tests. Five browser scenarios passed locally against the built app and the offline API. They covered calibration bounds, a real retry after loss of connectivity, report equality, simulation, synchronized residual inspection, presentation, command search, mobile overflow, missing WebGL, reduced motion and stopping offscreen rendering. The sample is synthetic. Tests at mobile viewport sizes ran in desktop Edge.

Run `python -m pytest -q` at repository root. In `frontend` run `npm run build`, `npm run typecheck`, then `npm start`. With the API running at port 8000 and the frontend at 3000, run `npm run test:e2e`. Set `PHYSIQ_TEST_BROWSER` to an installed Chromium executable if needed and `PHYSIQ_TEST_SCREENSHOTS` to capture the workflow.

[Desktop overview](spatial-preview/overview-desktop.png) · [Mobile overview](spatial-preview/overview-mobile.png) · [Presentation on the synthetic recording](spatial-preview/presentation.png)

## Hosted acceptance

Vercel built commit `2fd08e0` in the Preview environment. The [review URL](https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app/) uses the existing origin authorized by Render. On 2026-12-12 all five Edge scenarios passed there in 55.31 s. The full upload, intentional disconnect, retry, learned tracking, synchronized inspection, presentation and JSON export scenario took 42.85 s. The exported report and trajectory matched the server response. With the field offscreen the instrumented WebGL draw count stayed at 11 over eight display frames. Production was separately verified at commit `429de6e`. [Vercel build](https://vercel.com/nerfalmiralti-5552s-projects/physig/EKNtJswasJV7wHYugbvthzbRGYZR)

The development workflows used were `frontend-design` for composition and visual review, `superpowers:brainstorming` for interpreting the supplied direction, `superpowers:dispatching-parallel-agents` for independent renderer, simulation and inspector implementation, `superpowers:verification-before-completion` for regression evidence and `vercel:deployments-cicd` for the preview release.
