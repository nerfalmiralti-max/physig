"""Lab-01 Mini. Millimetres. Example envelopes only, never a fit or safety certificate."""
import hashlib
import itertools
import json
import math
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from manifold3d import Manifold as M

ROOT = Path(__file__).resolve().parents[1]


def box(x, y, z, w, d, h):
    if min(w, d, h) <= 0:
        raise ValueError("Invalid box")
    return M.cube((w, d, h), center=True).translate((x, y, z))


def pin(x, y, z, dia, length, axis="z"):
    turn = {"x": (0, 90, 0), "y": (90, 0, 0), "z": (0, 0, 0)}
    return M.cylinder(length, dia/2, quality=36, center=True).rotate(turn[axis]).translate((x, y, z))


def build(c):
    side, gap, hole, size = c.post, c.fit_each_side, c.bolt_hole, c.socket_outer
    h, rear, radius = c.pivot_height, c.pivot_post_y, c.plate_radius
    a, b = c.release_post_offset, c.release_post_y
    u = side + 2*gap
    assert 0 < gap < 1 and size-u >= 10 and c.foot-size > 25 and c.foot_height >= 30

    def socket(x, y, z, height):
        return box(x, y, z, size, size, height) - box(x, y, z, u, u, height + 2)

    # Foot through-bolts to a clamped backing board. Timber terminates on board.
    foot = socket(0, 0, c.foot_height/2, c.foot_height) + box(0, 0, 4, c.foot, c.foot, 8)
    foot -= box(0, 0, 0, u, u, 20) + pin(0, 0, 22, hole, 2*size, "x")
    mounting = (c.foot-16)/2
    for x, y in itertools.product((-mounting, mounting), repeat=2):
        foot -= pin(x, y, 4, hole, 14)

    # Main post slips into the rear sleeve up to the underside of the boom.
    top = socket(0, rear, -1, 40) - pin(0, rear, -6, hole, 2*size, "x")
    top += box(0, (12+rear+size/2)/2, 26, size, rear+size/2-12, 16)
    # Restore the sleeve overlap, leaving 18 mm as the hard stop.
    top -= box(0, rear, 8, u, u, 20)
    top += box(0, 21, 7, 24, 18, 30)
    top -= pin(0, 21, 0, c.pivot_pin_d + 2*gap, 40, "y")
    # Protractor mounts on front face y=12. Two pins prevent rotation.
    plate = M.cylinder(3, radius, quality=144, center=True).rotate((90, 0, 0))
    plate = plate ^ box(0, 0, -radius/2 + 8, 2*radius + 4, 5, radius + 16)
    for x in (-7, 7):
        top -= pin(x, 21, 10, hole, 40, "y")
        plate -= pin(x, 0, 10, hole, 10, "y")
    plate -= pin(0, 0, 0, c.pivot_pin_d + 2*gap, 10, "y")
    for degree in range(-90, 91, 5):
        length = 10 if degree % 10 == 0 else 5
        mark = box(0, -1.4, -radius + length/2 + 1, 1, 1.4, length)
        plate -= mark.rotate((0, -degree, 0))

    # Tangent retainer travels only along +Y. The servo rotates below the yoke.
    r, cy = c.crank_radius, c.crank_y
    half = math.radians(c.crank_half_angle_deg)
    excursion = r*math.sin(half)
    lateral = r*(1-math.cos(half))
    q, z = c.slider_side, -c.shelf_height_below_pin
    assert 0 < half < math.pi/2 and q >= 5 and c.peg_d + 2*gap < 6
    assert cy - excursion > 62 and c.front_overhang >= c.bob_depth/2
    assert c.bob_depth/2+c.swing_margin_y+3 < 2*excursion-c.front_overhang < 25
    assert c.bob_depth/2+c.swing_margin_y < 25
    assert (c.horn_holes[0] > c.hub_clearance_d/2+c.horn_bolt_d and
            c.horn_holes[1]-c.horn_holes[0] > c.horn_bolt_d+2*gap+1 and
            r-c.horn_holes[1] > (c.horn_bolt_d+c.peg_d)/2+2*gap+1)
    w, d = c.servo_case
    sy = cy + d/2 - c.shaft_setback
    shelf = socket(a, b, z+9, 30) - pin(a, b, z+12, hole, 2*size, "x")
    shelf += box((a-12)/2, 66, z-3, a+12, 82, 6)
    shelf -= box(a, b, z-3, u, u, 16)
    shelf -= box(r, sy, z-3, w+2*gap, d+2*gap, 20)
    assert (c.tab_pitch - d - 2*gap - c.tab_d)/2 > 0.7
    assert sy+c.tab_pitch/2+c.tab_d/2 <= 105 and sy-c.tab_pitch/2-c.tab_d/2 >= 60
    for offset in [-1, 1]:
        shelf -= pin(r, sy+offset*c.tab_pitch/2, z, c.tab_d, 22)
    for y in [30, 51]:
        shelf += box(0, y, (z+8)/2, q+9, 10, 10-z)
        shelf -= box(0, y, 0, q+2*gap, 14, q+2*gap)
    for x in [45, 54]:
        shelf -= box(x, 50, z, 4, 11, 20)

    reach = cy-excursion+c.front_overhang
    slider = box(0, -reach/2, 0, q, reach, q)
    slider += box(lateral/2, 0, 0, lateral+16, 10, q)
    slider -= box(lateral/2, 0, 0, lateral+c.peg_d+2*gap, c.peg_d+2*gap, q+4)
    # Arm attaches to an actual horn, never to an assumed spline.
    arm = box(-r/2, 0, -9, r+10, 11, 3)
    for offset, diameter in [(0, c.hub_clearance_d), (r, c.peg_d+gap)] + [
            (v, c.horn_bolt_d+gap) for v in c.horn_holes]:
        arm -= pin(-offset, 0, -9, diameter, 6)

    ew, ed = c.electronics
    tray = box(0, 0, 2, ew+26, ed+10, 4)
    for sign in [-1, 1]:
        for band in [-ed/4, ed/4]:
            tray -= box(sign*(ew/2+4), band, 2, 4, 10, 10)
        tray -= pin(sign*(ew/2+8), 0, 2, hole, 8)

    parts = dict(foot=foot, pivot_holder=top, angle_plate=plate, servo_bracket=shelf,
                 slider=slider, crank=arm, electronics_tray=tray)
    # Check 41 discrete crank poses with nominal case, extension arm and drive peg.
    body = box(r, sy, z-c.servo_below_shelf/2, w, d, c.servo_below_shelf)
    upright = box(a, b, 0, side, side, 150)
    for angle in np.linspace(-c.crank_half_angle_deg, c.crank_half_angle_deg, 41):
        head = pin(-r, 0, -2, c.peg_d, 14)
        crank = (arm+head).rotate((0, 0, angle)).translate((r, cy, 0))
        slide = slider.translate((0, cy-r*math.sin(math.radians(angle)), 0))
        assert_clear({"crank": crank, "slider": slide, "shelf": shelf,
                      "post": upright, "case": body}, ["crank", "slider", "case"])

    xmin, xmax, ymin, ymax = c.board_bounds
    board = box((xmin+xmax)/2, (ymin+ymax)/2, -c.board_thickness/2,
                xmax-xmin, ymax-ymin, c.board_thickness)
    fixed = {"table": board, "pivot_base": foot.translate((0, rear, 0)),
             "main": box(0, rear, (h+18)/2, side, side, h+18),
             "top": top.translate((0, 0, h)), "scale": plate.translate((0, 10.5, h)),
             "tray": tray.translate((-90, 80, 0))}
    assert_clear(fixed, fixed)
    assert h-max(c.lengths) > c.bob_bound_radius + 25
    assert min(c.lengths) > radius + c.bob_bound_radius
    assert ymin <= min(0, b-c.foot/2) and ymax >= max(rear, b)+c.foot/2
    assert xmin <= -90-(ew+26)/2 and max(c.angles) <= 90 and min(c.angles) >= 0
    poses = []
    for length, angle in itertools.product(c.lengths, c.angles):
        t = math.radians(angle)
        # Bounding circle against square pin. Real nut facets require a separately measured offset.
        distance = c.bob_bound_radius + q/2*(math.cos(t)+math.sin(t))
        x = length*math.sin(t)-distance*math.cos(t)
        height = h-length*math.cos(t)-distance*math.sin(t)
        assert x+a+c.foot/2 <= xmax and x+a-c.foot/2 >= xmin
        stand = {"base": foot.translate((x+a, b, 0)),
                 "support": box(x+a, b, (h+25)/2, side, side, h+25),
                 "release": shelf.translate((x, 0, height)),
                 "motor": body.translate((x, 0, height))}
        assert_clear({**fixed, **stand}, stand)
        assert height+z-6 > c.foot_height and height+z-c.servo_below_shelf > 0
        poses.append(dict(length=length, angle=angle, pin_x=round(x, 2), pin_z=round(height, 2),
                          post_x=round(x+a, 2), cross_bolt_z=round(height+z+12, 2)))
    return parts, poses


