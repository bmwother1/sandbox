"""Print-time estimate: slice each build plate with PrusaSlicer set up like a Bambu Lab P1S (default speeds).
Needs prusa-slicer on PATH. Writes ../plates.json. Bambu Studio will give its own, more exact figure."""
import subprocess, re, json, sys, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, '..', 'stl') + '/'
INI = os.path.join(HERE, 'p1s_estimate.ini')
TMP = tempfile.mkdtemp()
PROF = {
 # name: (layer, perimeters, infill %, pattern, top, bottom, outer, inner, infill speed, solid speed, top speed, maxvol, slowdown s, density, width)
 'struct': dict(layer=0.20, per=3, fill=15, pat='gyroid', top=5, bot=3, ext=200, perim=300, inf=270, sol=250, tops=200, mv=21, slow=4, dens=1.24, w=0.42),
 'gear':   dict(layer=0.12, per=3, fill=40, pat='grid',  top=7, bot=5, ext=150, perim=250, inf=250, sol=200, tops=150, mv=21, slow=4, dens=1.24, w=0.42),
 'small':  dict(layer=0.12, per=3, fill=100, pat='rectilinear', top=7, bot=5, ext=150, perim=250, inf=250, sol=200, tops=150, mv=21, slow=4, dens=1.24, w=0.42),
 'spring': dict(layer=0.20, per=2, fill=15, pat='grid',  top=5, bot=3, ext=120, perim=150, inf=150, sol=150, tops=120, mv=12, slow=8, dens=1.27, w=0.50),
 'pawl':   dict(layer=0.12, per=3, fill=100, pat='rectilinear', top=7, bot=5, ext=100, perim=150, inf=150, sol=150, tops=100, mv=12, slow=8, dens=1.27, w=0.42),
}
PLATES = [
 ('0', 'Fit test (print first)', 'PLA', 'struct', ['fit_test']),
 ('1', 'Main plate', 'PLA', 'struct', ['main_plate']),
 ('2', 'Bridges and cocks', 'PLA', 'struct', ['barrel_bridge', 'train_bridge', 'escape_bridge', 'balance_cock', 'pallet_cock']),
 ('3', 'Large wheels', 'PLA', 'gear', ['barrel', 'centre_wheel', 'balance_wheel', 'ratchet_wheel']),
 ('4', 'Train, escapement and winding', 'PLA', 'gear', ['third_wheel', 'fourth_wheel', 'escape_wheel', 'pallet_fork', 'balance_roller', 'crown_wheel_knob', 'seconds_hand', 'centre_hand']),
 ('5', 'Spacers, collar, washer and barrel cap', 'PLA', 'small', None),
 ('6', 'Hairspring (1.0 mm)', 'PETG', 'spring', ['hairspring_1.0']),
 ('6b', 'Spare hairsprings (optional)', 'PETG', 'spring', ['hairspring_0.85', 'hairspring_1.15']),
 ('7', 'Click', 'PETG', 'pawl', ['click']),
]
def hms(s):
    s = s.strip(); t = 0
    for v, u in re.findall(r'(\d+)([dhms])', s):
        t += int(v) * dict(d=86400, h=3600, m=60, s=1)[u]
    return t
allp = [n for _, _, _, _, ns in PLATES for n in (ns or [])] + [f[:-4] for f in os.listdir(STL) if f.startswith('spacer_')] + ['winding_collar', 'barrel_cap']
assert sorted(allp) == sorted(f[:-4] for f in os.listdir(STL) if f.endswith('.stl')), set(allp) ^ {f[:-4] for f in os.listdir(STL)}
out = []
for pid, title, mat, prof, names in PLATES:
    if names is None:
        names = sorted(f[:-4] for f in os.listdir(STL) if f.startswith('spacer_')) + ['winding_collar', 'barrel_cap']
    p = PROF[prof]
    args = ['prusa-slicer', '--export-gcode', '--load', INI, '--merge', '--center', '128,128',
            '--layer-height', str(p['layer']), '--perimeters', str(p['per']), '--fill-density', '%d%%' % p['fill'],
            '--fill-pattern', p['pat'], '--top-solid-layers', str(p['top']), '--bottom-solid-layers', str(p['bot']),
            '--external-perimeter-speed', str(p['ext']), '--perimeter-speed', str(p['perim']), '--infill-speed', str(p['inf']),
            '--solid-infill-speed', str(p['sol']), '--top-solid-infill-speed', str(p['tops']), '--max-volumetric-speed', str(p['mv']),
            '--slowdown-below-layer-time', str(p['slow']), '--filament-density', str(p['dens']), '--extrusion-width', str(p['w']),
            '--output', os.path.join(TMP, 'plate_%s.gcode' % pid)] + [STL + n + '.stl' for n in names]
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        print(pid, 'FAILED', r.stdout[-400:], r.stderr[-400:]); continue
    tail = open(os.path.join(TMP, 'plate_%s.gcode' % pid)).read()
    t = re.search(r'estimated printing time \(normal mode\) = (.+)', tail).group(1)
    g = float(re.search(r'filament used \[g\] = ([\d.]+)', tail).group(1))
    m = float(re.search(r'filament used \[mm\] = ([\d.]+)', tail).group(1))
    rec = dict(id=pid, title=title, material=mat, profile=prof, parts=names, seconds=hms(t), grams=round(g, 1), metres=round(m/1000, 2))
    out.append(rec)
    print('%-3s %-32s %-4s %-7s %8s  %6.1f g  %d parts' % (pid, title, mat, prof, t.strip(), g, len(names)))
json.dump(out, open(os.path.join(HERE, '..', 'plates.json'), 'w'), indent=1)
