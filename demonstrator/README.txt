CALIBRE 01 DEMONSTRATOR - PRINT FILES (v2)

Full build book with 3D model: https://claude.ai/artifact/BiLDGup1QJJf1XmrNKoQLg

Printer: Bambu Lab P1S (256 x 256 mm bed). Every STL is already in print orientation. No supports needed.
PRINT fit_test.stl FIRST and check bearing pockets (5.95/6.05/6.15/6.25) and rod holes (2.85/2.95/3.05/3.4).

v2 changes: one-piece PETG click with a built-in spring arm (replaces click + click_spring);
click boss and spring post printed on the barrel bridge; winding arbor now runs in one bearing
in each face of the barrel bridge, with a washer (spacer_winding) under the crown wheel.
Every design passes a 93-point connection audit (src/audit.py).

PRINT PLAN
----------
Plate 0   Fit test (print first)           PLA         10 min     4.3 g
          fit_test
Plate 1   Main plate                       PLA     5 h 13 min   166.9 g
          main_plate
Plate 2   Bridges and cocks                PLA     1 h 26 min    41.2 g
          barrel_bridge, train_bridge, escape_bridge, balance_cock, pallet_cock
Plate 3   Large wheels                     PLA     2 h 07 min    37.3 g
          barrel, centre_wheel, balance_wheel, ratchet_wheel
Plate 4   Train, escapement and winding    PLA     1 h 54 min    26.5 g
          third_wheel, fourth_wheel, escape_wheel, pallet_fork, balance_roller, crown_wheel_knob, seconds_hand, centre_hand
Plate 5   Spacers, collar and washer       PLA         19 min     2.4 g
          spacer_balance_11, spacer_balance_12, spacer_balance_13, spacer_balance_14, spacer_barrel_0, spacer_barrel_1, spacer_centre_2, spacer_centre_3, spacer_escape_8, spacer_escape_9, spacer_fourth_6, spacer_fourth_7, spacer_pallet_10, spacer_third_4, spacer_third_5, spacer_winding, winding_collar
Plate 6   Hairspring (1.0 mm)              PETG         3 min     2.1 g
          hairspring_1.0
Plate 6b  Spare hairsprings (optional)     PETG         7 min     4.2 g  (optional)
          hairspring_0.85, hairspring_1.15
Plate 7   Click                            PETG         4 min     0.5 g
          click
Total (without 6b): 11 h 16 min of printing, 279 g PLA, 3 g PETG.
Times: PrusaSlicer set up like a P1S at default speeds. Bambu Studio will show its own figure.
Add a few minutes per plate for heating and bed levelling. Give plate 5 (spacers) a 3-5 mm brim.

