# PHYSIQ — Persistent Project Context

## 1. Project Identity

- Project name: PHYSIQ
- Competition: INFOMATRIX Asia 2027
- Category: AI Solutions
- Project started: December 4, 2026
- Internal development target supplied by the owner: January 4, 2027
- Registration and submission deadlines: January 15, 2027 for international teams and January 31, 2027 for Kazakhstani teams, both at 23:59 Astana time. The team's category remains unconfirmed. See [competition requirements](docs/COMPETITION_REQUIREMENTS.md).
- Current authorized work: the integrated Phases 5–9 brief for the **single pendulum**. See the [17 December state](#integrated-candidate), [evidence](artifacts/rc-5-9/REPORT_RU.md) and [next owner actions](artifacts/rc-5-9/OWNER_RU.md). Keep Production, private recordings and competition submission separate. No purchases or expansion to other physical systems.
- Competition objective: Gold medal
- Development approach: Evidence-driven research and engineering

## 2. Mission

PHYSIQ is an AI-powered scientific computing platform designed to transform real-world video observations into testable mathematical models of physical systems.

The platform should extract physical motion from video, identify plausible governing equations, estimate identifiable physical parameters, generate numerical simulations, and predict future behavior.

The long-term objective is to reduce the difficulty of transforming experimental observations into computational models.

PHYSIQ must become an independent scientific technology rather than a generic educational application, AI chatbot, or visualization wrapper.

## 3. Core Philosophy

Every technical claim must be supported by implementation, experiments, or verified scientific literature.

Prioritize:

- Scientific validity over visual appearance.
- Original technical contributions over feature quantity.
- Independent verification over internal confidence.
- Reproducibility over impressive demonstrations.
- Working functionality over architectural promises.
- Real user value over artificial complexity.
- Reliability over development speed.

Competition success is the objective, but never fabricate evidence or claim that an award is guaranteed.

## 4. Problem Statement

Constructing computational models from physical experiments often requires manual measurements, mathematical expertise, parameter estimation, and specialized software.

PHYSIQ aims to automate part of this process by combining learned visual perception with physical system identification and numerical simulation.

The system should help students, educators, laboratories, and researchers analyze physical phenomena more efficiently.

Claims about practical usefulness must eventually be validated with actual users.

## 5. Core Technology

PHYSIQ consists of the following conceptual layers:

1. Video Ingestion Engine
2. AI Visual Perception Engine
3. Trajectory Reconstruction Engine
4. Spatial and Temporal Calibration Engine
5. Physical Hypothesis Engine
6. Parameter Estimation Engine
7. Model Selection Engine
8. Numerical Simulation Engine
9. Uncertainty Quantification Engine
10. Scientific Evaluation Engine
11. Visualization and Application Layer

These are architectural objectives, not claims of existing functionality.

Do not mark a component as implemented until its implementation and execution have been verified.

## 6. Artificial Intelligence Requirements

Artificial intelligence must perform substantive work inside PHYSIQ.

Acceptable AI contributions include learned object tracking, segmentation, physical system identification, or other justified machine learning methods.

A conventional image-processing pipeline alone must not be misrepresented as artificial intelligence.

The substantive AI component must be independently evaluated against an appropriate baseline.

Prefer local inference and open-source models with suitable licenses.

Do not introduce paid API dependencies without explicit approval.

Document model provenance, limitations, computational requirements, and licensing.

## 7. Scientific Integrity

Never:

- Fabricate research papers or references.
- Invent experimental results.
- Hardcode predictions to match expected outcomes.
- Present synthetic data as real-world data.
- Hide failed experiments.
- Claim unrestricted discovery of physical laws from a predefined equation library.
- Report unidentifiable physical parameters as independently recovered.
- Confuse correlation with causation.
- Present heuristic scores as calibrated probabilities.
- Use evaluation data during model fitting.
- Modify evaluation thresholds merely to obtain favorable results.

For every physical model, document its assumptions, variables, units, equations, applicability, and limitations.

When evidence is insufficient, return an explicit uncertainty or failure state.

## 8. Scientific Foundation and Current Scope

The current development scope is restricted to pendulum system identification.

Required capabilities:

- Video ingestion.
- Substantive AI-assisted visual tracking.
- Timestamped motion extraction.
- Pivot and coordinate calibration.
- Angular trajectory reconstruction.
- Multiple candidate pendulum models.
- Numerical parameter estimation.
- Physical hypothesis comparison.
- Independent numerical simulation.
- Held-out future prediction.
- Synthetic benchmarking.
- Automated scientific and software tests.
- Reproducible experiment artifacts.

Initial physical models:

- Small-angle pendulum.
- Nonlinear ideal pendulum.
- Nonlinear damped pendulum.

Gravity and pendulum length must not be independently inferred without sufficient calibration or external measurements.

The initial objective is to validate the fundamental scientific pipeline, not to support every physical phenomenon.

Do not expand beyond the approved milestone without justification and authorization.

On 2026-12-06 the owner supplied the [v0.2 execution specification](docs/V0.2_MASTER_PROMPT.md). The scope adds time and spatial calibration, uncertainty evaluation, unsupported dynamics, robust learned tracking and an offline recording workflow. The subsequent deployment request separately authorizes the web interface for this engine.

## 9. Development Roadmap

### v0.1 — Scientific Foundation

Implement and validate the initial pendulum identification pipeline.

### v0.2 — Real-World Validation

Collect independent real-world videos, evaluate measurement errors, improve robustness, and verify predictions.

### v0.3 — Physics Discovery Engine

Expand supported physical systems and investigate more general equation-identification methods.

Potential systems include projectile motion, spring-mass dynamics, and other feasible mechanical systems.

### v0.4 — Application and API

Develop a usable software application with video upload, processing, interactive simulations, and scientific reports.

### v0.5 — Independent Benchmarking

Compare PHYSIQ against justified baselines and existing methods. Evaluate generalization, reliability, and practical usefulness.

### v0.9 — Competition Audit

Perform a comprehensive scientific, software, security, usability, and regulatory audit.

### v1.0 — Competition Release

Deliver a verified working application, reproducible experiments, English documentation, demonstration video, and defense materials.

The roadmap is provisional and may be revised based on experimental evidence.

## 10. Lessons from Previous Competitions

Previous development efforts revealed several recurring weaknesses.

### Weak technical depth

Do not create a sophisticated frontend around a shallow backend.

PHYSIQ must contain substantial scientific and computational logic.

### Insufficient validation

Test difficult, unfamiliar, noisy, and adversarial input conditions rather than only convenient examples.

### Unreliable demonstrations

Competition demonstrations must execute actual functionality.

Never rely exclusively on prerecorded or predetermined outputs.

### Incomplete implementation

Build a small, reliable end-to-end system before expanding functionality.

### Premature confidence

Passing automated tests alone does not establish scientific validity, product readiness, or competition competitiveness.

### Insufficient competitive analysis

Investigate existing products, academic research, and competing approaches before claiming originality.

Do not copy previous competition projects. Learn from their engineering and research methodology.

## 11. Engineering Standards

- Maintain modular, understandable architecture.
- Prefer typed interfaces and explicit contracts.
- Implement meaningful error handling.
- Preserve reproducibility.
- Record dependency versions.
- Use structured experiment configurations.
- Maintain unit, integration, regression, and scientific tests.
- Protect user data and uploaded videos.
- Avoid unnecessary infrastructure.
- Never expose secrets or credentials.
- Do not perform destructive repository operations without approval.
- Preserve existing working functionality during upgrades.

The preferred initial scientific stack is Python, NumPy, SciPy, OpenCV, Pytest, and justified machine learning dependencies.

Technology choices may change if supported by clear technical evidence.

## 12. Product and Design Direction

Frontend development begins only after the scientific core has been sufficiently validated.

The eventual application should have:

- Professional scientific visualizations.
- Interactive motion reconstruction.
- Clear comparison of observations and predictions.
- Understandable mathematical explanations.
- Explicit uncertainty and failure indicators.
- Responsive and accessible interfaces.
- Purposeful animations.
- Distinctive visual identity.

Avoid generic AI dashboard templates, decorative complexity, misleading visualizations, and unnecessary landing-page effects.

## 13. Competition Requirements

The confirmed AI Solutions registration description requires:

- A working software application solving a real problem.
- A substantive AI component.
- English PDF documentation of 5–10 pages.
- Problem, Solution, Conclusion, and Screenshots sections.
- A YouTube demonstration video of up to two minutes.
- Optional public GitHub or GitLab repository.

Projects without an AI component receive zero points according to the category description.

The published 2027 rules and Appendix 1 specify the submission format, demonstration, qualitative judging criteria and disclosure of AI assistance. The organizer assesses student ownership. Numerical weights and acceptance of this team's particular contribution split are unconfirmed. [Rules, sources and remaining obligations](docs/COMPETITION_REQUIREMENTS.md)

Never invent official competition requirements.

## 14. Student Ownership

This is a student-led competition project supported by AI-assisted development.

The implementation and synthetic experiments recorded in the 2026-12-05 workspace session were produced by coding agents under the owner's instructions. No student-authored implementation, independent reproduction or defense has been verified in this workspace. Preserve that distinction in any submission.

The development agent must help team members understand:

- The physical principles.
- The mathematical methods.
- The machine learning component.
- The software architecture.
- The experimental methodology.
- The limitations and potential errors.
- The original technical contribution.

Document the actual contributions of students, coding agents, pretrained models, and external libraries.

Never misrepresent authorship.

The students must be capable of explaining and defending the project independently.

## 15. Milestone Completion Policy

A milestone is not complete merely because code exists.

Completion requires:

- Verified implementation.
- Executed automated tests.
- Executed relevant experiments.
- Documented numerical results.
- Review of mathematical correctness.
- Documented limitations.
- Reproducible execution instructions.
- A clear distinction between verified and unverified capabilities.

If acceptance criteria are not satisfied, report the milestone as incomplete or blocked.

Do not automatically proceed to the next version.

## 16. Development Reporting

At the end of every substantial development session, provide a report in Russian containing:

- Implemented changes.
- Modified files.
- Architectural decisions.
- Actual commands executed.
- Actual test results.
- Actual experimental results.
- Remaining defects.
- Scientific limitations.
- Unresolved risks.
- Recommended next steps.

Keep source code and primary technical documentation in English.

Clearly distinguish implemented, tested, partially implemented, planned, and blocked functionality.

## 17. Persistent Context Management

Read this file before starting substantial development.

Update it whenever an important architectural decision, scientific finding, benchmark result, milestone status, or project constraint changes.

Do not overwrite historical evidence with unsupported conclusions.

Maintain references to detailed experiment artifacts and documentation instead of copying large logs into this file.

Do not treat previous agent reports as independently verified evidence. Inspect the relevant implementation and artifacts.

## 18. Current Verified Project State

The workspace initially contained only AGENTS.md and CONTEXT.md, without Git metadata, tests, videos or application code. The supplied [v0.1 specification](docs/V0.1_MASTER_PROMPT.md) is archived verbatim. Its approved scope is single-plane pendulum identification.

The following v0.1 entries are historical evidence. On 2026-12-06 the unmodified source was checked against the final v0.1 manifest, archived, and rerun before v0.2 implementation. All 50 tests passed. The 100-trajectory reproduction recovered the 65/80 k interval coverage and 0.0014952 rad median future RMSE. The 12-video reproduction recovered 2,361/2,361 accepted visible frames and 0.40571 px mean error. [Baseline science](artifacts/v02/baseline-physics/summary.json) · [Baseline vision](artifacts/v02/baseline-video/summary.json)

Scientific pipeline: a local Python CLI now links visual measurements to chronological model fitting, numerical prediction and inspectable reports. The public command and scientific tests exercise synthetic inputs. See [physics](docs/PHYSICS.md) for the model bounds and identifiability assumptions.

AI implementation: a locally trained patch SVM scores visual proposals. Its frozen coefficients and training procedure are in the package. Same-generator discrimination on 1,000 new patches was perfect; the separate video benchmark measures tracking and abstention.

Audit evidence: a 5% time stretch changed inferred k from 9.00049 to 8.16371 s⁻² with essentially the same measured-angle forecast error. A 0.60 rad shift applied only to future angles changed the scored RMSE from 0.00272 to 0.60050 rad while preserving every candidate fit and simulated prediction. A 25% horizontal foreshortening changed model choice and produced a 0.10053 rad error against the true future angles. [Experiment record](artifacts/audit_checks.json)

First frozen benchmark, 2026-12-05: 100 synthetic trajectories and four generated videos with three arms each. All 80 long in-library cases yielded a forecast, with 0.00150 rad median future RMSE. Unique selection was correct in 51/80, with 29 abstentions. Nominal 95% intervals covered the generating k in 65/80 cases and damping in 44/50 issued intervals. One forced case yielded a unique linear choice with a 69.1% error against the generating restoring coefficient. The initial learned tracker failed the two visual targets at 15.10 px average error and 29.22% missing visible frames. Preserve this run as historical evidence. [Summary](artifacts/v01-evaluation/summary.json) · [Per-case failures](EXPERIMENTS.md)

Follow-up audit, 2026-12-05: the tracker now checks positively classified patches against past frames from a stationary camera. The 12 new clips had identical bytes for both versions, the same SVM weights and a different seed set from the original four videos. The revised tracker accepted 2,361/2,361 visible frames, with 0.406 px mean error, and 0/51 fully hidden frames. Its predecessor accepted 2,155/2,361 visible and 2/51 hidden frames. All 12 revised learned-selection runs produced a forecast. This is a same-renderer synthetic result. [Paired scores](artifacts/video-audit-after/scores.csv) · [Earlier version on the same clips](artifacts/video-audit-before/summary.json)

The local CLI guards against overwriting the input with its own report and exposes future coverage independently of model-fit status. Physical fits identify the conditional hypothesis and admissible k values under ambiguity. The final full suite recorded 50 passes. [Test results](artifacts/pytest.xml)

Milestone status: v0.1 scientific core implemented and exercised on synthetic inputs. The v0.2 locked synthetic evaluation issued 124 coefficient intervals on 180 supported trajectories, covering the generating value in 116. Student-led replication, physical calibration and independently measured footage remain open. [Uncertainty study](docs/UNCERTAINTY.md)

The browser laboratory in `frontend/` submits video and a measured pivot directly to `backend/`. The server executes the same learned detector, calibrated row analysis and report writer as the offline workflow. Vercel project `physig` originally failed production detection with the repository-level Python preset and now serves the Next.js build. The Next.js project root is `frontend` with Node 24. Public analysis requires a separate HTTPS backend. [Installation, configuration and verification](docs/WEB_DEPLOYMENT.md)

Real-world validation: Not established.

Competition readiness: Not established.

Originality: published work already couples visual representations, pendulum dynamics and uncertainty. A claim of scientific novelty or practical superiority requires independent comparison. [Prior art](RESEARCH.md)

The detailed category rules and deadlines have been reviewed. Competition acceptance, student ownership, user benefit and readiness remain open. [Organizer sources](docs/COMPETITION_REQUIREMENTS.md)

On 2026-12-11 the complete local suite passed 103 Python tests and two browser workflows against the production build. For the 201-frame synthetic WebM, API and offline parameters, evaluation and decision matched. The conditional forecast scored 0.00295943 rad RMSE on 41 held-out tracked observations. The decision was ambiguous. One loopback HTTP request took 5.456 s and the separate local scientific process peaked at 152.1 MiB. These figures describe one 192 × 144 example. Vercel built commit c805fdb in 20 seconds and marked the [frontend preview](https://vercel.com/nerfalmiralti-5552s-projects/physig/2DDCUKYV4JrWoGJfqKeLSVSJcaJB) Ready. The subsequent hosted verification is recorded below. Independent real-camera validation remains open.

### Render deployment and online verification

The first Render build used main at f9e27e5, which has no backend directory. Render failed before invoking the Dockerfile. The existing free Frankfurt service now follows preview/pendulum-lab with the repository root as context, backend/Dockerfile as the recipe and /health as the health check. Render reported a successful Linux deployment of 0fd6765 and Uvicorn listening on the assigned port 10000. The service URL is https://physiq-api-6eft.onrender.com. The Vercel Preview and Production build environments have NEXT_PUBLIC_API_URL set to that origin. Render reports a 512 MB memory limit and 0.15 CPU. The public API processes one video at a time. Each completed Linux request now records the analysis worker's elapsed time and peak resident memory separately from the scientific result. At commit 429de6e the deployed API analyzed the 201-frame WebM with the measured pivot (96, 19). The named preview and production origins were exercised. One Linux worker peaked at 169.14 MiB and ran for 32.92 seconds (34.06 seconds including the network). The conditional forecast scored 0.0029594266 rad on 41 tracked future samples, against 0.0029594334 rad offline, with ambiguous model identity in both runs. Busy, unknown-origin and invalid-file checks returned 429, 403 and 415 respectively, and health returned 200. One earlier health request timed out after 100 seconds. The signed-in preview exported a report with the original video SHA-256 and 201 trajectory rows. Vercel then published main at 429de6e to [the production laboratory](https://physig.vercel.app/). Two Edge browser tests passed on the public alias in 39.90 seconds. They exercised empty-file and pivot bounds checks on mobile, actual upload after a connection failure, simulation playback, and equality of the downloaded JSON with the API report and trajectory.

### Spatial interface preview

The owner authorized a frontend redesign on a separate branch, with visual approval before production. The branch is `codex/spatial-lab`. The illustrative homepage integrates a 1 m ideal pendulum at 120 Hz. Its sensitivity envelope spans nine explicit length perturbations. The experiment uses the existing Python API, keeps missing observations visible and shows the reported coefficient intervals. The video, Scientific Lens, simulation and presentation share the selected experimental timestamp.

The local production build passed TypeScript and five Edge scenarios, including video-to-JSON equality after a connection failure, mobile calibration, keyboard commands, an unavailable WebGL context, reduced motion and offscreen rendering. The Python suite passed 103 tests. At a 1280 × 820 viewport the WebGL buffer used 878,080 pixels. Offscreen the draw count stayed at 79 over eight display frames. This checks idle behavior on one machine. Desktop, mobile and presentation screenshots are in [the preview record](docs/SPATIAL_PREVIEW.md). Real-camera generalization and physical-device GPU measurements remain open.

On 2026-12-12 Vercel Preview at 2fd08e0 passed the same five browser scenarios in 55.31 s with the live Render API. The online upload, retry, report inspection and download scenario took 42.85 s. The production alias remained at 429de6e pending owner approval.

### Motion workspace · 2026-12-13

The owner authorized seven App Router pages and a subsequent reliability audit. Branch `codex/motion-workspace` preserves the Spatial Laboratory identity and science. [Workspace record and screenshots](docs/MOTION_WORKSPACE.md). Local checks passed 103 Python tests, four simulator tests, TypeScript, production build and eight browser tests. The 201-frame synthetic upload preserved the previous local RMSE of 0.0029594334 rad on 41 held-out observations. Saved reports live in IndexedDB, videos remain transient. No production promotion is authorized.

### External incident audit · 2026-12-13

Preview 5bfd667 passed seven hosted browser checks, with comparison restricted to loopback. Production and the Render Docker service both remain at 429de6e. Vercel uses frontend, Next.js and the Render URL in Preview and Production. A fresh browser could open both sites without a Vercel account. [Public HTTP evidence](artifacts/codec-probe/public.json).

Controlled synthetic portrait 720 × 1280, 30 FPS, 10 s gave HTTP 504 at 121.321 s on Render. The complainant's specific failure is unresolved. Five-second landscape MP4 and rotated MOV reached export on Production. No independent camera recording was supplied. Render showed 0.15 CPU and 512 MB. Hosted RSS of the full service is unavailable on this plan. No paid changes or production redeploy.

The isolated backend at f89e9f0 added request IDs, failure-stage logs, worker cancellation and RSS sampling. API-only runs omit unused PNG rendering. Scientific output and trajectory equality and offline PNG generation are tested. All 108 Python tests passed. [Linux Docker run](https://github.com/nerfalmiralti-max/physig/actions/runs/49073433842) at 0.15 CPU and 512 MiB returned all 300 frames in 108.902 s for the controlled 10-second portrait equivalent. Hosted verification of the new worker requires a separate rollout. [Nine loopback browser uploads](artifacts/codec-probe/local.json) reached export. The single-second 4K recording had insufficient evidence. [Exploratory tracking probe](artifacts/tracking-shift-probe/summary.json) has 20 synthetic scenes and no weight updates. Avoid claims of reliable tracking on actual nuts or moving cameras.

### Mobile acceptance and recovery · 2026-12-13

The phone workflow now orders recording, video and pivot, analysis, then report. Only the bundled example offers the known pivot. The report shortcut, simulator section links and guide were inspected at phone widths. Seven routes fit six widths from 320 to 768 CSS pixels. An additional loopback check resolved 30 unique internal links without external requests. [Screenshots and architecture](docs/MOTION_WORKSPACE.md).

The Preview at 058abb4 completed a clean mobile 5 s portrait upload to the older Render API in 86.234 s to response. It reported 150 observations, 30 scored future frames and ambiguous models. The browser logged an unsafe header read. Revision 08c2c01 only reads IDs from browser-visible response headers. The new server still exposes IDs for 429 recovery. The real local intake deadline [returned 408 after 60.016 s](artifacts/codec-probe/restart.jsonl). The retry and a fresh Uvicorn process produced identical trajectories, decisions and evaluation.

Local build and typecheck passed with 10 workflow tests and four numerical simulator tests. One offline touch recovery run reported a canceled browser download after successful analysis. Two immediate repeats passed without changes. The cause is unresolved. Keep offline copies of reports before a demonstration. [Russian audit and outstanding risks](artifacts/codec-probe/AUDIT_RU.md).

The current verified Preview is `08c2c01` on the existing [public laboratory alias](https://physig-git-preview-pendulum-lab-nerfalmiralti-5552s-projects.vercel.app/lab). Nine applicable hosted scenarios passed in 64.62 s including exact WebM export and reopen. A separate [mobile-emulated MP4](artifacts/codec-probe/preview-mobile.json) reached HTTP 200 in 82.309 s and a verified JSON download with no console error. The ambiguous decision and 0.03055281 rad RMSE matched the earlier run. Final regression checks passed 108 Python tests in 42.65 s, the 124-case research plot check and five consecutive offline exports of the same report. The public API still runs 429de6e. No production release or scientific milestone advancement.

### Scientific engine upgrade · 2026-12-13

The authorized follow-up freezes cosmetic work. At caa567f the baseline passed 108 Python, 10 browser, one recovery and four simulator checks. A new isolated Render Free service, manual deploys only, reproduced HTTP 504 on the same 745491-byte portrait input after 121.258 s. The live API also timed out. The 5 s staging upload took 82.725 s. [Initial measurements](artifacts/engine-v3/stage-before.jsonl). The new hybrid search uses measured patches at every timestamp, periodic global checks and immediate retry after a weak or missing candidate. The separate optional nut classifier is synthetic only. Compare the [model evidence](docs/NUT_TRACKING.md) with physical trials before deployment. Production remains unchanged.

### Engine staging and lighter interface · 2026-12-14

- Continue on `codex/motion-workspace`. The scientific deployment is pinned to `5a5bb0abba3c910f999782fa41f4386a3d5a7da7` on [Render Free staging](https://physiq-engine-stage.onrender.com/health). A first Live status still served the old health shape. The clean rebuild was verified by the public SHA, model hashes, request logs and seven HTTPS responses. The default `learned` mode uses hybrid search there. Keep `method=nut` experimental. [Engineering notes and skills](docs/ENGINE_UPGRADE.md) · [Russian report](artifacts/engine-v3/REPORT_RU.md).
- [Hosted results](artifacts/engine-v3/stage-after.jsonl) on synthetic portrait inputs with a ready server and fresh workers gave 29.988 s median for 5 s (n=2), 48.688 s for 10 s (n=3, worst 52.689 s), 85.500 s for 20 s and 116.593 s for 30 s (both n=1). All succeeded. The 30 s clip used 115.058 of 120 worker seconds. No reliable sub-30-second hosted result or idle-start guarantee. An initial browser run to stage used a test-only destination override and verified downloaded JSON against XHR. Vercel now has a branch-specific Preview URL for this API. Both exact Preview origins are allowed on staging. See [deployment details](docs/WEB_DEPLOYMENT.md).
- A bounded optional independent calibration header, stage timing, model/revision metadata and memory guard are documented in the [API contract](backend/README.md). The [paired comparison](artifacts/engine-v3/paired.jsonl) preserved model decisions and availability on 11 cases. The locked synthetic nut arm localized 413/558 visible centers within 4 px versus 32 for the disk classifier and zero for the classical method. Weak contrast yielded zero correct localizations. The [abstention audit](docs/ABSTENTION_PROTOCOL.md) and [blind field protocol](docs/REAL_WORLD_PROTOCOL.md) are separate. No physical M14 or smartphone validation.
- The owner subsequently requested a simpler visual design and lower animation memory. The overview, pendulum illustration and laboratory setup were refined. A later request adapted the supplied React Bits branch pattern to all seven PHYSIQ routes. Keep the interactive square grid. The two groups fold independently, a compact rail is available on desktop, and phones have a drawer with a close button and Escape support. At 390 px the dot-field buffer fell from 709605 to 174990 pixels. [Rendering checks](artifacts/engine-v3/motion-after.json) include short taps at 320 and 390 px. Three tested sizes recorded zero settled idle draws. Local checks passed 158 Python tests, four simulation checks, eleven browser scenarios, one recovery scenario, typecheck, the production build and three rendering sizes. The full phone-emulated codec repeat passed nine exports after an interrupted MOV in the first run.
- [Vercel branch Preview](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) at `d9e6eab` passed direct seven-route desktop/mobile checks and the branch navigation test. The [anonymous browser export](artifacts/engine-v3/mobile-branch.json) used the configured staging URL without rewriting requests. The 10 s synthetic MP4 returned 200 in 48.183 s, 300/300 observations, ambiguous models, 60 forecast pairs, tracked RMSE 0.03047 rad and a matching downloaded report and trajectory. Sampled cgroup peak in that run was 235.742 MiB.
- Keep the public site and stable API separate from this staging evaluation. Next release gates are real sessions and device trials, idle-start and longer-job reliability, ingress controls and owner review. No new physical system, paid resource or production promotion.

### Integrated candidate

**17 December 2026 · codex/motion-workspace · [stage code 4b2c7de](https://github.com/nerfalmiralti-max/physig/commit/4b2c7de6f42597e739a3cbfa7067e73c9a7bfd02).** This entry supersedes earlier operational status. Keep prior results under their original revisions. [Roadmap](ROADMAP.md) · [Full report in Russian](artifacts/rc-5-9/REPORT_RU.md) · [Owner actions](artifacts/rc-5-9/OWNER_RU.md).

- The browser supports optional advanced measurements via X-Physiq-Calibration and explicit experimental nut-v1 selection. Default learned tracking still works without the header. Time-corrected graph selection seeks the recorded video timestamp. A hosted 2:1 clock test verified this distinction, rejection of incomplete measurements, API echo, saved report recovery and new-session reset. On a rendered disk, the experimental nut path withheld an inference. The Research page separates synthetic evidence, pilot and pending independent validation.
- Phase 5 is digitally prepared. [Lab-01](hardware/lab01/README.md) has seven checked meshes, seven rejection cases, a passing host test and a compiled generic ESP32 sketch. The actual controller, fit, containment, safe wiring and release repeatability are unverified. Leave the firmware disabled until component-specific checks are complete.
- Phases 6–7 have a [field workflow](docs/FIELD_STUDY.md) and a [synthetic rehearsal](artifacts/field-workflow/README.md). The same four trajectory CSV hashes and scientific metrics were obtained twice with one sealed 201-frame rendered disk. No physical pilot or independent locked evaluation is available. New sessions, human marks and references are required. Keep real recordings in private storage. Never publish the private tree. The earlier two-length plan is historical. Up to 72 approved baseline trials are now proposed, subject to safety and actual feasibility.
- Phase 8 reached [Vercel Preview](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) and the separate Render Free [staging service](https://physiq-engine-stage.onrender.com/health) on the same code. [Health](artifacts/rc-5-9/health-live.jsonl) reported a shared Docker budget of eight admitted uploads per minute and unchanged model hashes. [Browser export](artifacts/rc-5-9/mobile-release.json) matched the API after 49.064 s for a generated portrait 10 s recording, with 300 observations, ambiguous models, 60 pairs and tracked RMSE 0.0304705 rad. Emulation only. The [serial staging series](artifacts/rc-5-9/HOSTING.md) completed 8/8 analyses versus 7/8 before the change. Seven successful matched rows had identical trajectory hashes, decisions and forecast RMSE. The 30 s request had only 0.105 s of worker margin after an earlier timeout. Use 5–10 s examples and one operator. Do not infer general reliability from these tests.
- [Python](artifacts/rc-5-9/python-tests.json) passed 169 tests, up from 158 at baseline. TypeScript, Next build, four simulation tests, eleven browser workflows, one recovery, one calibration and one [offline rehearsal](docs/OFFLINE_DEMO.md) passed. External browser requests were blocked and none observed. No new Linux CI outcome, physical Android/iOS or event-site acceptance confirmed.
- Phase 9 has [English drafts](competition/README.md) and a [reproduction and rollback guide](competition/reproducibility/README.md). The earlier benchmark snapshot is labeled in figures. Confirm student contributions, permissions, registration category, English video, live defense and [rules](docs/COMPETITION_REQUIREMENTS.md) before submission. No paid resources, production promotion or competition submission. Production was last observed READY at 429de6e on main. Preview documentation updates can have a newer Git hash than the deployed scientific image.

## 19. Final Objective

PHYSIQ should become a credible, independently testable AI technology that demonstrates genuine scientific and engineering depth.

Do not optimize for superficial impressiveness.

Build technology that survives critical examination.

Every important claim must have evidence. Every important result must be reproducible. Every important limitation must be acknowledged.
