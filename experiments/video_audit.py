"""Paired synthetic video audit of the current or archived implementation."""

import argparse
import json
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile


def evaluate(config: Path, out: Path, archive: Path | None) -> None:
    from physiq.benchmark import video_suite
    from physiq.io import write_csv, write_json
    from physiq.reporting import digest, environment
    import physiq.tracker
    cfg = json.loads(config.read_text(encoding="utf8"))
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty directory for a new video audit.")
    rows = []
    seeds = cfg["video_seed_starts"] if "video_seed_starts" in cfg else [cfg["video_seed_start"]]
    for seed in seeds:
        rows += video_suite({**cfg, "video_seed_start": seed}, out / str(seed))
    write_csv(out / "scores.csv", rows)
    summary = {}
    for arm in sorted({r["arm"] for r in rows}):
        group = [r for r in rows if r["arm"] == arm]
        accepted = sum(r["accepted_visible_frames"] for r in group)
        visible = sum(r["visible_frames"] for r in group)
        error_sum = sum((r["detected_position_error_mean_px"] or 0.) * r["accepted_visible_frames"] for r in group)
        summary[arm] = {"clips": len(group), "forecasts": sum(bool(r["forecast_model"]) for r in group),
                        "visible": visible, "accepted_visible": accepted,
                        "missing_visible_fraction": 1-accepted/visible,
                        "accepted_hidden": sum(r["accepted_hidden_frames"] for r in group),
                        "hidden": sum(r["hidden_frames"] for r in group),
                        "mean_detected_position_error_px": error_sum / accepted if accepted else None}
    pkg = Path(physiq.tracker.__file__).parent
    write_json(out / "summary.json", {"environment": environment(), "engine_archive": str(archive) if archive else None,
               "source_sha256": {p.name: digest(p) for p in sorted(pkg.glob("*.py"))},
               "model_sha256": digest(physiq.tracker.MODEL_PATH), "config": cfg,
               "video_sha256": {p.name: digest(p) for p in sorted(out.glob("*/videos/*.avi"))},
               "arms": summary})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/video_audit.json"))
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--archived", action="store_true", help="Run the saved first-evaluation package")
    args = parser.parse_args()
    if args.archived:
        archive = Path("artifacts/v01-evaluation/evaluated-source.zip")
        with tempfile.TemporaryDirectory() as tmp, ZipFile(archive) as z:
            for member in z.namelist():
                path = Path(member)
                if path.parts[:1] == ("physiq",) and ".." not in path.parts:
                    z.extract(member, tmp)
            sys.path.insert(0, tmp)
            evaluate(args.config, args.out, archive)
    else:
        evaluate(args.config, args.out, None)
