"""Register whole releases, seal blind packets and replay matched PHYSIQ field evaluations."""
import argparse
import csv
from itertools import product
import json
import math
from pathlib import Path
import subprocess

from backend.measurements import parse_measurements
from experiments.field import prepare
from experiments.field_annotation import identifier, packet_info, read_labels, save_labels
from physiq.io import artifact_stage, write_csv, write_json
from physiq.physics import MODELS
from physiq.reporting import digest, environment
from physiq.vision import EXTENSIONS

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ("pilot", "development", "locked-evaluation", "unsupported-motion", "release-comparison", "synthetic")
ARMS = {"global": ("learned", False), "hybrid": ("learned", True), "nut": ("nut", False),
        "classical": ("classical", False)}
DEFAULT = Path("datasets/physiq-real/private")


def initialize(root):
    root.mkdir(exist_ok=True, parents=True)
    for folder in (*SPLITS, "originals", "metadata", "packets", "annotations", "manifests", "results"):
        (root / folder).mkdir(exist_ok=True)
    with artifact_stage(root / "plan.csv", directory=False) as out:
        write_csv(out, (dict(length_cm=l, angle_deg=a, light=light, repeat=r, status="planned")
                        for l, a, light, r in product([20, 30, 40], [10, 30, 60, 90], ["even", "side"], [1, 2, 3])))


def template(trial, session, split, extension):
    return dict(schema=1, trial_id=identifier(trial), session_id=identifier(session), split=split,
                extension=extension, permission=None, provenance=None, camera=None, light=None, bob=None,
                target_cm=None, target_deg=None, condition=None, truth=None, pivot_px=None, measurements={},
                period_s=None, period_bound_s=None, period_source=None, original=None, window_mapping=None,
                notes="", source_kind="synthetic" if split == "synthetic" else "physical_recording")


def load(path):
    if path.is_symlink() or path.stat().st_size > 4*1024**2:
        raise ValueError("Use bounded local JSON files.")
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON keys in study data.")
        return obj

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def video(root, m):
    return root / m["split"] / (m["trial_id"] + "." + m["extension"])


def required(m, key):
    if not isinstance(m[key], str) or not m[key].strip():
        raise ValueError(f"Missing {key} for {m['trial_id']}.")


def validate(m):
    if not isinstance(m, dict) or set(m) != set(template("T", "S", "pilot", "mp4")) or m["schema"] != 1:
        raise ValueError("Unexpected metadata. Generate a form with new.")
    identifier(m["trial_id"])
    identifier(m["session_id"])
    if m["split"] not in SPLITS or "."+m["extension"] not in EXTENSIONS:
        raise ValueError("Unrecognized split or video extension.")
    synthetic = m["split"] == "synthetic"
    if m["source_kind"] != ("synthetic" if synthetic else "physical_recording"):
        raise ValueError("Keep synthetic examples separate from physical recordings.")
    if m["permission"] != ("synthetic" if synthetic else "approved"):
        raise ValueError("Recording permission must be verified by the owner.")
    for field in ("camera", "provenance", "light", "bob", "condition"):
        required(m, field)
    if m["truth"] not in ("supported", "unsupported", "uncertain"):
        raise ValueError("Declare supported, unsupported or uncertain before looking at predictions.")
    if m["split"] in ("locked-evaluation", "release-comparison") and m["truth"] == "unsupported":
        raise ValueError("Keep unsupported motion in its own group.")
    if m["original"] is not None:
        original = Path(m["original"])
        if (original.name != m["original"] or original.suffix.lower() not in EXTENSIONS
                or not identifier(original.stem)):
            raise ValueError("Identify the original by its anonymous filename.")
        required(m, "window_mapping")
    for field in ("period_s", "period_bound_s", "target_cm", "target_deg"):
        v = m[field]
        if v is not None and (type(v) not in (int, float) or not math.isfinite(v) or v <= 0):
            raise ValueError(f"Expected a positive finite {field} or null.")
    if m["period_s"] is not None:
        required(m, "period_source")
        if m["period_bound_s"] is not None and m["period_bound_s"] >= m["period_s"]:
            raise ValueError("The uncertainty must keep the reference period positive.")
    elif m["period_bound_s"] is not None:
        raise ValueError("A period bound requires a period.")
    if not isinstance(m["pivot_px"], list) or len(m["pivot_px"]) != 2 or any(
            type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in m["pivot_px"]):
        raise ValueError("Provide a measured pivot in decoded source pixels.")
    ref = parse_measurements([json.dumps(m["measurements"], allow_nan=False)])
    if not ref.get("release_method"):
        raise ValueError("Record release_method in measurements.")
    if m["split"] == "release-comparison":
        if ref["release_method"] == "other" or not m["target_cm"] or not m["target_deg"]:
            raise ValueError("Release comparisons require manual/automatic and matched conditions.")


