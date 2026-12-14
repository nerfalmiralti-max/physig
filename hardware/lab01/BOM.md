# Lab-01 Mini · parts for one setup

The owner identified the items in the first group. Presence, exact variant, dimensions, ratings, condition and compatibility still need inspection. The second group describes a proposed build. Reuse laboratory stock where possible. No purchases or printer access assumed.

## Inventory to check

| Qty used | Item | Check before use |
|---:|---|---|
| 1 | ESP32 development board + data cable | Read PCB and module identifiers, confirm USB, pinout, boot behavior, underside and connector clearance. USB cable must carry data. |
| 1 | MG90S with stock horn and retaining screw | Identify actual vendor and variant. Check case, tabs, spline, shaft offset, horn pitch and output height. Obtain permitted voltage range, peak current, input thresholds and timing. |
| 1 | Normally open tactile switch | Map opposite contacts by continuity. |
| 1 | 470 µF, 25 V electrolytic | Verify value, polarity marks, condition and suitability for pulses. |
| 1 | Protected regulated 5 V power bank | Check current rating including transient demand, low-load shutoff and restart behavior. |
| 1 each | USB-to-DC lead and REXANT 5.5 × 2.1 mm female terminal | Match actual inner and outer diameters, strain relief, wire rating and polarity. Verify the lead outputs plain regulated DC without voltage conversion. |
| 1 | Breadboard | Logic only. Measure full occupied footprint for tray. |
| 4 | Insulated logic jumpers | Button pair, shared ground, PWM. Do not run servo supply current through loose Dupont jumpers. |
| 1 active + 1 spare | M14 nut | Measure mass, corner radius from center, thickness including ties, actual center of mass and attachment security. Never stack the nuts. |
| 1 per line | Nylon thread | Cut measured working length plus knot and attachment allowance, inspect stretch, break rating and abrasion. |
| 1 each | Ulanzi MT-11, phone, multimeter | Confirm phone clamp, clearance, DC-voltage range and lead condition. |

## Mechanical and electrical completion

| Qty | Proposed item | Fit criterion or purpose |
|---:|---|---|
| 1 | Flat rigid backing board, example 720 × 242 × 18 mm | Through-bolt clearance underneath, clamped flush with head recesses or fully supported clear of hardware. |
| 2 | Straight square posts, example 20 × 20 mm, heights 503 and 510 mm | Primary support and movable release stand. Wood or other rigid verified material. Measure both axes along the full length. |
| 2 + 1 | Independent bench clamps + adjustable stop collar | Secure board against tipping. Support release carriage at variable height, using a rated split stop on the square post below the printed sleeve. A removable matched spacer stack can replace the stop if positively retained. |
| 2 | Foot prints | One socket per post. |
| 1 each | Pivot holder, angle plate, servo bracket, slider, crank, electronics tray | Six more prints, all in [STL](stl/). |
| 10 sets | Board through-fasteners | Four per foot and two for tray. Each set uses one bolt, two washers and one locking nut. Confirm diameter, head access and length through the actual stack. |
| 3 sets | Post cross fasteners | One per foot, one for pivot sleeve. Add one removable fourth set for fixed-height indexing only if verified safe for the post. |
| 2 sets | Angle plate fasteners | Lock plate against front of pivot block without obstructing the line. |
| 1 set | Smooth pivot shoulder pin with two line stops and positive rear retention | Center line at swing plane. Smooth contact throughout motion. No exposed threads at contact. |
| 2 sets | Servo tab fasteners | Must seat in actual tab holes and clear horn. Use vendor hardware where suitable. |
| 2 sets + 1 | Flush extension fasteners and captured smooth drive stud | Join stock horn to printed crank. Stud must clear slot over travel, no thread in sliding contact. |
| 1 | Insulated servo power harness with rated branch connector | Positive and return conductors, servo plug, local capacitor and ground branch. Match peak current and source protection. |
| 4 | Insulating straps | Two through tray slots across unoccupied breadboard ends, one at shelf, one at bank exit. Add cable retainers along post as needed. |
| 1 each | Soft surrogate, measured ruler or tape, independent plumb reference, protective enclosure | Dry checks, length and vertical measurements, containment. Provide eye protection for each participant. |

Counts cover one selected position. Move the second foot using a fresh verified mounting position or a separate clamped bearer. Closely spaced holes can compromise the board or post. Never drill through a previous hole pattern without reviewing residual material. Do not order screws by example dimensions. Select actual shank and grip lengths after measuring the assembled stack, washers, lock engagement and rear clearance.
