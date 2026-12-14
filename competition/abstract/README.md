# PHYSIQ | Registration draft

**AI Solutions · INFOMATRIX Asia 2027 · English**  
Working text for the registration portal. Confirm the live field limit, team details and student ownership before submission.

## From a pendulum video to a testable prediction

A pendulum can trace a smooth curve even when its camera angle, timebase or physical model is wrong. PHYSIQ helps students test how much a recording can actually establish. The user marks the suspension point. A locally trained support vector machine scores candidate bob locations, and a motion check uses previous frames to narrow the search. The software preserves missing observations, converts positions to angles and compares linear, nonlinear and damped pendulum equations. A later segment tests forecasts without refitting.

On 180 synthetic trajectories generated within this model family, PHYSIQ issued 128 forecasts. Their median future angular error was 0.00614 rad, measured as root mean squared error per trial. On 96 synthetic cases outside the family, 12 still received an incorrect unique interpretation. These results motivate a blinded comparison against human annotations from independent recording sessions. Physical accuracy and the repeatability of the proposed release mechanism remain unverified.

The browser laboratory supports local analysis, replay and report export. Independent measurements are required to separate gravity from length.

---

Internal preparation note. Check the [archived evaluation](../../artifacts/reliability-v02-locked/summary.json) and [authorship record](../authorship/README.md) before copying. No participation, acceptance or physical validation is implied.