def registry(root):
    sessions, seen, trials = {}, set(), {}
    for path in sorted((root / "metadata").glob("*.json")):
        m = load(path)
        validate(m)
        t, s = m["trial_id"], m["session_id"].casefold()
        if path.stem != t or t.casefold() in {k.casefold() for k in trials}:
            raise ValueError("Use unique trial IDs matching the metadata filenames.")
        if sessions.setdefault(s, m["split"]) != m["split"]:
            raise ValueError(f"Cross-split recording session {s}.")
        file = video(root, m)
        original = root / "originals" / m["original"] if m["original"] else file
        for p in (file, original, path):
            if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
                raise ValueError("Expected local dataset files.")
        sha = digest(file)
        origin_sha = digest(original) if original != file else sha
        if seen.intersection({sha, origin_sha}):
            raise ValueError(f"Refusing duplicate release or original in {t}.")
        seen.update({sha, origin_sha})
        trials[t] = dict(metadata=m, file_sha256=sha, original_sha256=origin_sha, metadata_sha256=digest(path))
    return trials


def packet(root, trial, frames):
    entry = registry(root)[identifier(trial)]
    prepare(video(root, entry["metadata"]), frames, root / "packets" / trial)


def configuration(tolerance):
    if not 0 < tolerance < 1000:
        raise ValueError("Predeclare a finite, positive native-pixel tolerance.")
    files = [*(ROOT / "physiq").glob("*.py"), *(ROOT / "experiments").glob("field*.py"),
             ROOT / "backend" / "measurements.py", ROOT / "backend" / "resources.py"]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    return dict(revision=revision, environment=environment(),
                source_sha256={p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(files)},
                models={p.name: digest(p) for p in sorted((ROOT / "physiq/models").glob("*.json"))},
                arms={name: dict(method=m, hybrid_search=h) for name, (m, h) in ARMS.items()},
                max_width=480, smoothing=1, reliability=True, threads=1,
                candidates=list(MODELS), split="floor(3n/5), floor(4n/5)", tolerance_px=tolerance,
                angle_reference="atan2(x-pivot_x, y-pivot_y) minus independent vertical when supplied",
                threshold_policy=dict(sources=["physiq/inference.py", "physiq/reliability.py"],
                                      minimum_training=16, minimum_validation=5,
                                      comparison="max(0.0015, 0.22 * scale)",
                                      mismatch="max(0.03, 0.30 * spread, 3.5 * scale)",
                                      block="max(0.020, 0.045 * amplitude, 5.5 * innovation)",
                                      validation="max(0.026, 0.075 * amplitude, 4.0 * innovation)",
                                      independent_unit="session", bootstrap_draws=2000, seed=4141),
                metrics="Native distance, diagonal-normalized error, wrapped angle, held-out error, "
                        "observed and blind references separately, interval yield, decision and resource costs.")


