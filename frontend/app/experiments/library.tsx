"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useExperiment } from "../../components/experiment-session";
import {
  deleteExperiment, getExperiment, listExperiments, renameExperiment,
  type ExperimentEntry, type SavedExperiment,
} from "../../components/experiment-store";
import { Icon } from "../../components/instruments";
import { exportAnalysis } from "../../components/report-export";
import { human } from "../../components/scientific-lens";
import { ReportComparison } from "./report-comparison";
import styles from "./library.module.css";

const date = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });

function EmptyLibrary({ canSave }: { canSave: boolean }) {
  return <div className={styles.empty}>
    <svg width="216" viewBox="0 0 216 146" fill="none" stroke="currentColor" aria-hidden="true">
      <g stroke="#464058">
        <path d="M8 35h200M8 112h200M36 7v130M180 7v130" strokeDasharray="2 5"/>
        <path d="M31 35h10m-5-5v10m139 72h10m-5-5v10M31 112h10m-5-5v10m139-5h10"/>
        <rect x="47" y="33" width="113" height="86" rx="5" fill="var(--panel)" transform="rotate(-10 104 76)"/>
        <rect x="56" y="28" width="113" height="86" rx="5" fill="var(--raised)" transform="rotate(9 112 71)"/>
      </g>
      <rect x="50" y="24" width="116" height="92" rx="5" stroke="#8974ba" fill="#1b1829"/>
      <path d="M50 42h116M86 31h44" stroke="#66588d"/>
      <path d="M108 55v49M77 85q31 31 62 0" strokeDasharray="2 3" opacity=".6"/>
      <path d="M108 55l28 33" strokeWidth="1.6"/>
      <circle cx="108" cy="55" r="2" fill="currentColor"/>
      <circle cx="136" cy="88" r="6" fill="var(--accent)"/>
    </svg>
    <h2>No saved experiments yet</h2>
    {canSave ? <p>Save the current analysis to keep its report and trajectory in this browser.</p>
      : <><p>Analyze a recording or try the synthetic example. Choose “Save experiment” in the report to return to it here.</p>
        <Link className="primary-action" href="/lab">Open laboratory <Icon name="arrow" size={16}/></Link></>}
  </div>;
}

function Retry({ message, refresh }: { message: string; refresh: () => void }) {
  return <div className={styles.problem} role="alert">{message}
    <button className="secondary" onClick={refresh}><Icon name="reset" size={14}/>Retry</button>
  </div>;
}

