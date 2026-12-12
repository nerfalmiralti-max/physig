import type { Analysis } from "./analysis-client";

export function exportAnalysis(data: Analysis, name: string, synthetic: boolean) {
  const json = JSON.stringify({
    ...data,
    browser_input: { name, source: synthetic ? "synthetic_example" : "user_upload_unverified" },
  }, null, 2);
  const url = URL.createObjectURL(new Blob([json], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name.replace(/\.[^.]+$/, "") + "-physiq.json";
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 10000);
}