def labels(root, trial, info):
    directory = root / "annotations" / trial
    if any(directory.glob("*.tmp")):
        raise ValueError("Unfinished annotation write.")
    result, hashes = {}, {}
    for path in sorted(directory.glob("*.csv")):
        name = identifier(path.stem)
        if name.casefold() in {s.casefold() for s in result}:
            raise ValueError("Duplicate observer.")
        result[name] = read_labels(path, info, name)
        hashes[name] = digest(path)
    if not result:
        raise ValueError(f"No completed observers for {trial}.")
    return result, hashes


def snapshot(root, split, tolerance):
    trials = {k: v for k, v in registry(root).items() if v["metadata"]["split"] == split}
    if not trials:
        raise ValueError(f"There are no registered trials for {split}.")
    for t, trial in trials.items():
        folder = root / "packets" / t
        info = packet_info(folder)
        if info["sha256"] != trial["file_sha256"]:
            raise ValueError(f"The labeled file changed in {t}.")
        x, y = trial["metadata"]["pivot_px"]
        if x >= info["width"] or y >= info["height"]:
            raise ValueError(f"Pivot outside the frame of {t}.")
        trial.update(packet_sha256=digest(folder / "packet.json"),
                     annotations=labels(root, t, info)[1], annotation_status="complete",
                     width=info["width"], height=info["height"], frames=info["decoded_frame_count"])
    return dict(schema=1, split=split, trials=trials, config=configuration(tolerance))


def lock_path(root, name):
    return root / "manifests" / (identifier(name) + ".json")


def freeze(root, split, name, tolerance):
    manifest = snapshot(root, split, tolerance)
    # A new independent lock may never recycle a previous release or session, even after retirement.
    protected = {"locked-evaluation", "unsupported-motion", "release-comparison"}
    for path in (root / "manifests").glob("*.json"):
        previous = load(path)
        # Also prevent moving locked inputs backwards into a tuning set without retiring it.
        if split not in protected and (previous["split"] not in protected or path.with_suffix(".retired").exists()):
            continue
        sources, sessions = set(), set()
        for record in previous["trials"].values():
            sources.update([record["file_sha256"], record["original_sha256"]])
            sessions.add(record["metadata"]["session_id"].casefold())
        for entry in manifest["trials"].values():
            if (entry["metadata"]["session_id"].casefold() in sessions or
                    sources.intersection({entry["file_sha256"], entry["original_sha256"]})):
                raise ValueError("Use independent sessions and releases. Retire a previous lock before tuning.")
    path = lock_path(root, name)
    with artifact_stage(path, directory=False) as stage:
        write_json(stage, manifest)
    return digest(path)


def authenticated(root, name, expected):
    path = lock_path(root, name)
    if path.with_suffix(".retired").exists():
        raise ValueError("This dataset has been retired.")
    if digest(path) != expected:
        raise ValueError("Manifest SHA-256 differs from the independently saved digest.")
    return load(path)


def retire(root, name, expected, reason):
    authenticated(root, name, expected)
    if not reason.strip():
        raise ValueError("Give the reason for retiring this lock.")
    with lock_path(root, name).with_suffix(".retired").open("x", encoding="utf8") as stream:
        stream.write(expected + " " + reason + "\n")


def verify(root, name, expected):
    recorded = authenticated(root, name, expected)
    current = snapshot(root, recorded["split"], recorded["config"]["tolerance_px"])
    # Allow unrelated commits and host changes only when the engine, tools, weights and packages still match.
    current["config"]["revision"] = recorded["config"]["revision"]
    current["config"]["environment"]["platform"] = recorded["config"]["environment"]["platform"]
    if current != recorded:
        raise ValueError("Frozen files, membership, annotations, environment or options changed.")
    return recorded


def evaluate(root, name, expected, run):
    from experiments.field_evaluation import compare, publish
    manifest = verify(root, name, expected)
    with artifact_stage(root / "results" / identifier(run), directory=True) as output:
        results = []
        for t, record in manifest["trials"].items():
            info = packet_info(root / "packets" / t)
            observers, _ = labels(root, t, info)
            results.append(compare(video(root, record["metadata"]), record, observers, info,
                                   manifest["config"], output))
        verify(root, name, expected)
        publish(output, results, manifest, expected)


