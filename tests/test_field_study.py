"""Changing any frozen byte, mixing sessions or hiding failures must change the outcome."""
import csv
import json
import shutil
from pathlib import Path

import pytest

from physiq.io import write_json
from physiq.reporting import digest


def test_trial_plan_is_not_evidence(tmp_path):
    from experiments import field_study as study
    study.initialize(tmp_path)
    with (tmp_path / "plan.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 72
    assert len({(r["length_cm"], r["angle_deg"], r["light"]) for r in rows}) == 24
    with pytest.raises(ValueError, match="no registered"):
        study.freeze(tmp_path, "locked-evaluation", "v1", 4)


def test_annotation_states_and_timestamped_exports_are_bound_to_frames(tmp_path):
    from experiments.field_annotation import read_labels, save_labels, packet_info
    from experiments.field import prepare

    packet = tmp_path / "packet"
    prepare(Path("frontend/public/sample.webm"), ["0", "3-4"], packet)
    info = packet_info(packet)
    assert info["times_s"][0] == 0 and info["times_s"][1] > 0
    path = tmp_path / "A.csv"
    marks = {0: ("visible", (99, 101), (96, 19)), 3: ("occluded", None, None),
             4: ("ambiguous", None, None)}
    save_labels(path, info, "A", marks)
    assert read_labels(path, info, "A") == marks
    with pytest.raises(ValueError):
        save_labels(tmp_path / "bad.csv", info, "A", {**marks, 4: ("ambiguous", (8, 8), None)})
    with pytest.raises(ValueError):
        save_labels(tmp_path / "out.csv", info, "A", {**marks, 4: ("visible", (192, 0), (96, 19))})
    with pytest.raises(ValueError):
        save_labels(tmp_path / "some.csv", info, "A", {0: marks[0]})
    path.write_text(path.read_text().replace("occluded", "visible"))
    with pytest.raises(ValueError):
        read_labels(path, info, "A")
    (packet / "0000.png").write_bytes(b"substituted")
    with pytest.raises(ValueError, match="frame"):
        packet_info(packet)


def test_split_assignment_and_source_digest_cannot_be_reused(tmp_path):
    from experiments import field_study as study

    study.initialize(tmp_path)
    template = study.template("P01", "S01", "pilot", "webm")
    template.update(permission="approved", provenance="private synthetic fixture, no physical data",
                    camera="fixture", light="even", bob="round", target_cm=20, target_deg=10,
                    pivot_px=[96, 19], measurements={"release_method": "manual"},
                    condition="baseline", truth="supported")
    write_json(tmp_path / "metadata/P01.json", template)
    shutil.copyfile("frontend/public/sample.webm", tmp_path / "pilot/P01.webm")
    second = {**template, "trial_id": "L01", "split": "locked-evaluation"}
    write_json(tmp_path / "metadata/L01.json", second)
    shutil.copyfile("frontend/public/sample.webm", tmp_path / "locked-evaluation/L01.webm")
    with pytest.raises(ValueError, match="session"):
        study.registry(tmp_path)
    second["session_id"] = "S02"
    write_json(tmp_path / "metadata/L01.json", second)
    with pytest.raises(ValueError, match="duplicate"):
        study.registry(tmp_path)
    second["permission"] = None
    write_json(tmp_path / "metadata/L01.json", second)
    with pytest.raises(ValueError, match="permission"):
        study.registry(tmp_path)


def test_synthetic_rehearsal_runs_four_frozen_arms_and_rejects_drift(tmp_path):
    from experiments import field_study as study
    study.demo(tmp_path)
    manifest = tmp_path / "manifests/demo.json"
    sha = digest(manifest)
    result = tmp_path / "results/demo"
    records = json.loads((result / "report.json").read_text())
    assert records["manifest_sha256"] == sha and records["split"] == "synthetic"
    arms = records["trials"][0]["arms"]
    assert set(arms) == {"global", "hybrid", "nut", "classical"}
    assert all(row["status"] != "software_failure" for row in arms.values())
    assert arms["global"]["model_sha256"] == arms["hybrid"]["model_sha256"]
    assert arms["nut"]["model_sha256"] != arms["global"]["model_sha256"]
    assert arms["nut"]["status"] == "insufficient_observations"
    assert records["summary"]["arms"]["nut"]["false_rejections"] == 0
    stats = arms["hybrid"]["observers"]["truth"]
    assert stats["hidden"] == 17 and stats["visible"] == 184
    # Future indices 160..200 include nine hidden frames 160..168.
    assert stats["future_count"] == 32 and stats["position_rmse_px"] is not None
    assert len(arms["hybrid"]["candidates"]) == 3
    assert arms["hybrid"]["observed"]["future_observed_count"] > 0
    assert records["summary"]["pairs"]["hybrid-global"]["localized_fraction"]["n"] == 1
    assert (result / "comparison.svg").is_file()
    with pytest.raises(ValueError):
        study.verify(tmp_path, "demo", "0"*64)
    study.verify(tmp_path, "demo", sha)
    labels = next((tmp_path / "annotations").rglob("truth.csv"))
    labels.write_text(labels.read_text()+"\n")
    with pytest.raises(ValueError, match="changed"):
        study.verify(tmp_path, "demo", sha)
    study.retire(tmp_path, "demo", sha, "used for development")
    with pytest.raises(ValueError, match="retired"):
        study.verify(tmp_path, "demo", sha)


def test_ambiguous_frames_are_excluded_disagreement_counts_and_vertical(tmp_path):
    from experiments.field_evaluation import observer, disagreement
    rows = [dict(theta_rad=0, time_s=i/10, x_px=10, y_px=0, segment="future",
                 simulation_rad=0) for i in range(5)]
    marks = {0: ("ambiguous", None, None), 1: ("occluded", None, None),
             2: ("visible", (10, 0), (0, 0)), 3: ("visible", (22, 0), (0, 0))}
    score = observer(rows, marks, 4, 3.141592653589793/2, 100)
    assert score["ambiguous"] == 1 and score["hidden"] == 1 and score["visible"] == 2
    assert score["false_positive"] == 2 and score["false_negative"] == 1
    assert score["position_rmse_px"] == pytest.approx(72**.5)
    assert score["future_rmse_rad"] == pytest.approx(0)
    assert score["normalized_mean_error"] == pytest.approx(.06)
    other = {**marks, 2: ("visible", (13, 4), (0, 0)), 3: ("ambiguous", None, None)}
    disagreement_row = disagreement({"A": marks, "B": other})[0]
    assert disagreement_row["paired_visible"] == 1
    assert disagreement_row["mean_px"] == 5
    assert disagreement_row["label_disagreements"] == 1


def test_session_intervals_require_independent_groups_and_exclude_missing():
    from experiments.field_evaluation import paired_summary
    sessions = ["A", "a", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K"]
    result = paired_summary(sessions, [1., 3., *([2.]*9), None])
    assert result["n"] == 11 and result["sessions"] == 10
    assert result["session_mean_ci95"] == [2., 2.]
    assert paired_summary(sessions[:3], [1., 2., None])["session_mean_ci95"] is None


def test_unavailable_arms_count_toward_trial_denominator_and_not_accepted():
    from experiments.field_evaluation import aggregate
    from experiments.field_study import ARMS
    failure = {"status": "software_failure"}
    trials = [dict(session_id="S1", truth="unsupported", arms={k: failure for k in ARMS})]
    result = aggregate(trials, ARMS)
    global_arm = result["arms"]["global"]
    assert global_arm["trials"] == 1 and global_arm["forecasts"] == 0
    assert global_arm["outcomes"]["model_outcome"]["unsupported"] == {"software_failure": 1}
    assert global_arm["metrics"]["visible_coverage"]["n"] == 0
    assert global_arm["false_acceptances"] == 0
    assert global_arm["correct_rejections"] == 0


def test_seal_rejects_changed_trial_and_forbids_recycled_session(tmp_path):
    from experiments import field_study as study
    from experiments.field_annotation import packet_info, save_labels
    study.initialize(tmp_path)
    m = study.template("L01", "S01", "locked-evaluation", "webm")
    m.update(permission="approved", provenance="test fixture only", camera="fixture", light="even",
             bob="round", target_cm=20, target_deg=10, pivot_px=[96, 19],
             measurements={"release_method": "manual"}, condition="baseline", truth="supported")
    write_json(tmp_path / "metadata/L01.json", m)
    shutil.copyfile("frontend/public/sample.webm", tmp_path / "locked-evaluation/L01.webm")
    study.packet(tmp_path, "L01", ["0"])
    info = packet_info(tmp_path / "packets/L01")
    save_labels(tmp_path / "annotations/L01/A.csv", info, "A", {0: ("ambiguous", None, None)})
    lock = study.freeze(tmp_path, "locked-evaluation", "one", 4)
    with pytest.raises(ValueError, match="independent"):
        study.freeze(tmp_path, "locked-evaluation", "two", 5)
    m["light"] = "side"
    write_json(tmp_path / "metadata/L01.json", m)
    with pytest.raises(ValueError, match="changed"):
        study.verify(tmp_path, "one", lock)
    m["split"] = "development"
    write_json(tmp_path / "metadata/L01.json", m)
    shutil.copyfile(tmp_path / "locked-evaluation/L01.webm", tmp_path / "development/L01.webm")
    with pytest.raises(ValueError, match="Retire"):
        study.freeze(tmp_path, "development", "tuning", 5)
    study.retire(tmp_path, "one", lock, "Reserved for development")
    assert study.freeze(tmp_path, "development", "tuning", 5)


def test_duplicate_measurements_are_not_silently_overwritten(tmp_path):
    from experiments.field_study import load
    source = tmp_path / "M01.json"
    source.write_text('{"measurements":{"length_m":0.3,"length_m":0.4}}')
    with pytest.raises(ValueError, match="Duplicate JSON"):
        load(source)


def test_demo_rejects_nonempty_path_before_modifying_data(tmp_path):
    from experiments.field_study import demo
    (tmp_path / "marker").write_text("existing")
    with pytest.raises(ValueError, match="empty"):
        demo(tmp_path)
    assert not (tmp_path / "plan.csv").exists()
