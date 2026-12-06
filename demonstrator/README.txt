CALIBRE 01 DEMONSTRATOR - PRINT FILES (v3)

Full build book with 3D model: https://claude.ai/artifact/BiLDGup1QJJf1XmrNKoQLg
How it works, part by part (escapement frame by frame, checks, troubleshooting): https://claude.ai/artifact/RjKvdYksNKAJjdSBL9p83U

Printer: Bambu Lab P1S (256 x 256 mm bed). Every STL is already in print orientation. No supports needed.
PRINT fit_test.stl FIRST. Top row: bearing pockets 6.00 / 6.10 / 6.20 / 6.30 mm. Bottom row: rod holes 2.85 / 2.95 / 3.05 / 3.15 / 3.40 mm.
The notches point at the sizes the parts use: 6.10 mm pockets (a bearing presses in with your thumb and stays)
and 2.95 mm rod holes (grip the rod firmly; it can still be pushed by hand). The 3.15 mm hole is the spacers' slide fit,
the 3.40 mm hole the screw clearance. If a neighbour fits better, regenerate the parts with that size before printing the rest
(BEARING_D and ROD_HOLE_PRESS at the top of src/build.py).

v3 changes (from the deep check, src/deep_check.py):
 - Barrel, tube and hex are one print. The ratchet slides onto the hex and a barrel cap holds it down,
   so winding torque never passes through a press fit on the smooth rod. 15 bearings instead of 16.
 - Escape wheel teeth have rounded tips (0.3 mm), more drop and more run, so the escapement still
   works with parts printed 0.1-0.15 mm oversize or arbors 0.1 mm off.
 - New pallet-fork notch and horns: the impulse pin can no longer jam on the way in or out.
 - Impulse pin pressed down from the top; the roller rides above the fork.
 - Hands at two heights (centre hand below, seconds hand above), so they cannot touch.
 - Ratchet and crown wheel teeth cut deeper so the tips cannot bottom out.
 - Bigger 40 mm knob; button-head screws; grub screws for timing; stud screw driven from above.
 - Hands turn clockwise seen from above; the knob turns CLOCKWISE to drive.
Every design passes the 121-point connection audit (src/audit.py) and the deep check.

PRINT PLAN
----------
Plate 0   Fit test (print first)           PLA         10 min     4.3 g
          fit_test
Plate 1   Main plate                       PLA     5 h 12 min   166.7 g
          main_plate
Plate 2   Bridges and cocks                PLA     1 h 27 min    40.9 g
          barrel_bridge, train_bridge, escape_bridge, balance_cock, pallet_cock
Plate 3   Large wheels                     PLA     2 h 31 min    39.9 g
          barrel, centre_wheel, balance_wheel, ratchet_wheel
Plate 4   Train, escapement and winding    PLA     1 h 59 min    30.6 g
          third_wheel, fourth_wheel, escape_wheel, pallet_fork, balance_roller, crown_wheel_knob, seconds_hand, centre_hand
Plate 5   Spacers, collar, washer and barrel cap PLA         19 min     2.1 g
          spacer_balance_11, spacer_balance_12, spacer_balance_13, spacer_balance_14, spacer_barrel_0, spacer_centre_1, spacer_centre_2, spacer_escape_7, spacer_escape_8, spacer_fourth_5, spacer_fourth_6, spacer_pallet_10, spacer_pallet_9, spacer_third_3, spacer_third_4, spacer_winding, winding_collar, barrel_cap
Plate 6   Hairspring (1.0 mm)              PETG         4 min     2.5 g
          hairspring_1.0
Plate 6b  Spare hairsprings (optional)     PETG         8 min     5.1 g  (optional)
          hairspring_0.85, hairspring_1.15
Plate 7   Click                            PETG         4 min     0.4 g
          click
Total (without 6b): 11 h 46 min of printing, 284 g PLA, 3 g PETG.
Times: PrusaSlicer set up like a P1S at default speeds. Bambu Studio will show its own figure.
Add a few minutes per plate for heating and bed levelling. Give plate 5 (spacers) a 3-5 mm brim.