def demo(root):
    from physiq.synthetic import render_video
    if root.exists() and any(root.iterdir()):
        raise ValueError("Choose an empty directory for the synthetic rehearsal.")
    initialize(root)
    m = template("Example", "Synthetic01", "synthetic", "avi")
    m.update(permission="synthetic", provenance="PHYSIQ occlusion seed 24311", bob="round",
             condition="visual challenge", truth="supported", camera="synthetic", light="rendered",
             measurements={"release_method": "other", "geometry": "frontoparallel_assumed",
                           "clock": {"source": "independent", "reference": "renderer elapsed time",
                                     "recorded_duration_s": 10, "reference_duration_s": 10, "relative_bound": 0}})
    settings, rows = render_video(video(root, m), "occlusion", 24311)
    m.update(pivot_px=settings["pivot_px"], notes="Known simulator labels, no human observer.")
    write_json(root / "metadata/Example.json", m)
    packet(root, "Example", ["0-200"])
    info = packet_info(root / "packets/Example")
    marks = {r["frame"]: (("visible", (r["x_truth_px"], r["y_truth_px"]), tuple(m["pivot_px"]))
                          if r["visible"] else ("occluded", None, None)) for r in rows}
    save_labels(root / "annotations/Example/truth.csv", info, "truth", marks)
    sha = freeze(root, "synthetic", "demo", 4)
    evaluate(root, "demo", sha, "demo")
    return sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    sub.add_parser("demo")
    new = sub.add_parser("new")
    new.add_argument("trial")
    new.add_argument("session")
    new.add_argument("split", choices=SPLITS[:-1])
    new.add_argument("extension", choices=sorted(x[1:] for x in EXTENSIONS))
    select = sub.add_parser("packet")
    select.add_argument("trial")
    select.add_argument("--frames", nargs="+", required=True)
    ui = sub.add_parser("annotate")
    ui.add_argument("trial", type=identifier)
    ui.add_argument("observer", type=identifier)
    seal = sub.add_parser("freeze")
    seal.add_argument("split", choices=SPLITS)
    seal.add_argument("name")
    seal.add_argument("--tolerance-px", type=float, required=True)
    for action in ("verify", "retire", "evaluate"):
        cmd = sub.add_parser(action)
        cmd.add_argument("name")
        cmd.add_argument("sha256")
        if action == "retire":
            cmd.add_argument("reason")
        if action == "evaluate":
            cmd.add_argument("run")
    a = parser.parse_args()
    root = a.root
    try:
        if a.command == "init":
            initialize(root)
        elif a.command == "new":
            m = template(a.trial, a.session, a.split, a.extension)
            with artifact_stage(root / "metadata" / (a.trial+".json"), directory=False) as stage:
                write_json(stage, m)
            print("Supply the metadata and copy the unchanged analysis clip to", video(root, m))
        elif a.command == "packet":
            packet(root, a.trial, a.frames)
        elif a.command == "annotate":
            import tkinter as tk
            from experiments.field_annotation import Observer
            window = tk.Tk()
            Observer(window, root / "packets" / a.trial, a.observer,
                     root / "annotations" / a.trial / (a.observer+".csv"))
            window.mainloop()
        elif a.command == "freeze":
            print(freeze(root, a.split, a.name, a.tolerance_px))
        elif a.command == "verify":
            print("Verified", len(verify(root, a.name, a.sha256)["trials"]), "trials.")
        elif a.command == "retire":
            retire(root, a.name, a.sha256, a.reason)
        elif a.command == "evaluate":
            evaluate(root, a.name, a.sha256, a.run)
        elif root.resolve() == DEFAULT.resolve():
            parser.error("Give demo its own empty synthetic directory with --root.")
        else:
            print(demo(root))
    except (OSError, ValueError, TypeError, KeyError, csv.Error, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