function Inspect({ entry, entries, refresh }: {
  entry: ExperimentEntry;
  entries: ExperimentEntry[];
  refresh: () => void;
}) {
  const router = useRouter();
  const { reopen, phase, saving, loading, result, savedId, syncLibraryName, forgetLibraryId } = useExperiment();
  const [compare, setCompare] = useState("");
  const [records, setRecords] = useState<SavedExperiment[]>([]);
  const [error, setError] = useState("");
  const [action, setAction] = useState<"rename" | "delete" | "replace" | null>(null);
  const [title, setTitle] = useState(entry.name);
  const [pending, setPending] = useState(false);
  const [mutationError, setMutationError] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const other = entries.find(item => item.id === compare);
  const busy = !!phase || saving || loading;
  const current = records[0];

  useEffect(() => {
    let active = true;
    setError("");
    setRecords([]);
    const ids = other ? [entry.id, other.id] : [entry.id];
    Promise.all(ids.map(async id => {
      const item = await getExperiment(id);
      if (!item) throw new Error("A selected report was removed. Retry to refresh your library.");
      return item;
    })).then(items => {
      if (active) setRecords(items);
    }).catch(e => {
      if (active) setError(e.message);
    });
    return () => { active = false; };
  }, [entry, other]);

  useEffect(() => {
    if (action) dialog.current?.showModal();
  }, [action]);

  function openReport() {
    if (!current || busy) return;
    reopen(current);
    router.push("/lab");
  }

  async function confirm() {
    if (pending) return;
    if (action === "replace") {
      dialog.current?.close();
      openReport();
      return;
    }
    setPending(true);
    setMutationError("");
    try {
      if (action === "rename") {
        await renameExperiment(entry, title);
        syncLibraryName(entry.id, title.trim());
      } else if (action === "delete") {
        await deleteExperiment(entry);
        forgetLibraryId(entry.id);
      }
      dialog.current?.close();
      refresh();
    } catch (e) {
      setMutationError(e instanceof Error ? e.message : "Could not update the local library. Retry.");
    } finally {
      setPending(false);
    }
  }

  return <article className={styles.report} aria-label="Saved report">
    <div className={styles.reportTitle}>
      <div><h2>{entry.name}</h2><p>{entry.sourceName} · {entry.synthetic ? "Synthetic example" : "Unverified upload"}</p></div>
      <div className={styles.actions}>
        <button className="secondary" onClick={() => setAction("rename")}>Rename</button>
        <button className="secondary" onClick={() => setAction("delete")}>Delete</button>
      </div>
    </div>
    <div className={styles.actions}>
      <button className="primary-action" disabled={!current || busy}
        onClick={() => result && !savedId ? setAction("replace") : openReport()}>
        Reopen report <Icon name="arrow" size={15}/>
      </button>
      <button className="secondary" disabled={!current} onClick={() => exportAnalysis(current.data, current.sourceName, current.synthetic)}>
        <Icon name="down" size={15}/>Export report
      </button>
    </div>
    {phase && <p role="status">Wait for the active analysis to finish before reopening a report.</p>}
    {entries.length > 1 && <label className={styles.compare}>Compare with
      <select value={other?.id ?? ""} onChange={e => setCompare(e.target.value)}>
        <option value="">No comparison</option>
        {entries.filter(item => item.id !== entry.id).map(item =>
          <option key={item.id} value={item.id}>{item.name} · {date.format(item.updated)}</option>)}
      </select>
    </label>}
    {error ? <Retry message={error} refresh={refresh}/> : !!current ?
      <ReportComparison records={records}/> : <p role="status">Reading local report…</p>}
    <dialog className={styles.dialog} aria-labelledby="edit-title" ref={dialog}
      onCancel={event => { if (pending) event.preventDefault(); }}
      onClose={() => {
        if (mutationError) refresh();
        setAction(null); setTitle(entry.name); setMutationError("");
      }}>
      <form onSubmit={event => { event.preventDefault(); void confirm(); }}>
        <h2 id="edit-title">{action === "rename" ? "Rename experiment" : action === "delete" ? "Delete experiment?" : "Replace unsaved analysis?"}</h2>
        {action === "rename" ? <label>Experiment name
          <input value={title} required onChange={e => setTitle(e.target.value)} onFocus={e => e.target.select()}/>
        </label> : action === "delete" ?
          <p>Delete “{entry.name}” and its trajectory from this browser? This cannot be undone. Your source video will stay on your device.</p> :
          <p>Opening “{entry.name}” will replace the current analysis. Cancel to save it first.</p>}
        {mutationError && <p className={styles.problem} role="alert">{mutationError}</p>}
        <div className={styles.actions}>
          <button type="button" className="secondary" disabled={pending} onClick={() => dialog.current?.close()}>Cancel</button>
          <button className={action === "delete" ? styles.danger : "primary-action"}
            disabled={pending || (action === "rename" && !title.trim()) || (action === "replace" && busy)}>
            {action === "rename" ? "Save name" : action === "delete" ? "Delete experiment" : "Replace analysis"}
          </button>
        </div>
      </form>
    </dialog>
  </article>;
}

