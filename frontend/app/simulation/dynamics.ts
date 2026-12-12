import type { Analysis } from "../../components/analysis-client";

export const MODELS = ["linear", "ideal", "damped"] as const;
export type Model = (typeof MODELS)[number];
export const HZ = 240;
export const RAD = Math.PI / 180;

// All internal angles and angular velocities use radians and seconds.
export type Parameters = {
  theta0: number;
  velocity0: number;
  length: number;
  gravity: number;
  damping: number;
  duration: number;
};

export const DEFAULTS: Parameters = {
  theta0: 42 * RAD, velocity0: 0, length: 1, gravity: 9.81, damping: 0.18, duration: 10,
};

export const BOUNDS: Record<keyof Parameters, [number, number]> = {
  theta0: [-Math.PI, Math.PI], velocity0: [-24, 24], length: [0.09, 100],
  gravity: [0.5, 25], damping: [0, 3], duration: [1, 30],
};

export function validParameters(p: Parameters) {
  return !!p && Number.isInteger(p.duration) && (Object.keys(BOUNDS) as (keyof Parameters)[]).every(key => {
    const [min, max] = BOUNDS[key];
    return Number.isFinite(p[key]) && p[key] >= min && p[key] <= max;
  });
}

export function fromExperiment(result: Analysis | null) {
  if (!result) return null;
  const { report, trajectory } = result;
  const model = report.forecast_model as Model;
  const { k, damping, theta0, velocity0 } = report.parameters;
  if (!report.scientific_decision.forecast_available || !MODELS.includes(model) ||
    k == null || damping == null || theta0 == null || velocity0 == null || !trajectory.length ||
    (model !== "damped" && damping !== 0)) return null;
  // The fit estimates k only. The particular (g, L) pair is an explicit convention.
  const span = trajectory[trajectory.length - 1].time_s - trajectory[0].time_s;
  const params = { theta0, velocity0, damping, gravity: DEFAULTS.gravity, length: DEFAULTS.gravity / k,
    duration: Math.min(BOUNDS.duration[1], Math.max(1, Math.ceil(span))) };
  if (!validParameters(params)) return null;
  const id = JSON.stringify([report.input?.sha256, report.input?.pivot_px, model, k, theta0, velocity0, damping]);
  return { id, params, model, k, status: report.scientific_decision.model_status };
}

// Fourth-order Runge–Kutta for the same right-hand sides as physiq/physics.py.
// Substeps resolve the fastest angular and natural frequencies independently of playback.
export function simulate(model: Model, params: Parameters) {
  if (!MODELS.includes(model) || !validParameters(params)) throw new RangeError("Invalid pendulum scenario");
  const { theta0, velocity0, length, gravity, damping, duration } = params;
  const k = gravity / length;
  const c = model === "damped" ? damping : 0;
  const acceleration = (a: number, v: number) => -k * (model === "linear" ? a : Math.sin(a)) - c * v;
  const substeps = Math.ceil(Math.max(Math.sqrt(k) / 2, Math.abs(velocity0) / 3, 1));
  const h = 1 / (HZ * substeps);
  const theta = new Float64Array(duration * HZ + 1);
  const omega = new Float64Array(theta.length);
  let a = theta[0] = theta0;
  let v = omega[0] = velocity0;
  let min = a, max = a;
  for (let i = 1; i < theta.length; i++) {
    for (let j = 0; j < substeps; j++) {
      const a1 = v, v1 = acceleration(a, v);
      const a2 = v + h * v1 / 2, v2 = acceleration(a + h * a1 / 2, a2);
      const a3 = v + h * v2 / 2, v3 = acceleration(a + h * a2 / 2, a3);
      const a4 = v + h * v3, v4 = acceleration(a + h * a3, a4);
      a += h * (a1 + 2 * a2 + 2 * a3 + a4) / 6;
      v += h * (v1 + 2 * v2 + 2 * v3 + v4) / 6;
    }
    theta[i] = a;
    omega[i] = v;
    min = Math.min(min, a);
    max = Math.max(max, a);
  }
  return { theta, omega, min, max };
}

export function compareModels(params: Parameters) {
  return {
    linear: simulate("linear", params),
    ideal: simulate("ideal", params),
    damped: simulate("damped", params),
  };
}

export type Runs = ReturnType<typeof compareModels>;
