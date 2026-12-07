# Pendulum physics and inference

## What the camera measures

The input is a time series of angular displacement from the downward vertical. For image coordinates with the positive vertical axis pointing down, a pivot at \((x_p,y_p)\) and the bob center at \((x_b,y_b)\), the signed angle is \(\theta=\operatorname{atan2}(x_b-x_p,y_b-y_p)\). Camera roll changes the zero. Perspective can change amplitudes, waveform and apparent bob radius. Pixel length cancels in this angle only when the image preserves angles in the plane of motion, to the required accuracy. A fixed camera normal to that plane and a visible stationary pivot reduce these errors.

The model assumes a point mass on a massless inextensible link, constant length, constant gravitational field, planar libration, a fixed pivot and a consistent timebase. It excludes forcing, dry friction, support motion and out-of-plane motion. A compound pendulum has a different restoring coefficient, \(mgd/I\), involving the center-of-mass offset \(d\) and moment of inertia \(I\).

| Symbol | Meaning | Unit |
| --- | --- | --- |
| \(t\) | Time from first supplied timestamp | s |
| \(\theta,v=\dot\theta\) | Angle, angular velocity | rad, rad/s |
| \(k\) | Effective squared angular frequency in the linear model or \(g/L\) under the point-pendulum assumptions in the nonlinear models | s⁻² |
| \(c\) | Viscous angular damping coefficient after division by inertia | s⁻¹ |
| \(\theta_0,v_0\) | State at first timestamp, including when its angle is missing | rad, rad/s |

## Three candidate equations

About the pivot, the moment of inertia is \(mL^2\). Gravity generates torque \(-mgL\sin\theta\). Adding viscous torque \(-b\dot\theta\) and dividing by \(mL^2\) gives \(k=g/L\) and \(c=b/(mL^2)\).

| Candidate | Acceleration | Interpretation |
| --- | --- | --- |
| linear | \(-k\theta\) | Small angular displacement and negligible damping |
| ideal | \(-k\sin\theta\) | Finite-amplitude libration and negligible damping |
| damped | \(-k\sin\theta-cv\) | Finite-amplitude libration with constant linear angular drag |