def assert_clear(scene, selected):
    for a, b in itertools.combinations(scene, 2):
        if a in selected or b in selected:
            volume = (scene[a] ^ scene[b]).volume()
            if abs(volume) > 1e-6:
                raise ValueError(f"Interference {a}/{b}: {volume} mm³")


def stl(part):
    mesh = part.to_mesh()
    assert len(part.decompose()) == 1 and part.volume() > 0
    vertices = np.asarray(mesh.vert_properties)[:, :3].astype("float32")
    vertices -= vertices.min(axis=0)
    data = bytearray(b"PHYSIQ Lab-01 EXAMPLE ONLY, dimensions unverified, mm".ljust(80, b" "))
    data.extend(struct.pack("<I", len(mesh.tri_verts)))
    for tri in vertices[mesh.tri_verts]:
        n = np.cross(tri[1]-tri[0], tri[2]-tri[0])
        if np.linalg.norm(n) < 1e-8:
            raise ValueError("Degenerate mesh")
        data.extend(struct.pack("<12fH", *(n/np.linalg.norm(n)), *tri.flatten(), 0))
    return data, vertices.max(axis=0).tolist()


def main():
    if not __debug__:
        raise RuntimeError("Do not disable dimensional assertions")
    config = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "cad/design.json"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "stl"
    c = SimpleNamespace(**json.loads(config.read_text(encoding="utf-8")))
    solids, poses = build(c)
    manifest = {"parameters_sha256": hashlib.sha256(config.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
                "example_only": True, "poses_mm": poses, "parts": {}}
    out.mkdir(parents=True, exist_ok=True)
    for name, solid in solids.items():
        data, bounds = stl(solid)
        assert all(d <= bed for d, bed in zip(bounds, c.bed))
        manifest["parts"][name] = {"mm": bounds, "triangles": solid.num_tri(),
                                    "sha256": hashlib.sha256(data).hexdigest()}
        (out / (name+".stl")).write_bytes(data)
    (out / "geometry.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
    print(f"{len(solids)} solids, {len(poses)} fixture positions, 41 crank samples")


if __name__ == "__main__":
    main()
