import type {Measurements, Submission} from "./measurements";

export type Frame = {
  time_s: number;
  recorded_time_s?: number;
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
  input: { sha256: string; pivot_px: [number,number]; width: number; height: number; method: string;
    measurements?: Measurements;
    camera_state_counts?: Record<string,number>; warnings?:string[] };
  calibration?: { warnings?: string[]; derived?: {gravity_m_s2?: {value:number; range:Interval}|null} };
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

export class ServiceError extends Error {
  constructor(message: string, readonly stage: string, readonly status = 0, readonly id: string | null = null) {
    super(message);
  }
}

function failure(status: number, detail: unknown) {
  const advice: Record<number,string> = {
    403:"This site cannot submit recordings. Open the approved PHYSIQ site or use the offline lab.",
    408:"Upload timed out. Check your connection or trim a copy of the recording.",
    413:"The server rejected the file size. Trim a copy to 32 MiB or less.",
    415:"Unrecognized recording. Export a copy as H.264 MP4 and select the pivot again.",
    429:"The server is processing another recording. Wait a moment, then run the analysis again.",
    500:"The scientific worker failed. Retry once or copy the diagnostics for support.",
    502:"The service is unavailable. Wait for it to start, then retry.",
    503:"The service is busy or starting. Wait a minute, then retry.",
    504:"Analysis exceeded the server time limit. Try a shorter copy (about 5 seconds) or use the offline lab for the full clip.",
  };
  if (status===422 && typeof detail==="string") return detail;
  return advice[status] ?? "Analysis failed (HTTP "+status+"). Retry or copy the diagnostics.";
}

export function apiOrigin() {
  return process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || (["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8000" : "");
}

export function analyze(file: File, pivot: Pivot, dimensions: Dimensions, signal: AbortSignal,
  progress: (phase: string) => void, settings: Submission): Promise<Analysis> {
  if (settings.error) throw new Error(settings.error);
  const base = apiOrigin();
  if (!base) throw new Error("The analysis service is not connected to this installation.");
  const url = new URL(base.replace(/\/$/, "") + "/analyze");
  url.search = new URLSearchParams({ pivot_x: String(pivot.x / (dimensions.width - 1)),
    pivot_y: String(pivot.y / (dimensions.height - 1)), expected_width: String(dimensions.width),
    expected_height: String(dimensions.height) }).toString();
  return new Promise((resolve, reject) => {
    if (settings.method==="nut") url.searchParams.set("method","nut");
    const request = new XMLHttpRequest();
    request.open("POST", url);
    request.timeout = 240_000;
    if (settings.header) request.setRequestHeader("X-Physiq-Calibration",settings.header);
    request.setRequestHeader("Content-Type", file.type.startsWith("video/") ? file.type : "application/octet-stream");
    request.responseType = "json";
    const cancel = () => request.abort();
    signal.addEventListener("abort", cancel, { once: true });
    request.onloadend = () => signal.removeEventListener("abort", cancel);
    let stage = "upload";
    request.upload.onprogress = e => progress(e.lengthComputable && e.total ? `Uploading · ${Math.round(100 * e.loaded / e.total)}%` : "Uploading recording");
    request.upload.onload = () => {stage="response";progress("Upload sent · waiting for analysis");};
    request.onabort = () => reject(new DOMException("Analysis cancelled.", "AbortError"));
    request.onerror = () => reject(new ServiceError("Could not reach the analysis service. Check your connection, wait for the service to start and retry.",stage));
    request.ontimeout = () => reject(new ServiceError("No response after four minutes. Check the connection and retry with a shorter recording.",stage));
    request.onload = () => {
      const data = request.response;
      // Older API deployments do not expose a request ID. Read only the headers visible to this origin.
      const requestId = request.getAllResponseHeaders()?.match(/^x-request-id:[ \t]*([a-f0-9-]{32,36})[ \t]*\r?$/im)?.[1] ?? null;
      if (request.status !== 200) {
        const seconds=request.getAllResponseHeaders()?.match(/^retry-after:[ \t]*(\d{1,3})[ \t]*\r?$/im)?.[1];
        const advice=request.status===429 && seconds
          ? "The service is busy or at its upload limit. Retry in "+seconds+" seconds. Your recording stays available."
          : failure(request.status, data?.detail);
        reject(new ServiceError(advice,stage,request.status,requestId));
      } else if (!data?.report?.scientific_decision || !data.report.reliability?.intervals ||
        !data.report.input?.sha256 || !Array.isArray(data.trajectory) || !data.trajectory.length ||
        data.trajectory.length!==data.report.input.decoded_frame_count ||
        data.trajectory.some((f:Frame,i:number)=>!Number.isFinite(f?.time_s)||(i>0&&f.time_s<=data.trajectory[i-1].time_s))) {
        reject(new ServiceError("The service returned an incomplete report. Retry the analysis.","report",200,requestId));
      } else if (data.report.input.method!==settings.method ||
          !sameMeasurements(settings.header ? JSON.parse(settings.header) : {}, data.report.input.measurements ?? {})) {
        reject(new ServiceError("The service did not confirm your tracker or calibration. Check the API version.","report",200,requestId));
      } else resolve(data);
    };
    request.send(file);
  });
}

// JSON object ordering may change during server export.
function sameMeasurements(a:unknown,b:unknown):boolean {
  if (a===b) return true;
  if (!a||!b||typeof a!=="object"||typeof b!=="object") return false;
  return Object.keys(a).length===Object.keys(b).length && Object.entries(a)
    .every(([k,v])=>Object.hasOwn(b,k)&&sameMeasurements(v,(b as Record<string,unknown>)[k]));
}
