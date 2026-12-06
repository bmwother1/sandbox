"""Write README.txt and the two download zips from page_data.json, plates.json and stl/.

Calibre-01-Demonstrator-STL.zip    README, every STL and the source code
Calibre-01-Demonstrator-PRINT.zip  only the files to print, one folder per printer profile, with a checklist
Run page_data.py (and print_plan.py, when parts change) first.
"""
import json, os, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
BOOK = 'https://claude.ai/artifact/BiLDGup1QJJf1XmrNKoQLg'
EXPLAINER = 'https://claude.ai/artifact/RjKvdYksNKAJjdSBL9p83U'
d = json.load(open(os.path.join(ROOT, 'page_data.json')))
P = {p['name']: p for p in d['parts']}
PLATES = d.get('plates', [])
AUD = json.load(open(os.path.join(ROOT, 'audit.json')))     # written by audit.py
assert AUD['failed'] == 0, AUD
AUDIT_N = AUD['checks']


def hm(s):
    h, m = divmod(round(s / 60), 60)
    return '%d h %02d min' % (h, m) if h else '%d min' % m


def plan_lines():
    if not PLATES:
        return []
    need = [p for p in PLATES if p['id'] != '6b']
    L = ['PRINT PLAN', '----------']
    for p in PLATES:
        L.append('Plate %-3s %-32s %-4s %13s %7.1f g%s' % (p['id'], p['title'], p['material'], hm(p['seconds']), p['grams'],
                                                          '  (optional)' if p['id'] == '6b' else ''))
        L.append('          ' + ', '.join(p['parts']))
    L += ['Total (without 6b): %s of printing, %.0f g PLA, %.0f g PETG.' % (
              hm(sum(p['seconds'] for p in need)), sum(p['grams'] for p in need if p['material'] == 'PLA'),
              sum(p['grams'] for p in need if p['material'] == 'PETG')),
          'Times: PrusaSlicer set up like a P1S at default speeds. Bambu Studio will show its own figure.',
          'Add a few minutes per plate for heating and bed levelling. Give plate 5 (spacers) a 3-5 mm brim.', '']
    return L


F = d['fit']
HEAD = ['Printer: Bambu Lab P1S (256 x 256 mm bed). Every STL is already in print orientation. No supports needed.',
        'PRINT fit_test.stl FIRST. Top row: bearing pockets %s mm. Bottom row: rod holes %s mm.' % (
            ' / '.join('%.2f' % x for x in F['pockets']), ' / '.join('%.2f' % x for x in F['holes'])),
        'The notches point at the sizes the parts use: %.2f mm pockets (a bearing presses in with your thumb and stays)' % F['pocket'],
        'and %.2f mm rod holes (grip the rod firmly; it can still be pushed by hand). The %.2f mm hole is the spacers\' slide fit,' % (F['press'], F['slide']),
        'the %.2f mm hole the screw clearance. If a neighbour fits better, regenerate the parts with that size before printing the rest' % F['screw'],
        '(BEARING_D and ROD_HOLE_PRESS at the top of src/build.py).', '']
HW = ['HARDWARE (where to buy: see the build book)', '--------',
      '15 x MR63ZZ ball bearings (3 x 6 x 2.5 mm), buy 20: 7 plate, 3 train bridge, 1 escape bridge, 1 balance cock,',
      '     1 pallet cock, 2 barrel bridge (winding arbor, one per face). The barrel tube turns in a plain hole.',
      '3 mm steel rod, about %d mm with the 6 mm impulse pin (e.g. McMaster-Carr 1327K504, 400 mm)' % round(sum(d['rods'].values()) + 6),
      'Screws: all M3 button head (ISO 7380), so the heads stay low under the hands and knob.',
      '%d x M3x12 (bridges and balance cock)' % d['posts'],
      '%d x M3x10 (pallet cock x%d, click pivot x1)' % (d['pc_feet'] + 1, d['pc_feet']),
      '1 x M3x8 (hairspring stud, driven down through the balance cock)',
      '8 x M3x6 grub screws, cup point (timing screws in the balance rim)',
      'Before you start: wash the grease out of the balance, pallet and escape bearings and oil them lightly.',
      '     Greased ZZ bearings can need several times the knob torque (see the build book).', '']

# ---- README (full package)
L = ['CALIBRE 01 DEMONSTRATOR - PRINT FILES (v3)', '', 'Full build book with 3D model: ' + BOOK,
     'How it works, part by part (escapement frame by frame, checks, troubleshooting): ' + EXPLAINER, ''] + HEAD + [
     'v3 changes (from the deep check, src/deep_check.py):',
     ' - Barrel, tube and hex are one print. The ratchet slides onto the hex and a barrel cap holds it down,',
     '   so winding torque never passes through a press fit on the smooth rod. 15 bearings instead of 16.',
     ' - Escape wheel teeth have rounded tips (0.3 mm), more drop and more run, so the escapement still',
     '   works with parts printed 0.1-0.15 mm oversize or arbors 0.1 mm off.',
     ' - New pallet-fork notch and horns: the impulse pin can no longer jam on the way in or out.',
     ' - Impulse pin pressed down from the top; the roller rides above the fork.',
     ' - Hands at two heights (centre hand below, seconds hand above), so they cannot touch.',
     ' - Ratchet and crown wheel teeth cut deeper so the tips cannot bottom out.',
     ' - Bigger 40 mm knob; button-head screws; grub screws for timing; stud screw driven from above.',
     ' - Hands turn clockwise seen from above; the knob turns CLOCKWISE to drive.',
     'Every design passes the %d-point connection audit (src/audit.py) and the deep check.' % AUDIT_N, ''] + plan_lines() + ['PARTS', '-----']
