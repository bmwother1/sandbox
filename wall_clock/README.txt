PENDULUM WALL CLOCK - PRINT FILES AND PARTS LIST

Build guide (how it works, assembly, setting up, troubleshooting): https://claude.ai/artifact/QLmgPMieLENPDBwUSkvn1w

A weight-driven wall clock with a 1-second pendulum and a Graham deadbeat escapement. Hour, minute and seconds
hands. Ticks twice a second. Runs about 30 hours on one winding (wind it once a day).

Printer: Bambu Lab P1S or any printer with a bed of 235 mm or more. Every STL is already in print orientation.
No supports. PLA for everything except the click (PETG; PLA works if that is all you have).

PRINT fit_test FIRST. Top row: bearing pockets 6.00 / 6.10 / 6.20 / 6.30 mm. Bottom row: holes 2.85 / 2.95 / 3.05 / 3.25 / 2.60 mm
(press, press, press, turning fit, screw pilot). The notches mark the sizes the parts use: a bearing should press into
the 6.10 mm pocket with your thumb and stay; the steel rod should grip in the 2.95 mm hole but still push through by hand,
and turn freely in the 3.25 mm hole. If a neighbour fits better, change BEARING_D, ROD_PRESS or ROD_SLIDE at the top
of src/build.py and run it again before printing the rest.

PRINT PLAN  (times from PrusaSlicer set up like a P1S at default speeds; Bambu Studio will differ a little)
----------
Plate 0   Fit test (print this first)                          PLA        20 min     6.5 g
          fit_test
          0.12 mm layers, 3 walls, 100 %
Plate 1   Back plate                                           PLA    2 h 15 min    59.7 g
          back_plate
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 2   Front plate                                          PLA    1 h 43 min    47.7 g
          front_plate
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 3   Dial (light colour; change to dark for the numerals) PLA    1 h 01 min    38.1 g
          dial
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 4   Wheels                                               PLA    2 h 48 min    39.2 g
          centre_wheel, third_wheel, great_wheel, escape_wheel
          0.12 mm layers, 3 walls, 40 % grid
Plate 5   Fourth wheel, anchor, motion works, ratchet          PLA    1 h 51 min    27.0 g
          fourth_wheel, anchor, minute_wheel, hour_wheel, cannon_pinion, ratchet
          0.12 mm layers, 3 walls, 40 % grid
Plate 6   Drum, pillars and spacers                            PLA    1 h 44 min    39.2 g
          drum, pillar x4, spacer_anchor_back, spacer_anchor_front, spacer_centre_back, spacer_centre_front, spacer_escape_back, spacer_escape_front, spacer_fourth_back, spacer_fourth_front, spacer_great_back, spacer_third_back, spacer_third_front, drive_collar, stud_washer
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 7   Hands, cap and pendulum nuts (dark)                  PLA        34 min     9.5 g
          minute_hand, hour_hand, seconds_hand, end_cap, regulating_nut, lock_nut
          0.12 mm layers, 3 walls, 100 %
Plate 8   Pendulum bob and hub                                 PLA    1 h 37 min    57.7 g
          bob_front, bob_back, pendulum_hub, fill_plug x2
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 9   Weight canister and lid                              PLA    1 h 40 min    92.7 g
          weight_can, weight_lid
          0.24 mm layers, 3 walls, 15 % gyroid
Plate 10  Winding key                                          PLA        15 min     6.4 g
          key
          0.20 mm layers, 3 walls, 20 % gyroid
Plate 11  Click                                                PETG        5 min     0.7 g
          click
          PETG, 0.12 mm layers, 100 %
Total     15.9 hours, 424 g of filament

Dial: print it white or cream. At 2.4 mm (the first layer of the raised numerals) add a filament change to black.
Hands, end cap and the two pendulum nuts look best in black.

BUY
---
 11  MR63ZZ ball bearings, 3 x 6 x 2.5 mm
  1  3 mm steel rod (silver steel or ground rod), 500 mm. Cut: anchor 80 mm, escape 52 mm, third 52 mm, fourth 72 mm, centre 85 mm, great wheel 68 mm
     Round off the cut ends with a file so they slide through the bearings.
  1  M5 threaded rod, 300 mm (the pendulum rod) and 3 M5 nuts
  8  M3 x 10 button-head screws (pillars)
  8  M3 x 8 button-head screws (4 dial, 1 minute-wheel stud, 3 weight lid)
  4  M3 x 20 button-head screws + 4 M3 nuts (pendulum bob)
  1  M3 x 16 screw + 1 M3 nut (pendulum hub clamp)
  1  small compression spring, about 5-6 mm across and 8-10 mm long (holds the hands' friction drive)
     (any light spring that slides over a 3 mm rod; a pen spring cut short works)
  ~2 kg of 4.5 mm steel BBs: about 323 g in the pendulum bob and 1.5 kg in the weight
     (the weight can also be filled with steel nuts, washers or lead shot: you want 1.5 to 2 kg)
  2 m of 1 mm braided line (braided fishing line or Dyneema cord, 20 kg or stronger). Cut 1.76 m.
  2  wood screws about 4 x 40 mm and wall plugs to suit your wall

HANG IT  with the centre of the dial at least 1.6 m above the floor (or anything below it): fully wound, the bottom
of the weight is 0.29 m below the dial centre and it falls 47 mm an hour, so 1.6 m gives 27 hours.

WIND  the key on the square at 9 o'clock, clockwise, about 8 turns a day. Stop when the top of the weight is level
with the bottom of the dial. The hour hand covers the square for about an hour around 9 o'clock: wind before or after.

REGULATE  with the knurled nut under the bob: up = faster. One full turn changes the rate by about 130 s a day,
one of its 10 marks by about 13 s a day.

Every part was checked by src/check.py: gear meshes with parts printed 0.1 mm over or under size and arbors 0.2 mm off,
the escapement in 12 print-error cases, the click, 3D clearances of every moving part over its full travel, run time,
loads and printability. Results in check.json.
