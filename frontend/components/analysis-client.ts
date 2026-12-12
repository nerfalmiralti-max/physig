export type Frame = {
  time_s: number;
  theta_rad: number | null;
  simulation_rad: number | null;
  segment: string;
  x_px?: number | null;
  y_px?: number | null;
};

type Interval = [number, number] | null;
export type Report = {
  scientific_decision: { model: string | null; forecast_available: boolean; model_status: string;
    physical_interpretation: string; reason: string; clock: string; geometry: string };
  input: { sha256: string; pivot_px: [number,number]; width: number; height: number; method: string };
  parameters: { k?: number; damping?: number; theta0?: number; velocity0?: number };
  candidates: Record<string, { success?: boolean; validation_rmse?: number }>;
  forecast_model: string | null;
  reliability: { intervals: { k: Interval; damping: Interval }; warnings: string[] };
  uncertainty: { k: Interval; damping: Interval };
  evaluation: { future_observed_rmse_rad: number | null; future_observed_count: number; future_frame_count: number };
  evaluation_warnings: string[];
  warnings: string[];
};
export type Analysis = { report: Report; trajectory: Frame[] };
export type Pivot = { x: number; y: number };
export type Dimensions = { width: number; height: number };

export function apiOrigin() {
  return process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || (["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8000" : "");
}

export function analyze(file: File, pivot: Pivot, dimensions: Dimensions, signal: AbortSignal,
  progress: (phase: string) => void): Promise<Analysis> {
  const base = apiOrigin();
  if (!base) throw new Error("The analysis service is not connected to this installation.");
  const url = new URL(base.replace(/\/$/, "") + "/analyze");
  url.search = new URLSearchParams({ pivot_x: String(pivot.x / (dimensions.width - 1)),
    pivot_y: String(pivot.y / (dimensions.height - 1)), expected_width: String(dimensions.width),
    expected_height: String(dimensions.height) }).toString();
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", url);
    request.timeout = 240_000;
    request.setRequestHeader("Content-Type", file.type.startsWith("video/") ? file.type : "application/octet-stream");
    request.responseType = "json";
    const cancel = () => request.abort();
    signal.addEventListener("abort", cancel, { once: true });
    request.onloadend = () => signal.removeEventListener("abort", cancel);
    request.upload.onprogress = e => progress(e.lengthComputable ? `Uploading · ${Math.round(100 * e.loaded / e.total)}%` : "Uploading recording");
    request.upload.onload = () => progress("Tracking motion and fitting equations");
    request.onabort = () => reject(new DOMException("Analysis cancelled.", "AbortError"));
    request.onerror = () => reject(new Error("Could not reach the analysis service. Check the connection and retry."));
    request.ontimeout = () => reject(new Error("The service took too long. Retry with a shorter recording."));
    request.onload = () => {
      const data = request.response;
      if (request.status !== 200) {
        reject(new Error(typeof data?.detail === "string" ? data.detail : `Analysis failed (HTTP ${request.status}).`));
      } else if (!data?.report?.scientific_decision || !Array.isArray(data.trajectory)) {
        reject(new Error("The service returned an incomplete report. Retry the analysis."));
      } else resolve(data);
    };
    request.send(file);
  });
}