PARTS
-----
barrel.stl             PLA   95 × 95 × 4.6 mm       0.12 mm layers, 3 walls, 40% infill
centre_wheel.stl       PLA   71 × 71 × 8.6 mm       0.12 mm layers, 3 walls, 40% infill
third_wheel.stl        PLA   64 × 64 × 14 mm        0.12 mm layers, 3 walls, 40% infill
fourth_wheel.stl       PLA   64 × 64 × 18 mm        0.12 mm layers, 3 walls, 40% infill
escape_wheel.stl       PLA   48 × 48 × 8.0 mm       0.12 mm layers, 3 walls, 40% infill
pallet_fork.stl        PLA   42 × 38 × 5.6 mm       0.12 mm layers, 3 walls, 40% infill
balance_roller.stl     PLA   18 × 18 × 1.8 mm       0.12 mm layers, 3 walls, 40% infill
balance_wheel.stl      PLA   80 × 80 × 4.0 mm       0.12 mm layers, 3 walls, 40% infill
hairspring_1.0.stl     PETG  59 × 52 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
hairspring_0.85.stl    PETG  59 × 51 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
hairspring_1.15.stl    PETG  59 × 52 × 2.4 mm       PETG, 0.20 mm layers, 0.5 mm line width, 2 walls
ratchet_wheel.stl      PLA   64 × 64 × 4.0 mm       0.12 mm layers, 3 walls, 40% infill
crown_wheel_knob.stl   PLA   34 × 34 × 20 mm        0.12 mm layers, 3 walls, 40% infill
winding_collar.stl     PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_winding.stl     PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
click.stl              PETG  23 × 18 × 3.5 mm       PETG, 0.12 mm layers, 100% infill (solid spring arm)
seconds_hand.stl       PLA   44 × 6 × 1.2 mm        0.12 mm layers, 3 walls, 40% infill
centre_hand.stl        PLA   23 × 7 × 1.2 mm        0.12 mm layers, 3 walls, 40% infill
balance_cock.stl       PLA   81 × 45 × 7.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill
barrel_bridge.stl      PLA   105 × 92 × 10 mm       0.20 mm layers, 3 walls, 15% gyroid infill
train_bridge.stl       PLA   111 × 85 × 6.0 mm      0.20 mm layers, 3 walls, 15% gyroid infill
escape_bridge.stl      PLA   85 × 41 × 6.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill
pallet_cock.stl        PLA   63 × 51 × 3.6 mm       0.20 mm layers, 3 walls, 15% gyroid infill
main_plate.stl         PLA   240 × 240 × 45 mm      0.20 mm layers, 3 walls, 15% gyroid infill
spacer_barrel_0.stl    PLA   6 × 5 × 4.8 mm         0.12 mm layers, 100% infill
spacer_barrel_1.stl    PLA   28 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_centre_2.stl    PLA   6 × 5 × 4.8 mm         0.12 mm layers, 100% infill
spacer_centre_3.stl    PLA   24 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_third_4.stl     PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
spacer_third_5.stl     PLA   23 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_fourth_6.stl    PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_fourth_7.stl    PLA   20 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_escape_8.stl    PLA   16 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_escape_9.stl    PLA   15 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_pallet_10.stl   PLA   24 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_balance_11.stl  PLA   21 × 5 × 4.8 mm        0.12 mm layers, 100% infill
spacer_balance_12.stl  PLA   8 × 5 × 4.8 mm         0.12 mm layers, 100% infill
spacer_balance_13.stl  PLA   5 × 5 × 0.6 mm         0.12 mm layers, 100% infill
spacer_balance_14.stl  PLA   5 × 5 × 0.8 mm         0.12 mm layers, 100% infill
fit_test.stl           PLA   70 × 16 × 5.0 mm       0.20 mm layers, 3 walls, 15% gyroid infill

HARDWARE (where to buy: see the build book)
--------
16 x MR63ZZ ball bearings (3 x 6 x 2.5 mm): 7 plate, 6 bridges/balance cock, 1 pallet cock, 2 barrel bridge (winding arbor, one per face)
3 mm steel rod, about 370 mm (e.g. McMaster-Carr 1327K504, 400 mm)
9 x M3x6 (8 timing screws + hairspring stud)
7 x M3x12 (bridges and balance cock)
3 x M3x10 (pallet cock x2, click pivot x1)

ROD CUT LIST
------------
Barrel arbor      52.6 mm
Centre arbor      49.4 mm
Third arbor       47.6 mm
Fourth arbor      49.4 mm
Escape arbor      47.6 mm
Pallet arbor      32.8 mm
Balance staff     47.6 mm
Winding arbor     27.3 mm
Impulse pin       6.0 mm (press flush with the roller underside; 4.2 mm stands up)

ARBOR STACKS (bottom to top; each part presses down onto the spacer below it)
-----------------------------------------------------------------------
Barrel arbor: spacer 6.0 mm  ->  Barrel  ->  spacer 28.0 mm  ->  Ratchet wheel
Centre arbor: spacer 5.8 mm  ->  Centre wheel and pinion  ->  spacer 24.2 mm  ->  Centre hand
Third arbor: spacer 0.8 mm  ->  Third wheel and pinion  ->  spacer 23.4 mm
Fourth arbor: spacer 0.6 mm  ->  Fourth wheel and pinion  ->  spacer 19.6 mm  ->  Seconds hand
Escape arbor: spacer 15.6 mm  ->  Escape wheel and pinion  ->  spacer 15.0 mm
Pallet arbor: spacer 24.0 mm  ->  Pallet fork
Balance staff: spacer 21.4 mm  ->  Roller (impulse pin carrier)  ->  spacer 7.6 mm  ->  Balance wheel  ->  spacer 0.6 mm  ->  Hairspring, 1.0 mm  ->  spacer 0.8 mm
Winding arbor: Winding collar  ->  Winding washer  ->  Crown wheel and winding knob

CLICK: seat it on the round boss with an M3x10, snug but free to swing. The spring arm rests against
the small post beside it, holding the tip in the ratchet teeth with about 0.7 mm of preload.

Turn the winding knob ANTICLOCKWISE to drive the movement.
Hairspring choices: 0.85 mm ~0.78 Hz, 1.0 mm ~1.00 Hz, 1.15 mm ~1.23 Hz.
