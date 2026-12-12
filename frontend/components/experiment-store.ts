import type { Analysis } from "./analysis-client";

export type SavedExperiment = {
  id: string;
  name: string;
  sourceName: string;
  synthetic: boolean;
  data: Analysis;
  updated: number;
};

export type ExperimentEntry = Omit<SavedExperiment, "data"> & { decision: string };
type SaveInput = Omit<SavedExperiment, "id" | "updated"> & { id?: string };

const index = "experiments";
const reports = "analyses";

function openLibrary() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open("physiq-library", 1);
    let blocked = false;
    request.onblocked = () => {
      blocked = true;
      reject(new Error("Close other PHYSIQ tabs, then retry opening the local library."));
    };
    request.onupgradeneeded = () => {
      request.result.createObjectStore(index, { keyPath: "id" });
      request.result.createObjectStore(reports);
    };
    request.onerror = () => reject(request.error);
    request.onsuccess = () => {
      const db = request.result;
      if (blocked) return db.close();
      db.onversionchange = () => db.close();
      resolve(db);
    };
  });
}

// Browsing the index never loads every trajectory. Writes commit both stores together.
async function transaction<T>(
  mode: "readonly" | "readwrite",
  start: (entries: IDBObjectStore, data: IDBObjectStore) => () => T,
): Promise<T> {
  let db: IDBDatabase | undefined;
  try {
    db = await openLibrary();
    const tx = db.transaction([index, reports], mode);
    return await new Promise<T>((resolve, reject) => {
      tx.onabort = () => reject(tx.error);
      try {
        const read = start(tx.objectStore(index), tx.objectStore(reports));
        tx.oncomplete = () => resolve(read());
      } catch (error) {
        tx.abort();
        reject(error);
      }
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "QuotaExceededError") {
      throw new Error("Browser storage is full. Export your report, free up space and retry.");
    }
    if (error instanceof Error && error.name === "Error") throw error;
    throw new Error("Local storage is unavailable. Allow site data in this browser and retry.");
  } finally {
    db?.close();
  }
}

export async function saveExperiment(input: SaveInput): Promise<SavedExperiment> {
  const { data, synthetic, sourceName } = input;
  const id = input.id ?? Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, "0")).join("");
  const name = input.name.trim() || sourceName;
  const updated = Date.now();
  const record = { id, name, sourceName, synthetic, updated };
  return transaction("readwrite", (entries, analyses) => {
    entries.put({ ...record, decision: data.report.scientific_decision.model_status });
    analyses.put(data, id);
    return () => ({ ...record, data });
  });
}

export async function listExperiments(): Promise<ExperimentEntry[]> {
  const entries = await transaction("readonly", store => {
    const request: IDBRequest<ExperimentEntry[]> = store.getAll();
    return () => request.result;
  });
  return entries.sort((a, b) => b.updated - a.updated);
}

export async function getExperiment(id: string): Promise<SavedExperiment | undefined> {
  const { entry, data } = await transaction("readonly", (entries, analyses) => {
    const metadata: IDBRequest<ExperimentEntry | undefined> = entries.get(id);
    const payload: IDBRequest<Analysis | undefined> = analyses.get(id);
    return () => ({ entry: metadata.result, data: payload.result });
  });
  if (!entry) return;
  if (!data?.report?.scientific_decision || !Array.isArray(data.trajectory)) {
    throw new Error("This experiment is missing its report or trajectory. Try analyzing the source file again.");
  }
  const { name, sourceName, synthetic, updated } = entry;
  return { id, name, sourceName, synthetic, updated, data };
}

// Check the revision in the write transaction. A stale tab must never erase or
// replace an entry that has changed since the user read the confirmation.
async function editEntry(entry: ExperimentEntry, edit: (entries: IDBObjectStore, analyses: IDBObjectStore) => void) {
  const changed = await transaction("readwrite", (entries, analyses) => {
    const request: IDBRequest<ExperimentEntry | undefined> = entries.get(entry.id);
    let matches = false;
    request.onsuccess = () => {
      matches = request.result?.updated === entry.updated;
      if (matches) edit(entries, analyses);
    };
    return () => matches;
  });
  if (!changed) throw new Error("Another tab changed or deleted this report. Cancel to refresh your library.");
}

export async function renameExperiment(entry: ExperimentEntry, name: string) {
  if (!name.trim()) throw new Error("Enter an experiment name.");
  await editEntry(entry, entries => {
    entries.put({ ...entry, name: name.trim(), updated: Math.max(Date.now(), entry.updated + 1) });
  });
}

export function deleteExperiment(entry: ExperimentEntry) {
  return editEntry(entry, (entries, analyses) => {
    entries.delete(entry.id);
    analyses.delete(entry.id);
  });
}
