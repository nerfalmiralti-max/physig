# PHYSIQ oral defense workshop

Use these prompts for a student-led rehearsal. Rotate roles, inspect real code and explain a counterexample. A student who cannot reproduce a result should identify the gap. This guide records engineering facts and proposed tests. It does not certify any student's personal work.

## The problem and the AI

1. **What does a student learn by using this?** A predictive curve can coexist with several plausible laws. The report lets the student inspect the evidence behind both conclusions. A classroom benefit study remains open.
2. **Which step learns from examples?** The visual classifier assigns a score to each candidate image patch. The local model file contains fitted weights. Deterministic numerical code then fits the dynamics.
3. **Why choose a linear support vector machine?** A small feature vector can encode contrast around an expected bob. A linear score is inexpensive on a CPU and easy to inspect. There is no universal claim that it beats deeper models.
4. **Can the software work without machine learning?** A classical comparator thresholds grayscale pixels, removes small artifacts and scores contours. It can work on simple footage. A matched trial asks where learned appearance helps.
5. **How did the standard classifier train?** The renderer generated 4,800 labeled patches. Correctly centered disks compete with negatives such as edges and poorly positioned objects. Training penalizes margin violations and large weights.
6. **Why can a classifier that passes a patch test miss the bob?** A proposal stage can miss it first. An image may also contain a new texture, poor contrast, glare or a distractor. Track coverage and position error directly.
7. **What does a score of 0.8 mean?** Check which score is displayed. A transformed positive SVM margin is a relative strength. No empirical calibration establishes an 80% probability. Classical circularity has a different meaning.
8. **How could you demonstrate that the learned score matters?** Inspect the regression that sets weights to zero and the intercept negative. It prevents acceptance in the learned path while the classical detector can still find the disk. Keep released weights intact.
9. **Why does a metal nut need a separate experiment?** Its hole reveals background and its faces reflect light in different directions. The disk classifier relies on a center that differs from the surroundings.
10. **What changed in nut-v1?** Ring-oriented proposals and 30 radial features support a separate linear classifier. It trained on 4,000 positive and 8,000 negative patches. Development failures motivated its margin cutoff of 1.5.
11. **What evidence favors nut-v1?** On seven locked synthetic clips it placed 413 of 558 visible centers within four pixels. The original disk method reached 32 and the classical method zero. The proposal and decision rules also differ, so this comparison cannot isolate the weights.
12. **Where did the experiment fail?** The weak-contrast clip produced no correct hollow-bob centers out of 81. Five partly visible frames were also missed. The team cannot yet claim reliable M14 tracking.

[Visual methods](../../docs/AI_COMPONENT.md) · [Nut experiment](../../docs/NUT_TRACKING.md) · [Tracking tests](../../tests/test_vision.py)

## Following motion and fitting equations

13. **How does hybrid search save work?** Recent positions suggest a local region. Fewer pixels need repeated filtering. A periodic full scan and immediate recovery search reduce the risk of losing the object.
14. **Can the search invent measurements?** A suggested location alone cannot pass the visual test. Missing evidence leaves a gap. Check the timestamp and detection state on the exported row.
15. **What can a local search miss?** A stronger competing object outside its crop. Periodic global checks help but cannot prove that the tracker retained identity.
16. **How is camera motion checked?** Optical flow on background details can expose a moving camera. A textureless background can leave stability unknown, even if the bob is very visible.
17. **How is the angle measured?** With image y pointing downward, take atan2 of horizontal displacement and downward displacement relative to the pivot, correcting for the reference vertical. Confirm that both axes use comparable scales.
18. **Why does a one-pixel error matter?** For a small perpendicular offset, angular error is approximately offset divided by radius in pixels. A one-pixel shift on a 100-pixel radius gives roughly 0.01 rad. Radial error behaves differently.
19. **What if the pivot is wrong?** The same fixed offset affects each angle differently as the bob moves. Recheck the physical pivot independently and test sensitivity over the recorded measurement bounds.
20. **Which equations can you identify?** Small-angle, nonlinear ideal and nonlinear with linear velocity damping. Every conclusion is conditional on this set.
21. **Why should larger angles matter?** The cubic term in the sine expansion grows with amplitude. At 60 degrees, θ is about 1.047 rad while sin θ is about 0.866. This difference affects acceleration and period.
22. **Can you discover an arbitrary law?** The candidate equations are fixed. A sparse library method like SINDy addresses a broader search problem and has different assumptions. The current output cannot establish discovery of a new law.
23. **How do you estimate parameters?** Fit the initial state and coefficients on early observations using bounded nonlinear least squares with soft-L1 loss. Numerically integrate the nonlinear equations. Inspect convergence and parameters that reach their bounds.
24. **Why avoid differentiating image positions twice?** Differencing amplifies small position errors, particularly as frame spacing shrinks. Forward simulation compares angles directly.
25. **Why use a separate solver?** A simulation from the fitted state with DOP853 checks the trajectory independently of the training integrator. It still assumes the same equation.
26. **How do you compare equations fairly?** Use the same valid timestamps in each segment. Compare median absolute validation errors and require additional evidence before favoring damping. A narrow gap can leave the result ambiguous.
27. **What is the difference between ambiguity and rejection?** Ambiguity leaves multiple explanations or incomplete separation. Rejection can mean poor fit, unreliable geometry or too few observations. Read the reason and the forecast status independently.
28. **How can an ambiguous result still forecast?** Two models can stay close for the next swing. The report can use a specific predictor while acknowledging that observations do not distinguish the generating law.
29. **What prevents future leakage?** Split original rows chronologically before dropping gaps. Fit on 60%, compare on 20% and score the final 20%. Never reset the simulation using later observations. Inspect the future-perturbation audit.
30. **Does held-out error tell you the whole truth?** Only paired measurements enter the tracker-based score. Selective missing frames can remove hard cases. Report the denominator and compare with independent labels where available.

