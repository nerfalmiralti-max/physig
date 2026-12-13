# Motion workspace · 2026-12-13

Branch `codex/motion-workspace` extends the Spatial Laboratory. Production approval is separate. The [Preview alias](https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app/) is on the scientific API allowlist. Two independent clean browser contexts reached it without credentials.

## Screens and architecture

Local production build in Edge. The viewport captures use 1440 × 940 and 390 × 844 CSS pixels.

| Route | Purpose | Desktop | Mobile |
| --- | --- | --- | --- |
| `/` | Animated overview, live health and method | [Desktop](workspaces/overview-desktop.webp) | [Mobile](workspaces/overview-mobile.webp) |
| `/lab` | Pivot, observation field, synchronized analysis and inspector | [Desktop](workspaces/lab-desktop.webp) | [Mobile](workspaces/lab-mobile.webp) |
| `/simulation` | Three theoretical equations with time and phase plots | [Desktop](workspaces/simulation-desktop.webp) | [Mobile](workspaces/simulation-mobile.webp) |
| `/experiments` | Browser-local report archive and comparison | [Desktop](workspaces/experiments-desktop.webp) | [Mobile](workspaces/experiments-mobile.webp) |
| `/research` | Locked synthetic interval explorer | [Desktop](workspaces/research-desktop.webp) | [Mobile](workspaces/research-mobile.webp) |
| `/hardware` | Interactive concept drawing of Lab-01 Mini | [Desktop](workspaces/hardware-desktop.webp) | [Mobile](workspaces/hardware-mobile.webp) |
| `/docs` | Recording and interpretation guide | [Desktop](workspaces/docs-desktop.webp) | [Mobile](workspaces/docs-mobile.webp) |

The [desktop report](workspaces/desktop-report.webp), [mobile report](workspaces/mobile-report.webp), [presentation](workspaces/presentation.webp) and [saved report](workspaces/library-saved.webp) use a synthetic WebM selected as a file.

### Phone walkthrough

1. On `/lab`, choose a clip or select **Load example**. The drawing before selection is a recording guide. The step indicator tracks Video → Pivot → Analysis → Report.
2. Tap the fixed end of the thread in the displayed frame. Inspect and adjust X and Y in source pixels. Only the bundled example offers **Use example pivot** at (96, 19). See the [calibrated example](workspaces/guided.webp) and [portrait input](workspaces/portrait.webp).
3. Select **Run analysis**. Wait for the scientific decision. A cancellation or a network error keeps the current calibration available. Replacing a video clears it. A rejected replacement cannot submit the previous file.
4. Choose **View graph & export report** to jump to the report. **Export report** downloads JSON. Check model ambiguity, the tracking record and calibration limits before interpreting the numbers. On the simulator, **Edit parameters** and **Back to pendulum** move between controls and the live view.

The root layout holds the active file, calibration, request and report while routes change. The laboratory owns playback. The sidebar, command palette and mobile navigation link to actual App Router routes. IndexedDB stores selected reports and trajectories on this origin and device. A refresh can restore a saved report by ID. Playback requires a fresh selection of the original recording verified by SHA-256. Export JSON before clearing site data or changing origins. Unsaved state is temporary.

A shared timestamp aligns the video, available tracked samples, conditional simulation and signed residuals. Missing observations stay missing. A fit can seed a counterfactual simulation. The chosen g = 9.81 m/s² and derived L = g/k are assumptions. The separate RK4 simulator runs at 240 Hz. No model weights, API or inference settings changed for the interface.

## Checks

- Baseline · 103 pytest passes, TypeScript, production build and five Edge tests.
- Multi-page · 103 pytest passes in 43.48 s, TypeScript, production build and eight local Edge tests in 51.96 s. The tests include a connection interruption, original JSON equality, reopening with and without the source, comparing two pivots on one clip, direct routes, responsive navigation, history, focus, presentation, reduced motion and WebGL fallback. The 878,080-pixel field stopped drawing offscreen over eight animation frames.
- The 201-frame WebM at pivot (96, 19) retained 41 paired future frames, ambiguous models, k = 11.1567367 s⁻² and RMSE = 0.0029594334 rad locally. This is a software regression check on synthetic input.
- Run `node --test frontend/app/simulation/dynamics.test.mjs` for four numerical and input checks. Run `python experiments/check_research_plot.py` to compare 124 plotted cases with the locked CSV. See [local setup](WEB_DEPLOYMENT.md). Set PHYSIQ_TEST_SCREENSHOTS before running the browser suite to save captures.
- Lab-01 assembly and physical trials remain unverified. Panels collapse to enlarge the video. Their widths follow the viewport. No manual splitters or raw-video storage.
- Mobile follow-up · production build and TypeScript passed, with 10 local Edge scenarios in 44.95 s, one separate Pixel 5 emulation test with external requests blocked in 8.04 s, and four simulator checks. The recovery scenario exercised HTTP 429, copy diagnostics, cancel, retry, report navigation and actual download. A hidden disabled button on invalid input failed two tests during development. Both passed after the correction. All seven routes fit widths 320, 360, 375, 390, 430 and 768 CSS px in touch emulation. This tests layout and does not establish device compatibility.
- Vercel built 5bfd667. Seven applicable Edge scenarios passed on the live Preview in 90.99 s with the Render service at 429de6e. The comparison scenario runs only on loopback. The sample returned 201 rows, 41 held-out observations and RMSE 0.0029594266 rad. The worker took 32.66 s and peaked at 165.38 MiB RSS. This acceptance run used Vercel sharing. Separate public access checks and the external incident investigation are documented in the audit.

## Implementation record

Changed paths include frontend/app/{layout,page,shell,lab,simulation,experiments,research,hardware,docs}, frontend/components/{application-shell,experiment-session,experiment-store,report-export,analysis-client,chrome,instruments,method,motion-plate,results}, frontend/e2e/workflow.test.mjs, experiments/check_research_plot.py, this record, captures, CONTEXT.md and ROADMAP.md.

Skills used · frontend-design and ui-ux-pro-max for scientific layouts and accessibility, superpowers:dispatching-parallel-agents for separate workspaces, superpowers:verification-before-completion for independent checks, vercel:deployments-cicd and vercel:access-protected-vercel-deployment for isolated Preview verification.
