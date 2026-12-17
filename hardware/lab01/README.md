# PHYSIQ Lab-01 Mini

**IMPLEMENTED · digital fixtures and controller. OWNER ACTION REQUIRED · physical acceptance.** This is a candidate test fixture for the single-plane pendulum study. It runs without the web application. No physical apparatus, safe operating range, print fit, wiring, repeatability or M14 accuracy has been established. Do not print directly from the examples for operational use.

[Bill of materials](BOM.md) · [Measure first](assembly/MEASUREMENTS.md) · [Assembly, flashing and acceptance](assembly/GUIDE.md) · [Geometry and parts](stl/geometry.json) · [Controller](firmware/Lab01/Lab01.ino)

![Concept and exploded release assembly](drawings/assembly.svg)

![Conditional low voltage wiring plan](drawings/wiring.svg)

## Engineering intent

The boom supports a replaceable line and the second post places a positive-side tangential stop. A pin on a crank moves in a transverse slot. Two guides constrain motion to the optical axis. An unloaded stroke should take the stop back through the swing plane once, then leave the pendulum free. Surface friction, torsion and starting impulse need direct testing. The servo never supplies the oscillation. The button is remote from the moving mass.

Within the release carriage the motion plane is y = 0 and the positive y direction points away from the observer. For crank radius R and nominal half travel β, travel is 2R sin β. The example 19 mm and 57° imply 31.87 mm travel. The stop edge goes from −10 mm to +21.87 mm. The assumed maximum bob half-depth plus side excursion is 14 mm. Neither these dimensions nor the pulse-to-position map are verified. The nominal guide face begins at +25 mm. Remaining engagement and endpoint tolerance must be checked on the printed assembly. Overshoot beyond the first guide can jam the mechanism.

For angle θ measured from downward vertical, nominal center coordinates are (L sin θ, H − L cos θ) in x,z. The pin center is offset by −d(cos θ, sin θ). In the first quadrant a provisional contact-line offset d is the bounding radius plus half the square stop width times (cos θ + sin θ). The external tangent of this conservative envelope is a layout aid. It does not predict hex-face orientation, actual point contact or the loaded release angle. Adjust to the measured contact and record the achieved value. The engraved rear scale is a positioning aid with parallax. Reference angle and length require independent measurement.

## Reproduction

Run from this directory. Use a separate environment for [Manifold](https://manifoldcad.org/docs/html/index.html) and NumPy. The checked-in examples use 64-bit Python 3.14, the project's NumPy and manifold3d 4.0.0. Python CAD parameters are editable in [design.json](cad/design.json) and construction details in [model.py](cad/model.py). Keep dimensions of ears, sockets, offsets, thicknesses, fillet choices and process clearances under revision control. Keep the example files intact and use new paths for each actual apparatus.

```powershell
python -m pip install numpy manifold3d==4.0.0
python cad/model.py cad/design.json build/reproduction
python tests/verify.py build/reproduction cad/design.json
python tests/verify.py
python tests/reject.py
arduino-cli compile --fqbn esp32:esp32:esp32 --jobs 3 --build-path build/esp32 firmware/Lab01
```

Run the logic test from a Visual Studio developer shell with the build folder present.

```powershell
cl /nologo /EHsc /W4 /std:c++17 tests/controller.cpp /Fobuild/controller.obj /Febuild/controller.exe
.\build\controller.exe
```

## Independent digital recheck · 2026-12-17

On the checked-in meshes, tests/verify.py reported triangle counts of 946 (foot), 792 (pivot holder), 1374 (angle plate), 802 (servo bracket), 48 (slider), 604 (crank) and 388 (electronics tray). Seven rejection cases and the Windows host controller test passed. Arduino CLI 1.5.1 with Espressif core 3.3.12 compiled the sketch for `esp32:esp32:esp32` with exit code 0. The build reported 281,739 bytes of program storage (21%), 22,424 bytes of static RAM (6%) and 305,256 bytes remaining. The generic target is a compilation check only. The actual board, wiring, pulse limits, release impulse and swept volume remain unverified.

## Verification scope · 2026-12-14

- Generated seven connected positive-volume solids, checked provisional bed extents, then exported [binary STL files](stl/). Print two feet and one of each other part after physical review. A second reader checked the actual exported bytes against SHA-256, finite coordinates, triangle counts, positive oriented volume and two opposite uses per edge for every part.
- Checked selected pairwise solid intersections at 12 example fixture positions (200, 300, 400 mm by 10°, 30°, 60°, 90°) and at 41 discrete crank poses for slider, crank, drive peg, carriage, nominal servo body and post. Seven invalid configurations were rejected. This is a sampled static check. It excludes the real horn, fasteners, actuator backlash, deflection, swept cables, friction, tripping risk and dynamic string/bob contacts. Inspect the full sweep manually without forcing a powered servo. No stress analysis performed.
- The host C++ test exercised disabled configuration, held-button startup, parameter bounds, settling, contact bounce, single release, re-arming restrictions, timeout, clock rollover and fault handling. Firmware acceptance requires testing on the actual hardware. Keep the default profile disabled until the [measurement record](assembly/MEASUREMENTS.md) and power checks are complete.
- Verification method used `superpowers:verification-before-completion` for independent file read-back and explicit separation of host tests, build and physical acceptance. Configuration-specific results should be stored alongside each team's dated measurement record.
