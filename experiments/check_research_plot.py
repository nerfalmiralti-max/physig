"""Verify the offline research plot against the locked synthetic evidence."""

import csv
import json
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "artifacts/reliability-v02-locked"
SNAPSHOT = ROOT / "frontend/app/research/intervals.json"


def extract_cases():
    with (LOCK / "cases.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 300
    cases = []
    for row in rows:
        if row["category"] != "supported" or not row["envelope_k_lo"]:
            continue
        case = dict(seed=int(row["seed"]), model=row["true_model"], k=float(row["true_k"]),
                    forecast=row["forecast_model"], ambiguous=row["state"] == "ambiguous_models",
                    # The locked runner passes synthetic truth to future_errors.
                    rmse=float(row["future_observed_rmse_rad"]))
        for method in ("hac", "jackknife", "envelope"):
            lo, hi = (float(row[f"{method}_k_{end}"]) for end in ("lo", "hi"))
            assert 0 <= lo <= hi <= 24
            assert (lo <= case["k"] <= hi) == (row[f"{method}_k_covered"] == "True")
            case[method] = [lo, hi]
        cases.append(case)
    assert len(cases) == len({row["seed"] for row in cases}) == 124
    for method, covered, width in (("hac", 94, .107), ("jackknife", 100, .185), ("envelope", 116, .399)):
        assert sum(r[method][0] <= r["k"] <= r[method][1] for r in cases) == covered
        assert round(median(r[method][1] - r[method][0] for r in cases), 3) == width
    return cases


if __name__ == "__main__":
    cases = extract_cases()
    if sys.argv[1:] == ["--write"]:
        # Vercel's build root contains only frontend/. Keep a checked, minimal copy here.
        lines = [json.dumps(case, separators=(",", ":")) for case in cases]
        SNAPSHOT.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")
    assert json.loads(SNAPSHOT.read_text(encoding="utf-8")) == cases
    print("Verified 124 paired cases and three interval methods against the locked CSV.")
