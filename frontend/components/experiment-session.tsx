"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { analyze, ServiceError, type Analysis, type Dimensions, type Pivot } from "./analysis-client";
import type { SavedExperiment } from "./experiment-store";
import { readDraft, submission, type Draft } from "./measurements";

const SESSION = "physiq.open-report";
const LIMIT = 32 * 1024 * 1024;
const Session = createContext<ReturnType<typeof useSession> | null>(null);

function persistSelection(id: string | null) {
  try {
    if (id) sessionStorage.setItem(SESSION, id);
    else sessionStorage.removeItem(SESSION);
  } catch { /* The in-memory session remains usable with storage disabled. */ }
}

function useSession() {
  const [file, setFile] = useState<File | null>(null);
  const [src, setSrc] = useState("");
  const [name, setName] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [synthetic, setSynthetic] = useState(false);
  const [size, setSize] = useState<Dimensions | null>(null);
  const [duration, setDuration] = useState(0);
  const [coords, setCoords] = useState(["", ""]);
  const [measurements, setMeasurements] = useState<Draft>({});
  const settings = submission(measurements);
  const [result, setResult] = useState<Analysis | null>(null);
  const [time, setTime] = useState(0);
  const [error, setError] = useState("");
  const [diagnostics, setDiagnostics] = useState("");
  const [phase, setPhase] = useState("");
  const [notice, setNotice] = useState("");
  const [savedId, setSavedId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const [presenting, setPresenting] = useState(false);
  const [focus, setFocus] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const pendingSample = useRef<AbortController | null>(null);
  const revision = useRef(0);
  const writing = useRef(false);
  const [x,y] = coords.map(Number);
  const pivot: Pivot | null = size && coords.every(v => v.trim()) && Number.isInteger(x) && Number.isInteger(y)
    && x >= 0 && y >= 0 && x < size.width && y < size.height ? { x, y } : null;

  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setSrc(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    let active = true;
    const expected = revision.current;
    async function restore() {
      try {
        const id = sessionStorage.getItem(SESSION);
        if (!id) return;
        const { getExperiment } = await import("./experiment-store");
        const entry = await getExperiment(id);
        if (active && revision.current === expected) {
          if (entry) reopen(entry);
          else persistSelection(null);
        }
      } catch {
        if (active && revision.current === expected) setNotice("The saved report could not be restored. Open the library to retry.");
      }
    }
    void restore();
    return () => {
      active = false;
      controller.current?.abort();
      pendingSample.current?.abort();
    };
  }, []);

  function discardReport() {
    if (result && file) {
      const row = result.trajectory.find(frame=>frame.time_s===time);
      if (row?.recorded_time_s != null) setTime(row.recorded_time_s);
    }
    revision.current++;
    setSavedId(null);
    setResult(null);
    setPresenting(false);
    setNotice("");
    setError("");
    setDiagnostics("");
    persistSelection(null);
  }

  function newRecording() {
    if (controller.current) return;
    pendingSample.current?.abort();
    pendingSample.current=null;
    discardReport();
    setFile(null); setSrc(""); setName(""); setSourceName(""); setSynthetic(false);
    setMeasurements({});
    setLoading(false); setSize(null); setCoords(["",""]); setDuration(0); setTime(0);
  }

  function accept(recording: File, example = false) {
    if (controller.current) return;
    // Never leave an old video armed after a failed replacement.
    newRecording();
    if (!recording.size || recording.size > LIMIT) {
      setError("Choose a non-empty recording of up to 32 MiB. Trim a copy of the original clip and retry.");
      return;
    }
    if (!recording.type.startsWith("video/") && !/\.(webm|mp4|mov|mkv|avi)$/i.test(recording.name)) {
      setError("Choose a video. For best compatibility try H.264 MP4 or VP8 WebM.");
      return;
    }
    setFile(recording); setName(recording.name); setSourceName(recording.name); setSynthetic(example);
  }

  async function loadExample() {
    if (controller.current) return;
    pendingSample.current?.abort();
    const request = new AbortController();
    pendingSample.current = request;
    revision.current++;
    setLoading(true); setError("");
    const timeout = window.setTimeout(()=>request.abort(),30000);
    try {
      const response = await fetch("/sample.webm", { signal: request.signal });
      if (!response.ok) throw new Error();
      const bytes = await response.blob();
      if (!request.signal.aborted) accept(new File([bytes],"sample.webm",{type:"video/webm"}),true);
    } catch {
      if (request===pendingSample.current && !controller.current) setError("Could not load the example. Retry or choose a local recording.");
    } finally {
      window.clearTimeout(timeout);
      if (pendingSample.current === request) { pendingSample.current = null; setLoading(false); }
    }
  }

  function calibrate(values: string[]) {
    if (!file || controller.current) return;
    discardReport();
    setCoords(values);
  }

  function configure(draft:Draft) {
    if (!file || controller.current || loading) return;
    discardReport();
    setMeasurements(draft);
  }

  async function run() {
    if (!file || !size || !pivot || settings.error || controller.current || loading) return;
    discardReport();
    const request = new AbortController();
    controller.current = request;
    setPhase("Uploading recording");
    try {
      const data = await analyze(file, pivot, size, request.signal, setPhase, settings);
      if (!request.signal.aborted) {
        setTime(data.trajectory[0]?.time_s ?? 0);
        setResult(data);
      }
    } catch (e) {
      if (request.signal.aborted) setNotice("Analysis cancelled. Your recording and pivot are still available.");
      else {
        const info=e instanceof ServiceError ? e : null;
        setDiagnostics(JSON.stringify({app:"PHYSIQ",at:new Date().toISOString(),stage:info?.stage??"submit",
          status:info?.status||null,requestId:info?.id??null,bytes:file.size,width:size.width,height:size.height,
          durationSeconds:duration||null}));
        setError(e instanceof Error ? e.message : "Analysis failed. Retry the recording.");
      }
    } finally {
      controller.current = null;
      setPhase("");
    }
  }

  function reopen(entry: SavedExperiment) {
    if (controller.current) return;
    const sameSource = result?.report.input.sha256 === entry.data.report.input.sha256;
    const previousFile = sameSource ? file : null;
    const { width,height,pivot_px } = entry.data.report.input;
    newRecording();
    if (previousFile) {setFile(previousFile);setSrc(src);setDuration(duration);}
    setName(entry.name); setSourceName(entry.sourceName); setSynthetic(entry.synthetic);
    setSize({width,height}); setCoords(pivot_px.map(String));
    setMeasurements(readDraft(entry.data.report.input));
    setResult(entry.data); setSavedId(entry.id); persistSelection(entry.id);
  }

  async function reconnect(video: File) {
    if (!result || !video || controller.current) return;
    const expected = revision.current;
    setError("");
    try {
      if (video.size > LIMIT) throw new Error("The original file must be at most 32 MiB.");
      const digest = await crypto.subtle.digest("SHA-256", await video.arrayBuffer());
      const hash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2,"0")).join("");
      if (hash !== result.report.input.sha256) throw new Error("This file differs from the analyzed recording. Select the original video.");
      if (expected === revision.current) setFile(video);
    } catch (e) {
      if (expected === revision.current) setError(e instanceof Error ? e.message : "Unable to read the source file.");
    }
  }

  async function save() {
    if (!result || writing.current || savedId) return;
    const expected = revision.current;
    writing.current = true;
    setSaving(true);
    try {
      const { saveExperiment } = await import("./experiment-store");
      const entry = await saveExperiment({ name, sourceName, synthetic, data: result });
      if (expected === revision.current) {
        setSavedId(entry.id); persistSelection(entry.id);
        setNotice("Report saved in this browser. The video stays outside the library.");
      }
    } catch {
      if (expected === revision.current) setNotice("Could not save locally. Check browser storage or export the JSON report.");
    } finally { writing.current = false; setSaving(false); }
  }

  function syncLibraryName(id: string, title: string) {
    if (savedId === id) setName(title);
  }

  function forgetLibraryId(id: string) {
    if (savedId === id) { setSavedId(null); persistSelection(null); setNotice("Removed from this browser’s library."); }
  }

  return { file, name, sourceName, src, synthetic, size, setSize, duration, setDuration, coords, pivot,
    measurements, settings, configure,
    result, time, setTime, phase, error, setError, diagnostics, notice, setNotice, savedId, saving, loading,
    presenting, setPresenting, focus, setFocus, newRecording, accept, loadExample, calibrate,
    run, cancel: () => controller.current?.abort(), save, reopen, reconnect, syncLibraryName, forgetLibraryId };
}

export function ExperimentProvider({children}: {children: ReactNode}) {
  return <Session.Provider value={useSession()}>{children}</Session.Provider>;
}

export function useExperiment() {
  const state = useContext(Session);
  if (!state) throw new Error("ExperimentProvider is required");
  return state;
}