PARTS
-----
barrel.stl             PLA   95 × 95 × 44 mm        0.12 mm layers, 3 walls, 40% infill
centre_wheel.stl       PLA   71 × 71 × 8.6 mm       0.12 mm layers, 3 walls, 40% infill
third_wheel.stl        PLA   64 × 64 × 14 mm        0.12 mm layers, 3 walls, 40% infill
fourth_wheel.stl       PLA   64 × 64 × 18 mm        0.12 mm layers, 3 walls, 40% infill
escape_wheel.stl       PLA   48 × 48 × 8.0 mm       0.12 mm layers, 3 walls, 40% infill
pallet_fork.stl        PLA   42 × 39 × 5.2 mm       0.12 mm layers, 3 walls, 40% infill
balance_roller.stl     PLA   18 × 18 × 1.8 mm       0.12 mm layers, 3 walls, 40% infill
balance_wheel.stl      PLA   80 × 80 × 4.0 mm       0.12 mm layers, 3 walls, 40% infill
hairspring_1.0.stl     PETG  64 × 53 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
hairspring_0.85.stl    PETG  64 × 53 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
hairspring_1.15.stl    PETG  64 × 53 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
ratchet_wheel.stl      PLA   64 × 64 × 4.8 mm       0.12 mm layers, 3 walls, 40% infill
barrel_cap.stl         PLA   8 × 8 × 2.0 mm         0.12 mm layers, 100% infill
crown_wheel_knob.stl   PLA   40 × 40 × 20 mm        0.12 mm layers, 3 walls, 40% infill
winding_collar.stl     PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_winding.stl     PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
click.stl              PETG  27 × 12 × 3.5 mm       PETG, 0.12 mm layers, 100% infill (solid spring arm)
seconds_hand.stl       PLA   44 × 6 × 1.2 mm        0.12 mm layers, 3 walls, 40% infill
centre_hand.stl        PLA   23 × 7 × 1.2 mm        0.12 mm layers, 3 walls, 40% infill
balance_cock.stl       PLA   66 × 59 × 7.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill
barrel_bridge.stl      PLA   105 × 86 × 10 mm       0.20 mm layers, 3 walls, 15% gyroid infill
train_bridge.stl       PLA   111 × 85 × 6.0 mm      0.20 mm layers, 3 walls, 15% gyroid infill
escape_bridge.stl      PLA   85 × 41 × 6.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill
pallet_cock.stl        PLA   63 × 51 × 3.6 mm       0.20 mm layers, 3 walls, 15% gyroid infill
main_plate.stl         PLA   240 × 240 × 45 mm      0.20 mm layers, 3 walls, 15% gyroid infill
spacer_barrel_0.stl    PLA   6 × 5 × 4.8 mm         0.12 mm layers, 100% infill
spacer_centre_1.stl    PLA   6 × 5 × 4.8 mm         0.12 mm layers, 100% infill
spacer_centre_2.stl    PLA   24 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_third_3.stl     PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
spacer_third_4.stl     PLA   23 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_fourth_5.stl    PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_fourth_6.stl    PLA   20 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_escape_7.stl    PLA   16 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_escape_8.stl    PLA   15 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_pallet_9.stl    PLA   24 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_pallet_10.stl   PLA   5 × 5 × 0.4 mm         0.12 mm layers, 100% infill
spacer_balance_11.stl  PLA   27 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_balance_12.stl  PLA   5 × 5 × 2.2 mm         0.12 mm layers, 100% infill
spacer_balance_13.stl  PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_balance_14.stl  PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
fit_test.stl           PLA   66 × 17 × 5.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill

HARDWARE (where to buy: see the build book)
--------
15 x MR63ZZ ball bearings (3 x 6 x 2.5 mm), buy 20: 7 plate, 3 train bridge, 1 escape bridge, 1 balance cock,
     1 pallet cock, 2 barrel bridge (winding arbor, one per face). The barrel tube turns in a plain hole.
3 mm steel rod, about 364 mm with the 6 mm impulse pin (e.g. McMaster-Carr 1327K504, 400 mm)
Screws: all M3 button head (ISO 7380), so the heads stay low under the hands and knob.
7 x M3x12 (bridges and balance cock)
3 x M3x10 (pallet cock x2, click pivot x1)
1 x M3x8 (hairspring stud, driven down through the balance cock)
8 x M3x6 grub screws, cup point (timing screws in the balance rim)
Before you start: wash the grease out of the balance, pallet and escape bearings and oil them lightly.
     Greased ZZ bearings can need several times the knob torque (see the build book).

ROD CUT LIST
------------
Barrel arbor      54.6 mm
Centre arbor      49.4 mm
Third arbor       47.6 mm
Fourth arbor      51.4 mm
Escape arbor      47.6 mm
Pallet arbor      32.8 mm
Balance staff     47.6 mm
Winding arbor     27.3 mm
Impulse pin       6.0 mm (press down from the top, flush with the roller top face; 4.2 mm hangs below)

ARBOR STACKS (bottom to top; each part presses down onto the spacer below it)
-----------------------------------------------------------------------
Barrel arbor: spacer 6.0 mm  ->  Barrel  ->  Ratchet wheel  ->  Barrel cap
Centre arbor: spacer 5.8 mm  ->  Centre wheel and pinion  ->  spacer 24.2 mm  ->  Centre hand
Third arbor: spacer 0.8 mm  ->  Third wheel and pinion  ->  spacer 23.4 mm
Fourth arbor: spacer 0.6 mm  ->  Fourth wheel and pinion  ->  spacer 19.6 mm  ->  Seconds hand
Escape arbor: spacer 15.6 mm  ->  Escape wheel and pinion  ->  spacer 15.0 mm
Pallet arbor: spacer 24.0 mm  ->  Pallet fork  ->  spacer 0.4 mm
Balance staff: spacer 26.8 mm  ->  Roller (impulse pin carrier)  ->  spacer 2.2 mm  ->  Balance wheel  ->  spacer 0.6 mm  ->  Hairspring, 1.0 mm  ->  spacer 0.8 mm
Winding arbor: Winding collar  ->  Winding washer  ->  Crown wheel and winding knob

CLICK: seat it on the round boss with an M3x10, snug but free to swing. The spring arm rests against
the small post beside it, holding the tip in the ratchet teeth with about 0.7 mm of preload.

Turn the winding knob CLOCKWISE to drive the movement (seen from above).
Hairspring choices: 0.85 mm ~0.78 Hz, 1.0 mm ~1.00 Hz, 1.15 mm ~1.23 Hz.