[Physical method](../../docs/PHYSICS.md) · [Audit probes](../../artifacts/audit_checks.json) · [Rejection logic](../../docs/MODEL_MISMATCH.md)

## Measurement and evidence

31. **Why can you estimate only g/L?** Multiplying gravity and length by the same factor leaves the ideal angular equation unchanged. A recording of angles and time cannot tell those pairs apart.
32. **When could you discuss gravity?** Supply an independent effective length and clock with uncertainty, verify geometry and check the point-pendulum assumptions. A gravity estimate then remains conditional.
33. **How does a clock error affect k?** Stretching displayed time by a factor s divides apparent k by s squared. The apparent forecast can still be good against the same faulty clock.
34. **How is uncertainty measured?** Compare the original fit with refits omitting contiguous training blocks. Combine admissible parameter ranges where available. The single-model covariance and the wider envelope answer different questions.
35. **Is the interval a guarantee?** Selection, short records and systematic errors can defeat coverage. On 180 supported synthetic cases, 116 of 124 issued coefficient ranges covered the generator. Fifty-six cases had no range.
36. **Is there an uncertainty band for future positions?** No calibrated trajectory band is issued. A parameter interval and the illustrative simulation's sensitivity display should never be described as a prediction interval.
37. **What does abstention cost?** In the small synthetic challenge, four of nine supported trials lost physical acceptance through rejection. Three lacked sufficient observations. Track lost yield alongside false acceptance.
38. **Did every unsafe case get rejected?** Nine of twelve were rejected and three stayed ambiguous in the physical interpretation audit. The sample is too small for a broad safety guarantee. Earlier model-only runs include false acceptances.
39. **What makes a real test independent?** Keep pilot, development and locked sessions separate. Freeze code, model hashes and metrics before scoring. Never use the locked cases to choose the next threshold and keep calling them unseen.
40. **Why collect two annotations?** Independent marks expose uncertainty in the reference itself. Compare centers only when both are visible, count visibility disagreements and report the common denominator.
41. **What if the weight is invisible?** Mark its visibility state and leave the center absent. A forced coordinate would corrupt the human reference.
42. **Why avoid counting every frame as an independent trial?** Nearby frames share lighting, calibration and trajectory. Use releases as trials, track shared sessions and report uncertainty at an appropriate grouped level.
43. **How would you measure performance on physical footage?** Compare methods on the same inputs, pivots and clocks. Report human-reference position and angular error, misses, false detections, forecasting availability, future error and rejection outcomes separately.
44. **Why make a release rig?** Fixed geometry and repeatable starting conditions could reduce experimental variation. Software can also accept a free-standing tripod recording.
45. **How would you test the servo?** Match length, target angle, lighting and bob across manual and automated releases. Measure launch angle spread, initial velocity, periods and trajectories. A servo could introduce a push, so either outcome is possible.
46. **Have you assembled it?** No physical acceptance evidence accompanies this draft. Show design files as plans. Introduce tested hardware only after genuine assembly, safety review and measured releases.
47. **What is the proposed sample size?** Three lengths times four angles times two lighting conditions gives 24 settings. Three independent releases per setting would yield 72 trials where safe. Pilot, unsupported and release-comparison groups remain separate.

[Field protocol](../../docs/REAL_WORLD_PROTOCOL.md) · [Uncertainty](../../docs/UNCERTAINTY.md) · [Abstention audit](../../docs/ABSTENTION_PROTOCOL.md)

## Engineering and responsibility

48. **What was the measured speed improvement?** A single matched 300-frame Linux profile took 68.19 seconds globally and 19.89 seconds with hybrid search. Hosted latency also includes different CPU scheduling and request handling.
49. **Is the public service reliable for long recordings?** A 30-second synthetic clip used about 115 of 120 worker seconds in one baseline request. That leaves little margin. Keep the local demonstration ready.
50. **What happens when the server is busy?** One job occupies the processing slot. A second request can receive 429 with retry guidance. A network failure does not itself prove that the remote worker stopped.
51. **How do you demonstrate offline?** Install and build first. Run the browser application and Python service on the same computer. Disconnect the network, load the synthetic example, mark the pivot and export the report. Verify the output file opens.
52. **What is original here?** The proposal scoring, temporal search, conditional model comparison and their shared audit trail form a project-specific implementation. SVMs, numerical fitting and video analysis have extensive prior art. No priority claim follows.
53. **Who built each component?** Use the contribution ledger and show actual commits, lab notes or test records for each student. No student role is verified here. A student who reproduced a result should describe reproduction accurately.
54. **How did AI assistants help?** Codex agents produced substantial code, experiments, engineering drafts and documentation. This must be disclosed. A team cannot claim that output as independently authored simply because it can describe it.
55. **What should the jury inspect first?** Invite a choice. Open the learned score and its test, then the time partition and one exported trajectory. Explain where each value came from and which assumptions remain untested.
56. **What would change your conclusion?** A locked comparison showing low real coverage, persistent false acceptance or no practical advantage would narrow the supported scope. Preserve those results and report them alongside successes.

[Performance experiments](../../docs/ENGINE_UPGRADE.md) · [Related work](../../RESEARCH.md) · [Contribution record](../authorship/README.md)
