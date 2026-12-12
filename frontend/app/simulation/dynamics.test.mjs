import assert from "node:assert/strict";
import test from "node:test";
import { DEFAULTS, HZ, compareModels, fromExperiment, simulate } from "./dynamics.ts";

test("linear motion follows the closed form including a nonzero initial velocity", () => {
  const settings = { ...DEFAULTS, velocity0: -0.9, gravity: 25, length: 0.09, duration: 30 };
  const { theta, omega } = simulate("linear", settings);
  const w = Math.sqrt(settings.gravity / settings.length);
  for (let i = 0; i < theta.length; i++) {
    const phase = w * i / HZ;
    const a = settings.theta0 * Math.cos(phase) + settings.velocity0 * Math.sin(phase) / w;
    const v = settings.velocity0 * Math.cos(phase) - settings.theta0 * w * Math.sin(phase);
    assert.ok(Math.abs(theta[i] - a) < 2e-8);
    assert.ok(Math.abs(omega[i] - v) < 3e-7);
  }
});

// Independent SciPy solve_ivp DOP853 reference, rtol 1e-13, atol 1e-14.
// Release at 42 degrees, k = 9.81 s^-2, c = 0 or 0.18 s^-1.
test("nonlinear trajectories match independent reference angles and velocities", () => {
  const reference = {
    ideal: [[0.5358420269686224, -0.7283541825234641, -0.6184056629927894, 0.306294190415882],
      [-1.5131226598885799, -0.24765769503613158, -1.1857271352721108, 2.0313382322589515]],
    damped: [[0.5387412425285254, -0.6624175501790021, -0.421993656813754, 0.2397754391310813],
      [-1.479640932286366, -0.21382377053802593, -0.5532431254692801, 0.5112917724234401]],
  };
  for (const [model, [angles, velocities]] of Object.entries(reference)) {
    const { theta, omega } = simulate(model, DEFAULTS);
    [0.25, 1, 5, 10].forEach((t, i) => {
      assert.ok(Math.abs(theta[t * HZ] - angles[i]) < 1e-8);
      assert.ok(Math.abs(omega[t * HZ] - velocities[i]) < 1e-8);
    });
  }
});

test("all models share initial conditions and zero damping recovers the ideal solution", () => {
  const runs = compareModels({ ...DEFAULTS, velocity0: 1, damping: 0 });
  for (const run of Object.values(runs)) {
    assert.equal(run.theta[0], DEFAULTS.theta0);
    assert.equal(run.omega[0], 1);
    assert.equal(run.theta.length, HZ * DEFAULTS.duration + 1);
  }
  assert.deepEqual(runs.damped, runs.ideal);
  assert.notDeepEqual(runs.linear.theta, runs.ideal.theta);
});

test("invalid inputs and incomplete reports cannot start a fitted simulation", () => {
  for (const value of [{ length: 0 }, { gravity: NaN }, { damping: -1 }, { duration: 1e9 }]) {
    assert.throws(() => simulate("damped", { ...DEFAULTS, ...value }), RangeError);
  }
  const report = { forecast_model: "damped", parameters: { k: 4, damping: 0.12, theta0: 0.18 },
    scientific_decision: { forecast_available: true, model_status: "ambiguous" } };
  const sample = { report, trajectory: [{ time_s: 3 }, { time_s: 10 }] };
  assert.equal(fromExperiment(sample), null);
  report.parameters.velocity0 = -0.8;
  const original = structuredClone(sample);
  const { params, status } = fromExperiment(sample);
  assert.equal(status, "ambiguous");
  assert.equal(params.duration, 7);
  assert.equal(params.gravity / params.length, 4);
  assert.equal(params.velocity0, -0.8);
  assert.deepEqual(sample, original);
  report.scientific_decision.forecast_available = false;
  assert.equal(fromExperiment(sample), null);
});
