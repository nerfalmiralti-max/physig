# PHYSIQ roadmap

The owner authorized the integrated pendulum work in Phases 5–9. The version rows below retain the earlier roadmap. Approval of this preparation does not authorize other physical systems, spending, competition submission or production replacement.

## Current gates · 17 December 2026

| Phase | Verified deliverable | Remaining gate |
| --- | --- | --- |
| 5 | [Lab-01](hardware/lab01/README.md) CAD, seven STL checks, controller tests and ESP32 compile | Actual component identification, clearance review, printing, assembly and acceptance measurements |
| 6 | [Capture and annotation workflow](docs/FIELD_STUDY.md), private storage and sealing | New physical pilot, independent labels, development and locked sessions |
| 7 | [Four-arm synthetic replay](artifacts/field-workflow/README.md) and Research page | Frozen independent physical evaluation, reference uncertainty, release comparison and independent operator |
| 8 | [Isolated release](docs/WEB_DEPLOYMENT.md), browser calibration, guarded Docker service, [offline rehearsal](docs/OFFLINE_DEMO.md) | Long-request reliability, physical phones and event laptop rehearsal, wider access controls |
| 9 | [English drafts](competition/README.md), presentation, figures and defense | Student authorship, eligibility and disclosure review, final evidence, English video and owner approval |

[Measured results](artifacts/rc-5-9/REPORT_RU.md) · [Owner checklist](artifacts/rc-5-9/OWNER_RU.md)

## Version history and longer-term scope

| Milestone | Scope | Evidence for the owner's review |
| --- | --- | --- |
| v0.1 · Scientific foundation | Single planar pendulum, fixed camera and supplied pivot. Learn visual bob detection, compare linear, nonlinear ideal and nonlinear damped ODEs, and forecast a chronological holdout. | Executed tests, fixed evaluation configuration, per-scenario outputs, three matched benchmark arms, interval availability and observed coverage, failed cases and reproducible commands. [Experiment report](EXPERIMENTS.md) |
| v0.2 · Scientific reliability and experimental validation | Reference-clock and geometry calibration, uncertainty and mismatch assessment, challenging synthetic clips, and blinded smartphone trials. | Frozen synthetic suites and a runnable recording workflow. Independently measured physical releases and their annotations remain outstanding. [Recording protocol](docs/REAL_WORLD_PROTOCOL.md) |
| v0.3 · Equation identification research, provisional | Compare the pendulum library with weak or integral sparse identification if the data distinguish candidate terms. Decide separately whether to authorize any additional physical system. | Stable terms across releases, conditioning diagnostics and held-out predictions compared with direct trajectory fitting. [Feasibility study](RESEARCH.md) |
| v0.4 · Application and API, authorized pendulum scope | Next.js browser laboratory, direct upload to a separate scientific worker, pivot selection, uncertainty, held-out prediction, simulation replay and JSON export. | [Deployment and verification](docs/WEB_DEPLOYMENT.md). The hosted API and production browser workflow passed the synthetic video-to-report check on 2026-12-11. The [spatial interface preview](docs/SPATIAL_PREVIEW.md) awaits visual approval. An independent student or teacher trial remains open. |
| v0.5 · Independent benchmarking, provisional | Freeze a release, publish an evaluation protocol and compare with a reproducible external method and manual video analysis. | Independent reproduction on new sessions, documented compute cost and paired differences with uncertainty. |
| v0.9–1.0 · Audit and competition release, provisional | Verify student authorship and disclosures, software and science, reproducibility, event requirements, submission documents and live demonstration. | An honestly attributed English PDF, accessible short demonstration and a team that can operate and defend the working system. [Competition rules and dates](docs/COMPETITION_REQUIREMENTS.md) |

The authorized v0.4 work now includes the [multi-page laboratory and mobile workflow](docs/MOTION_WORKSPACE.md) and a separate [incident investigation](artifacts/codec-probe/AUDIT_RU.md). Seven routes, a guided phone calibration flow, simulation, local report persistence, recovery and JSON export passed browser checks. The public Preview at `08c2c01` passed nine applicable browser scenarios and a [five-second portrait upload](artifacts/codec-probe/preview-mobile.json) using the existing Render API. Check intermittent canceled downloads in offline rehearsals. Production replacement requires owner approval.

The [incident investigation](artifacts/codec-probe/) reproduced a 120-second timeout on a 10-second portrait clip. As of 2026-12-14 the [engine upgrade](docs/ENGINE_UPGRADE.md) passed the isolated Render retest, a mobile-emulated browser export and the paired synthetic comparison. A separate optional nut SVM, independent calibration header, resource diagnostics and blinded field tooling are available. The owner-requested lighter animation, simplified laboratory entry and grouped navigation across all seven routes passed local checks, including a mobile drawer and touch response on the overview grid. The [branch Preview](https://physig-git-codex-motion-workspace-nerfalmiralti-5552s-projects.vercel.app/) passed seven-route checks and a [direct hosted report export](artifacts/engine-v3/mobile-branch.json) in an emulated mobile browser. Production remains separate.

Before release, verify the original complaint with permission, test actual Android and Mobile Safari devices and independent M14 releases, measure idle starts, and improve the margin on longer uploads. The warm 10-second median was 48.688 seconds. The single 30-second case used 115.058 of 120 worker seconds. Preserve the offline demo and single-slot admission. [Open issues and test results](artifacts/engine-v3/REPORT_RU.md).

Real-world validation, student contributions, practical usefulness and competition readiness require their own evidence. Proposed milestones carry no completion dates or award forecasts.