export default function Library() {
  const { result, name, save, saving, savedId, syncLibraryName, forgetLibraryId } = useExperiment();
  const [entries, setEntries] = useState<ExperimentEntry[] | null>(null);
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const [query, setQuery] = useState("");
  const [input, setInput] = useState("");
  const [decision, setDecision] = useState("");
  const [selection, setSelection] = useState("");
  const canSave = !!result && !savedId;
  function refresh() { setReload(n => n + 1); }
  function clearFilters() { setQuery(""); setDecision(""); setInput(""); }

  useEffect(() => {
    let active = true;
    setError("");
    listExperiments().then(items => {
      if (!active) return;
      setEntries(items);
      if (savedId) {
        const open = items.find(item => item.id === savedId);
        if (open) syncLibraryName(savedId, open.name);
        else forgetLibraryId(savedId);
      }
    }).catch(e => {
      if (active) setError(e.message);
    });
    window.addEventListener("focus", refresh);
    return () => { active = false; window.removeEventListener("focus", refresh); };
  }, [reload, savedId]);

  const choices = Array.from(new Set(entries?.map(item => item.decision)));
  const status = choices.includes(decision) ? decision : "";
  const visible = entries?.filter(item =>
    (!input || item.synthetic === (input === "sample")) && (!status || status === item.decision) &&
    [item.name, item.sourceName].some(value => value.toLowerCase().includes(query.trim().toLowerCase()))) ?? [];
  const selected = visible.find(item => item.id === selection) ?? visible.find(item => item.id === savedId) ?? visible[0];
  return <section className={styles.library} aria-labelledby="library-title">
    <header className={styles.heading}>
      <div>
        <h1 id="library-title">Experiment library</h1>
        <p>This library saves reports and trajectories in this browser only. Keep the original videos for playback.</p>
      </div>
      {canSave && <div className={styles.actions}>
        <span>{name}</span>
        <button className="primary-action" disabled={saving} onClick={() => { clearFilters(); setSelection(""); void save(); }}>
          <Icon name="file" size={15}/>{saving ? "Saving…" : "Save experiment"}
        </button>
      </div>}
    </header>
    {error ? <Retry message={error} refresh={refresh}/> : !entries ? <p role="status">Opening local library…</p> :
      !entries.length ? <EmptyLibrary canSave={canSave}/> :
      <div className={styles.catalog}>
        <div className={styles.filters}>
          <input type="search" aria-label="Search experiments" placeholder="Search by name or file" value={query} onChange={e => setQuery(e.target.value)}/>
          <select aria-label="Model decision" value={status} onChange={e => setDecision(e.target.value)}>
            <option value="">All decisions</option>
            {choices.map(value => <option key={value} value={value}>{human(value)}</option>)}
          </select>
          <select aria-label="Input type" value={input} onChange={e => setInput(e.target.value)}>
            <option value="">All inputs</option><option value="sample">Synthetic example</option><option value="upload">Uploaded video</option>
          </select>
        </div>
        {selected ? <div className={styles.split}>
          <div className={styles.index}>
            <div className={styles.count} role="status">{visible.length} of {entries.length} saved · Recently updated</div>
            <ul aria-label="Experiments">
              {visible.map(item => <li key={item.id}>
                <button aria-pressed={selected.id === item.id} onClick={() => setSelection(item.id)}>
                  <b>{item.name}</b>
                  <span>{human(item.decision)}</span>
                  <small>{item.synthetic ? "Example" : "Upload"} · {date.format(item.updated)}</small>
                </button>
              </li>)}
            </ul>
          </div>
          <Inspect entry={selected} key={selected.id + selected.updated} entries={entries} refresh={refresh}/>
        </div> : <div className={styles.empty}>
          <h2>No matching experiments</h2>
          <button className="secondary" onClick={clearFilters}>Clear filters</button>
        </div>}
      </div>}
    <p className={styles.foot}><Icon name="down" size={15}/>Export JSON to keep a backup. Clearing site data removes local reports. No device sync.</p>
  </section>;
}