for n, p in P.items():
    L.append('%-22s %-5s %-22s %s' % (n + '.stl', p['material'], p['size'], p['settings']))
L += [''] + HW + ['ROD CUT LIST', '------------']
L += ['%-17s %.1f mm' % (a, v) for a, v in d['rods'].items()]
L += ['Impulse pin       6.0 mm (press down from the top, flush with the roller top face; 4.2 mm hangs below)', '',
      'ARBOR STACKS (bottom to top; each part presses down onto the spacer below it)',
      '-----------------------------------------------------------------------']
for a, v in d['stacks'].items():
    L.append(a + ': ' + '  ->  '.join(('spacer %.1f mm' % (s['z1'] - s['z0'])) if s['name'].startswith('spacer_') and s['name'] != 'spacer_winding'
                                      else s['title'] for s in v))
L += ['', 'CLICK: seat it on the round boss with an M3x10, snug but free to swing. The spring arm rests against',
      'the small post beside it, holding the tip in the ratchet teeth with about 0.7 mm of preload.', '',
      'Turn the winding knob CLOCKWISE to drive the movement (seen from above).',
      'Hairspring choices: 0.85 mm ~%.2f Hz, 1.0 mm ~%.2f Hz, 1.15 mm ~%.2f Hz.' % (d['freq']['0.85'], d['freq']['1.0'], d['freq']['1.15']), '']
readme = '\n'.join(L)
open(os.path.join(ROOT, 'README.txt'), 'w').write(readme)

stl_dir = os.path.join(ROOT, 'stl')
stls = sorted(os.listdir(stl_dir))
assert set(stls) == {n + '.stl' for n in P}, set(stls) ^ {n + '.stl' for n in P}
full = os.path.join(ROOT, 'Calibre-01-Demonstrator-STL.zip')
with zipfile.ZipFile(full, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('Calibre-01-Demonstrator/README.txt', readme)
    for f in stls:
        z.write(os.path.join(stl_dir, f), 'Calibre-01-Demonstrator/stl/' + f)
    for f in ['audit.py', 'build.py', 'deep_check.py', 'escapement.py', 'gears.py', 'layout.py', 'layout.json', 'page_data.py',
              'print_plan.py', 'p1s_estimate.ini', 'package.py', 'swing_check.py']:
        z.write(os.path.join(HERE, f), 'Calibre-01-Demonstrator/src/' + f)

# ---- print-only pack, one folder per printer profile
FOLD = {'fit_test': '0_PRINT_FIRST_fit_test',
        'gear': '1_PLA_moving_parts_0.12mm_3walls_40infill',
        'struct': '2_PLA_plate_and_bridges_0.20mm_3walls_15gyroid',
        'small': '3_PLA_spacers_and_collars_0.12mm_100infill_upright',
        'spring': '4_PETG_hairsprings_0.20mm_0.5line_2walls',
        'pawl': '5_PETG_click_0.12mm_100infill'}
groups = {}
for n in P:
    groups.setdefault(FOLD['fit_test'] if n == 'fit_test' else FOLD[P[n]['kind']], []).append(n)
L = ['CALIBRE 01 DEMONSTRATOR - PRINT PACK (v3)', '',
     'Only the files you print. Each folder is one printer profile, so you can load a whole folder onto',
     'one or more plates in Bambu Studio with the same settings. The plate plan below groups them into',
     'eight plates. Build book, 3D model and assembly steps: ' + BOOK,
     'How it works, part by part: ' + EXPLAINER, ''] + HEAD + plan_lines() + ['CHECKLIST BY FOLDER', '-------------------', '']
for f in sorted(groups):
    L += [f, '-' * len(f)]
    for n in groups[f]:
        p = P[n]
        extra = '  (the one to fit)' if n == 'hairspring_1.0' else '  (optional alternative)' if n.startswith('hairspring') else ''
        L.append('[ ] %-24s %-5s %-20s%s' % (n + '.stl', p['material'], p['size'], extra))
    L.append('')
L += HW
plist = '\n'.join(L)
pack = os.path.join(ROOT, 'Calibre-01-Demonstrator-PRINT.zip')
with zipfile.ZipFile(pack, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('Calibre-01-PRINT/PRINT_LIST.txt', plist)
    for f, ns in groups.items():
        for n in ns:
            z.write(os.path.join(stl_dir, n + '.stl'), 'Calibre-01-PRINT/%s/%s.stl' % (f, n))
print('README.txt, %s (%d STLs), %s' % (os.path.basename(full), len(stls), os.path.basename(pack)))
