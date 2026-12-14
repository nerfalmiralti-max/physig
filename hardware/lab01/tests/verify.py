"""Read the actual STL bytes independently of the CAD kernel. Python stdlib only."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
if not __debug__:
    raise RuntimeError("Assertions must be active")
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "stl"
params = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "cad/design.json"
m = json.loads((folder/"geometry.json").read_text())
assert sha256(params.read_bytes().replace(b"\r\n", b"\n")).hexdigest() == m["parameters_sha256"]
assert set(m["parts"]) == {"foot", "pivot_holder", "angle_plate", "servo_bracket",
                           "slider", "crank", "electronics_tray"}
for name, item in m["parts"].items():
    b = (folder / (name+".stl")).read_bytes()
    assert sha256(b).hexdigest() == item["sha256"]
    assert len(b) == 84 + 50 * item["triangles"]
    assert struct.unpack_from("<I", b, 80)[0] == item["triangles"]
    edges = Counter()
    volume = 0
    for tri in struct.iter_unpack("<12fH", b[84:]):
        assert all(map(math.isfinite, tri))
        a, d, e = tri[3:6], tri[6:9], tri[9:12]
        assert len({a, d, e}) == 3
        edges.update(((a, d), (d, e), (e, a)))
        volume += sum(a[i]*(d[i-2]*e[i-1]-d[i-1]*e[i-2]) for i in range(3))/6
    assert volume > 0
    assert all(n == 1 and edges[v, u] == 1 for (u, v), n in edges.items())
    print(f"{name}: {item['triangles']} triangles, {volume:.1f} mm^3, closed oriented edges")
