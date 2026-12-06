import math, runpy, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path('build.py')
parts, PV, E, esc, W_POSE = g['parts'], g['PV'], g['E'], g['esc'], g['W_POSE']

def rot_about(m, deg, c):
    return m.translate([-c[0], -c[1], 0]).rotate([0, 0, deg]).translate([c[0], c[1], 0])

a = esc.HALF_LIFT + esc.RUN
fork, wheel, plate = parts['pallet_fork']['mesh'], parts['escape_wheel']['mesh'], parts['main_plate']['mesh']
others = [n for n in parts if n not in ('pallet_fork', 'escape_wheel', 'rod_PV', 'fit_test', 'hairspring_0.85', 'hairspring_1.15', 'balance_roller', 'balance_wheel', 'impulse_pin', 'timing_screws', 'hairspring_1.0', 'rod_B')
          and not n.startswith('spacer_pallet')]
for label, alpha, wrot in [('entry locked, on its banking', +a, -W_POSE), ('exit locked, on its banking', -a, -W_POSE - 12.0)]:
    f = rot_about(fork, g['MIR']*g['SIGN']*alpha, PV)     # local angles -> world (mirrored frame)
    w = rot_about(wheel, g['MIR']*wrot, E)
    print(label)
    print('   fork vs escape wheel: overlap %.3f mm3, gap %.3f mm' % ((f ^ w).volume(), f.min_gap(w, 2.0)))
    print('   fork vs plate (banking pins): overlap %.3f mm3, gap %.3f mm' % ((f ^ plate).volume(), f.min_gap(plate, 2.0)))
    worst = min(((f.min_gap(parts[n]['mesh'], 3.0), n) for n in others if n != 'main_plate'))
    print('   nearest other part: %s at %.2f mm' % (worst[1], worst[0]))
