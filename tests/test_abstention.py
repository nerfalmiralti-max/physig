import json

import pytest


def test_rejection_does_not_erase_conditional_forecasts_or_merge_ambiguity():
    from experiments.abstention import matrix

    def case(state, interpretation, selected=None, forecast="ideal"):
        return dict(state=state, interpretation=interpretation, forecast_model=forecast,
                    selected=selected, true_model="ideal", category="supported")

    rows = [case("supported_model", "conditional_on_reference_and_geometry", "linear"),
            case("ambiguous_models", "hypothesis_conditional"),
            case("ambiguous_models", "geometry_compromised"),
            case("unsupported_dynamics_suspected", "withheld"),
            case("insufficient_observations", "withheld", forecast=None)]
    baseline = matrix(rows)["supported"]
    assert (baseline["accept"], baseline["ambiguous"], baseline["reject"]) == (1, 2, 2)
    assert baseline["correct_equation"] == 0 and baseline["forecasts"]["reject"] == 1
    physical = matrix(rows, physical=True)["supported"]
    assert (physical["accept"], physical["ambiguous"], physical["reject"]) == (1, 1, 3)
    assert physical["states"]["unsupported_dynamics_suspected"] == 1
    assert physical["forecasts"] == {"accept": 1, "ambiguous": 1, "reject": 2}
    with pytest.raises(ValueError):
        matrix([case("unrecognized", "withheld")])


def test_abstention_requires_an_unchanged_development_lock(tmp_path):
    from experiments.abstention import run

    lock = tmp_path / "manifest.json"
    out = tmp_path / "results"
    lock.write_text(json.dumps({"split": "development", "signature": {"scoring": "wrong"}}))
    with pytest.raises(ValueError, match="lock"):
        run("locked", out, lock)
    assert not out.exists()
