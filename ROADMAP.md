# PHYSIQ roadmap

The owner authorized the pendulum web application and API alongside v0.2 experimental validation in December 2026. Physical trials remain open.

| Milestone | Scope | Evidence for the owner's review |
| --- | --- | --- |
| v0.1 · Scientific foundation | Single planar pendulum, fixed camera and supplied pivot. Learn visual bob detection, compare linear, nonlinear ideal and nonlinear damped ODEs, and forecast a chronological holdout. | Executed tests, fixed evaluation configuration, per-scenario outputs, three matched benchmark arms, interval availability and observed coverage, failed cases and reproducible commands. [Experiment report](EXPERIMENTS.md) |
| v0.2 · Scientific reliability and experimental validation | Reference-clock and geometry calibration, uncertainty and mismatch assessment, challenging synthetic clips, and blinded smartphone trials. | Frozen synthetic suites and a runnable recording workflow. Independently measured physical releases and their annotations remain outstanding. [Recording protocol](docs/REAL_WORLD_PROTOCOL.md) |
| v0.3 · Equation identification research, provisional | Compare the pendulum library with weak or integral sparse identification if the data distinguish candidate terms. Decide separately whether to authorize any additional physical system. | Stable terms across releases, conditioning diagnostics and held-out predictions compared with direct trajectory fitting. [Feasibility study](RESEARCH.md) |
| v0.4 · Application and API, authorized pendulum scope | Next.js browser laboratory, direct upload to a separate scientific worker, pivot selection, uncertainty, held-out prediction, simulation replay and JSON export. | [Deployment and verification](docs/WEB_DEPLOYMENT.md). The hosted API and production browser workflow passed the synthetic video-to-report check on 2026-12-11. The [spatial interface preview](docs/SPATIAL_PREVIEW.md) awaits visual approval. An independent student or teacher trial remains open. |
| v0.5 · Independent benchmarking, provisional | Freeze a release, publish an evaluation protocol and compare with a reproducible external method and manual video analysis. | Independent reproduction on new sessions, documented compute cost and paired differences with uncertainty. |
| v0.9–1.0 · Audit and competition release, provisional | Verify student authorship and disclosures, software and science, reproducibility, event requirements, submission documents and live demonstration. | An honestly attributed English PDF, accessible short demonstration and a team that can operate and defend the working system. [Competition rules and dates](docs/COMPETITION_REQUIREMENTS.md) |

The authorized v0.4 work now includes the [multi-page laboratory](docs/MOTION_WORKSPACE.md) and a separate investigation of an external upload failure. Seven routes and local report persistence passed local browser checks. Production replacement requires owner approval.

The [incident evidence](artifacts/codec-probe/) includes a public 120-second worker timeout on a 10-second portrait clip, short public uploads, clean-browser checks and container results. Before release, retest the revised service on the intended host and collect independent mobile recordings. A 30-second input ceiling is not a runtime guarantee.

Real-world validation, student contributions, practical usefulness and competition readiness require their own evidence. Proposed milestones carry no completion dates or award forecasts.
