"""Print-time estimate: slice each build plate with PrusaSlicer set up like a Bambu Lab P1S (default speeds).
Needs prusa-slicer on PATH. Writes ../plates.json. Bambu Studio will give its own, more exact figure."""
import subprocess, re, json, os, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, '..', 'stl') + '/'
INI = os.path.join(HERE, 'p1s_estimate.ini')
TMP = tempfile.mkdtemp()
PROF = {
 # layer, perimeters, infill %, pattern, top/bottom layers, speeds (outer, inner, infill, solid, top), max volumetric, slowdown, density, width
 'frame': dict(layer=0.20, per=3, fill=20, pat='gyroid', top=5, bot=4, ext=200, perim=300, inf=270, sol=250, tops=200, mv=21, slow=4, dens=1.24, w=0.42),
 'gear':  dict(layer=0.12, per=3, fill=40, pat='grid', top=7, bot=5, ext=150, perim=250, inf=250, sol=200, tops=150, mv=21, slow=4, dens=1.24, w=0.42),
 'small': dict(layer=0.12, per=3, fill=100, pat='rectilinear', top=7, bot=5, ext=150, perim=250, inf=250, sol=200, tops=150, mv=21, slow=4, dens=1.24, w=0.42),
 'weight': dict(layer=0.24, per=3, fill=15, pat='gyroid', top=4, bot=4, ext=200, perim=300, inf=270, sol=250, tops=200, mv=21, slow=4, dens=1.24, w=0.45),
 'click': dict(layer=0.12, per=3, fill=100, pat='rectilinear', top=7, bot=5, ext=100, perim=150, inf=150, sol=150, tops=100, mv=12, slow=8, dens=1.27, w=0.42),
}
SPACERS = sorted(f[:-4] for f in os.listdir(STL) if f.startswith('spacer_'))
PLATES = [
 ('0', 'Fit test (print this first)', 'PLA', 'small', ['fit_test']),
 ('1', 'Back plate', 'PLA', 'frame', ['back_plate']),
 ('2', 'Front plate', 'PLA', 'frame', ['front_plate']),
 ('3', 'Dial (light colour; change to dark for the numerals)', 'PLA', 'frame', ['dial']),
 ('4', 'Wheels', 'PLA', 'gear', ['centre_wheel', 'third_wheel', 'great_wheel', 'escape_wheel']),
 ('5', 'Fourth wheel, anchor, motion works, ratchet', 'PLA', 'gear', ['fourth_wheel', 'anchor', 'minute_wheel', 'hour_wheel', 'cannon_pinion', 'ratchet']),
 ('6', 'Drum, pillars and spacers', 'PLA', 'frame', ['drum'] + ['pillar']*4 + SPACERS + ['drive_collar', 'stud_washer']),
 ('7', 'Hands, cap and pendulum nuts (dark)', 'PLA', 'small', ['minute_hand', 'hour_hand', 'seconds_hand', 'end_cap', 'regulating_nut', 'lock_nut']),
 ('8', 'Pendulum bob and hub', 'PLA', 'frame', ['bob_front', 'bob_back', 'pendulum_hub', 'fill_plug', 'fill_plug']),
 ('9', 'Weight canister and lid', 'PLA', 'weight', ['weight_can', 'weight_lid']),
 ('10', 'Winding key', 'PLA', 'frame', ['key']),
 ('11', 'Click', 'PETG', 'click', ['click']),
]


def hms(s):
    t = 0
    for v, u in re.findall(r'(\d+)([dhms])', s.strip()):
        t += int(v)*dict(d=86400, h=3600, m=60, s=1)[u]
    return t


allp = {n for *_, ns in PLATES for n in ns}
have = {f[:-4] for f in os.listdir(STL) if f.endswith('.stl')}
assert allp == have, allp ^ have
out = []
for pid, title, mat, prof, names in PLATES:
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
        print(pid, 'FAILED', r.stdout[-600:], r.stderr[-600:])
        continue
    g_ = open(os.path.join(TMP, 'plate_%s.gcode' % pid)).read()
    t = re.search(r'estimated printing time \(normal mode\) = (.+)', g_).group(1)
    g = float(re.search(r'filament used \[g\] = ([\d.]+)', g_).group(1))
    m = float(re.search(r'filament used \[mm\] = ([\d.]+)', g_).group(1))
    rec = dict(id=pid, title=title, material=mat, profile=prof, parts=names, seconds=hms(t), grams=round(g, 1), metres=round(m/1000, 2),
               layer=p['layer'], infill=p['fill'])
    out.append(rec)
    print('%-3s %-52s %-4s %-6s %10s  %6.1f g  %d parts' % (pid, title, mat, prof, t.strip(), g, len(names)))
tot_s = sum(r['seconds'] for r in out)
tot_g = sum(r['grams'] for r in out)
print('total %.1f h, %.0f g' % (tot_s/3600, tot_g))
json.dump(out, open(os.path.join(HERE, '..', 'plates.json'), 'w'), indent=1)
