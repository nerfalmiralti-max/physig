"""Negative controls for the CAD generator. Requires the same environment as cad/model.py."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

cad = Path(__file__).resolve().parents[1]/"cad"
sys.path.insert(0, str(cad))
from model import build

params = json.loads((cad/"design.json").read_text())
for key, value in [("post", 34), ("crank_radius", 11), ("bob_depth", 38), ("tab_pitch", 23),
                   ("release_post_offset", 45), ("pivot_height", 400), ("angles", [91])]:
    try:
        build(SimpleNamespace(**{**params, key: value}))
    except (AssertionError, ValueError):
        print("Rejected", key, value)
    else:
        raise RuntimeError("Expected geometry rejection for "+key)