The small-angle approximation has a fractional restoring-term error of approximately \(\theta^2/6\) near zero. The nonlinear period depends on amplitude. For a release from rest at amplitude \(A\), the ideal period is \(4K(m)/\sqrt{k}\), where the elliptic **parameter** used by SciPy is \(m=\sin^2(A/2)\). The NIST expression uses the modulus \(\sqrt{m}\). The test suite compares the trajectory with the corresponding Jacobi elliptic solution. [NIST DLMF, §22.19(i)](https://dlmf.nist.gov/22.19#i)

All positive pairs \((ag,aL)\) have the same ratio as \((g,L)\). An angular movie with timestamps therefore identifies one restoring coefficient. For linear motion the active frequency is \(\sqrt{k}\). Damping estimation also requires resolved changes in the oscillation envelope. Calculating gravity from \(k\) requires an independently measured effective length and the physical assumptions above. Calculating length from \(k\) requires external knowledge of gravity. The estimator outputs \(k\), \(c\) and initial state. An assumed value of gravity or a length in pixels contributes no independent information about the ratio.

## Training, selection and forecasting

Rows retain their original timestamp order. The partition boundaries are \(\lfloor0.6N\rfloor\) and \(\lfloor0.8N\rfloor\), calculated before excluding missing measurements. For irregular sampling these are fractions of row count. Each candidate receives the same valid training observations. Neither initialization, robust residual scale, optimization nor uncertainty estimation uses validation or future angles.

1. Estimate a training angular scale \(s\) from the median absolute deviation of each interior angle relative to time-weighted linear interpolation of its neighbors. Normalize for the variance of the three noise terms and apply a 0.001 rad floor. This scale can include curvature, tracking artifacts and correlations.
2. Scan frequencies between \(\sqrt{0.1}\) and \(10\) rad/s with a clipped harmonic regression including an intercept. Its fitted phase and amplitude and the change in the early/late amplitude envelope initialize the ODE. The intercept initializes the frequency search only. The physical equations assume known downward vertical.
3. Minimize soft-L1 loss of angular residuals with a bounded trust-region method, two deterministic initial states and up to 65 function evaluations per start. Keep the lowest converged training cost. For nonlinear equations LSODA integrates the state and its sensitivity to each parameter. The linear training solution and Jacobian use the closed form. Candidates report convergence count, evaluation count, optimizer termination, bounds, residual lag-one correlation and train/validation errors. Nearby initializations can converge to the same secondary optimum. [SciPy least squares](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html)
4. Compare median absolute validation residuals. Report ordinary RMSE as well. An additional damping parameter earns preference over the nested ideal model only when its interval has a lower endpoint above \(10^{-6}\) s⁻¹ and its improvement exceeds \(\max(0.0015\ {\rm rad},0.22s)\). When other eligible fits differ by at most that margin, return an ambiguous identification and keep the best validation predictor. These are resolution heuristics. Correlation and robust fitting complicate a likelihood interpretation of information criteria, so the comparison uses future validation performance and a nested-model rule.
5. Starting from the fitted initial state, integrate afresh with DOP853 at **all** supplied times, using relative tolerance \(2\times10^{-9}\) and absolute tolerance \(10^{-10}\). The validation or held-out observations never reset the simulation. Reporting separately measures errors over the held-out segment and its early and late halves. A simulation after manually changing initial conditions is an unvalidated counterfactual. [SciPy initial-value solvers](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html)

The optimization bounds are \(0.1\le k\le100\) s⁻², \(0\le c\le3\) s⁻¹, \(-\pi\le\theta_0\le\pi\) rad and \(-24\le v_0\le24\) rad/s. The simulator accepts general finite states, \(k>0\), and nonnegative \(c\) for the damped model. The inference thresholds below restrict its useful operating range.

## Failure and ambiguity

| Output status | Trigger and meaning |
| --- | --- |
| ok | One candidate passes the comparison, or a requested fixed hypothesis fits adequately. This is conditional on the tested library and observation geometry. |
| ambiguous | Adequate candidates achieve similar validation errors, or a requested competitor failed to fit. selected_model is null. forecast_model identifies which successful fit supplies the trajectory and conditional intervals. |
| insufficient_data | Fewer than 16 valid training or 5 valid validation angles, low excitation, unresolved oscillation, or an ill-conditioned/boundary estimate of \(k\). |
| model_mismatch | The winning candidate's training or validation median absolute residual exceeds the specified adequacy margin. |
| fit_failed | None of the requested candidates achieved a converged, numerically usable fit. |

Let \(a=(Q_{90}-Q_{10})/2\) be the robust spread of the training observations. The excitation gate requires \(a\ge\max(0.012\ {\rm rad},1.7s)\). The training segment must span at least 0.95 estimated cycles with a median sampling interval of at most one sixth of the estimated period. The adequacy margin is \(\max(0.03\ {\rm rad},0.30a,3.5s)\). The constants are engineering choices. Noise, short validation segments and uneven timing can change which equation is distinguishable. Uneven gaps can also hide cycles despite a good median sampling interval.

The acquisition checks bound the frequency search before allocating a grid. That grid has at most 4096 frequencies over the supported range. Adjacent frequencies accumulate at most 0.5 rad phase difference across the measurement window. Together these choices give about 211 s of supported training duration. The full timestamp sequence must be contiguous to within the larger of 2 s and 15 median training frame intervals. The training-angle checks also apply this gap limit to consecutive measurements and the recording boundaries within training. Timestamps are in seconds. A median frame interval above \(\pi/(3\sqrt{0.1})\) s fails the coarse sampling check. These heuristics can reject a long but usable recording. A seconds/milliseconds mistake can occasionally survive these tests, so acquisition metadata still matter.

The JSON field **admissible_models** lists converged, adequate hypotheses within the validation margin after the nested-model and sensitivity checks. **comparison_complete** reports whether every requested fit succeeded. **k_meaning** identifies the interpretation of the best forecast's point estimate. Each candidate reports its own interpretation. **uncertainty.conditional_on_model** names the equation for the local interval. **admissible_k_point_range** gives the smallest and largest point estimates among admissible models. The range summarizes variation between fitted hypotheses and has no statistical coverage claim.

In the synthetic development scenario ideal_large/221, both ideal and linear fits were admissible. Their \(k\) estimates were 10.7265 and 9.6888 s⁻² respectively. The linear fit absorbs the finite-amplitude period shift into its effective frequency. The local interval for the ideal fit covered 10.7184–10.7346 s⁻² and excluded the linear point estimate. Converting that interval to an unconditional error bar for \(g/L\) would discard the larger uncertainty about the form of the equation.

Poor agreement can reveal a violated assumption. Good agreement can also occur for an incorrect mechanism. For example, the development scenario forced/224 returned an ambiguous result with a linear forecast and \(k=2.587\) s⁻². External forcing at nearly constant frequency can produce a trajectory that appears consistent with a free oscillation over the observation window. A future perturbation or independent trial is needed to examine this possibility.

## Local uncertainty and temporal dependence

For the training residual \(r_i=\hat\theta_i-\theta_i\), let \(J_i\) be its row of parameter sensitivities. For nonlinear systems these follow \(\dot S=f_x S+f_p\) alongside the state. The initial sensitivities of the two state components to their respective initial conditions are one. Independent central perturbations of a DOP853 simulation check the LSODA sensitivities in the tests.

For soft-L1, \(\psi(r)=r/\sqrt{1+(r/s)^2}\). The local Gauss–Newton bread matrix is \(B=J^\top\operatorname{diag}(\psi'(r))J\). The covariance uses the lagged products of \(J_i^\top\psi(r_i)\), Bartlett weighted through \(\lceil n^{1/3}\rceil\) frame lags, with zero contribution at missing frame positions. The sandwich estimate \(B^\dagger M B^\dagger\,n/(n-p)\) accounts approximately for serial correlation and heteroskedasticity under local regularity and weak temporal dependence. Bounds intersect each marginal estimate ±1.96 standard errors. [Newey and West, HAC covariance](https://www.nber.org/papers/t0055)

The uncertainty object holds k and damping as [lower, upper] or null, plus the method, HAC lag count and scaled sensitivity condition number where available. Damping is fixed to zero for undamped fits and has a null interval. Near-singular sensitivities suppress intervals. Lag-one residual correlation above 0.65 in absolute value triggers a warning. High temporal dependence beyond the bandwidth, active constraints, irregular wall-clock spacing, preprocessing bias, inaccurate timestamps, selected-model uncertainty and camera geometry can all reduce coverage. Nominal 95% describes the asymptotic parameter interval **conditional on the chosen equation**. Prediction bands and a calibrated probability of the equation being true would require additional modeling and validation. Residual block bootstrap and profile likelihood could check the local approximation in independent recordings. A bootstrap needs enough blocks of consecutive oscillations, while profile likelihood requires a defensible correlated-error model.

## Sparse derivative regression feasibility

A candidate library with \(\theta,\sin\theta,v\) faces two measured difficulties. In a deterministic check, take 300 samples \(t_i=i/30\) s and \(\theta=A\cos(3t)\). The sample correlation between \(\theta\) and \(\sin\theta\) is 0.999999913 at \(A=0.1\) rad and 0.994063421 at \(A=1.5\) rad. Competing feature columns become nearly collinear even before tracking error.

Add independent Gaussian angle noise with standard deviation 0.01 rad using NumPy default_rng(527), reusing the same noise vector at both amplitudes. For the three-point central acceleration estimate, RMSE against the analytical acceleration was 21.468 rad/s² at each amplitude. The exact noise contribution to the standard deviation is \(\sqrt6\,\sigma/\Delta t^2\), about 22.05 rad/s². The smaller oscillator's maximum physical acceleration is 0.9 rad/s². Weak-form or regularized derivative methods merit a separate comparison before sparse inference enters the implementation. v0.1 fits trajectories directly and compares only the three declared equations.

The following script reproduces the feasibility check from the project environment.

~~~python
import numpy as np

t = np.arange(300) / 30
noise = np.random.default_rng(527).normal(0, 0.01, len(t))
for amplitude in (0.1, 1.5):
    angle = amplitude * np.cos(3 * t)
    correlation = np.corrcoef(angle, np.sin(angle))[0, 1]
    acceleration_error = np.diff(angle + noise, 2) * 900 + 9 * angle[1:-1]
    print(amplitude, correlation, np.sqrt(np.mean(acceleration_error**2)))
~~~
