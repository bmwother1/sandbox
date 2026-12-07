"""Make ../Wall-Clock-PRINT.zip (one folder per build plate, STLs in print orientation) and ../README.txt.
Run after build.py, check.py and print_plan.py:  python3 package.py [guide_url]"""
import json, os, sys, zipfile, math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
GUIDE = sys.argv[1] if len(sys.argv) > 1 else '(link in the session report)'
plates = json.load(open(os.path.join(ROOT, 'plates.json')))
parts = {p['name']: p for p in json.load(open(os.path.join(ROOT, 'parts.json')))['parts']}
pj = json.load(open(os.path.join(ROOT, 'parts.json')))
ck = json.load(open(os.path.join(ROOT, 'check.json')))
rods = pj['rods']
pw = ck['power']
rg = ck['regulation']
wb = ck['winding_blocked']


def hm(s):
    h, m = divmod(round(s/60), 60)
    return ('%d h %02d min' % (h, m)) if h else '%d min' % m


SETTINGS = dict(frame='0.20 mm layers, 3 walls, 20 % gyroid', gear='0.12 mm layers, 3 walls, 40 % grid',
                small='0.12 mm layers, 3 walls, 100 %', weight='0.24 mm layers, 3 walls, 15 % gyroid',
                click='PETG, 0.12 mm layers, 100 %')
total_s = sum(p['seconds'] for p in plates)
total_g = sum(p['grams'] for p in plates)

L = []
L.append('PENDULUM WALL CLOCK - PRINT FILES AND PARTS LIST')
L.append('')
L.append('Build guide (how it works, assembly, setting up, troubleshooting): ' + GUIDE)
L.append('')
L.append('A weight-driven wall clock with a 1-second pendulum and a Graham deadbeat escapement. Hour, minute and seconds')
L.append('hands. Ticks twice a second. Runs about %d hours on one winding (wind it once a day).' % int(pw['run_hours']))
L.append('')
L.append('Printer: Bambu Lab P1S or any printer with a bed of 235 mm or more. Every STL is already in print orientation.')
L.append('No supports. PLA for everything except the click (PETG; PLA works if that is all you have).')
L.append('')
L.append('PRINT fit_test FIRST. Top row: bearing pockets %s mm. Bottom row: holes %s mm' % (
    ' / '.join('%.2f' % d for d in pj['fit']['pockets']), ' / '.join('%.2f' % d for d in pj['fit']['holes'])))
L.append('(press, press, press, turning fit, screw pilot). The notches mark the sizes the parts use: a bearing should press into')
L.append('the %.2f mm pocket with your thumb and stay; the steel rod should grip in the %.2f mm hole but still push through by hand,' % (
    pj['fit']['pocket'], pj['fit']['press']))
L.append('and turn freely in the %.2f mm hole. If a neighbour fits better, change BEARING_D, ROD_PRESS or ROD_SLIDE at the top' % pj['fit']['slide'])
L.append('of src/build.py and run it again before printing the rest.')
L.append('')
L.append('PRINT PLAN  (times from PrusaSlicer set up like a P1S at default speeds; Bambu Studio will differ a little)')
L.append('----------')
for p in plates:
    L.append('Plate %-3s %-52s %-4s %12s %7.1f g' % (p['id'], p['title'], p['material'], hm(p['seconds']), p['grams']))
    names = []
    for n in p['parts']:
        if n not in names:
            names.append(n)
    L.append('          %s' % ', '.join(n + (' x%d' % p['parts'].count(n) if p['parts'].count(n) > 1 else '') for n in names))
    L.append('          %s' % SETTINGS[p['profile']])
L.append('Total     %.1f hours, %.0f g of filament' % (total_s/3600, total_g))
L.append('')
L.append('Dial: print it white or cream. At %.1f mm (the first layer of the raised numerals) add a filament change to black.' % 2.4)
L.append('Hands, end cap and the two pendulum nuts look best in black.')
L.append('')
L.append('BUY')
L.append('---')
L.append(' 11  MR63ZZ ball bearings, 3 x 6 x 2.5 mm')
L.append('  1  3 mm steel rod (silver steel or ground rod), 500 mm. Cut: %s' % ', '.join(
    '%s %d mm' % (dict(A='anchor', E='escape', T='third', F='fourth', C='centre', G='great wheel')[k], v) for k, v in rods.items()))
L.append('     Round off the cut ends with a file so they slide through the bearings.')
L.append('  1  M5 threaded rod, 300 mm (the pendulum rod) and 3 M5 nuts')
L.append('  8  M3 x 10 button-head screws (pillars)')
L.append('  8  M3 x 8 button-head screws (4 dial, 1 minute-wheel stud, 3 weight lid)')
L.append('  4  M3 x 20 button-head screws + 4 M3 nuts (pendulum bob)')
L.append('  1  M3 x 16 screw + 1 M3 nut (pendulum hub clamp)')
L.append('  1  small compression spring, about 5-6 mm across and 8-10 mm long (holds the hands\' friction drive)')
L.append('     (any light spring that slides over a 3 mm rod; a pen spring cut short works)')
L.append('  ~2 kg of 4.5 mm steel BBs: about %d g in the pendulum bob and 1.5 kg in the weight' % rg['bob_bb_g'])
L.append('     (the weight can also be filled with steel nuts, washers or lead shot: you want 1.5 to 2 kg)')
L.append('  2 m of 1 mm braided line (braided fishing line or Dyneema cord, 20 kg or stronger). Cut %.2f m.' % pw['line_cut_m'])
L.append('  2  wood screws about 4 x 40 mm and wall plugs to suit your wall')
L.append('')
L.append('HANG IT  with the centre of the dial at least 1.6 m above the floor (or anything below it): fully wound, the bottom')
L.append('of the weight is %.2f m below the dial centre and it falls %d mm an hour, so 1.6 m gives %d hours.' % (
    pw['weight_bottom_below_centre_m'], round(pw['line_mm_per_hour']), int(pw['run_hours_by_centre_height']['1.6'])))
L.append('')
L.append('WIND  the key on the square at 9 o\'clock, clockwise, about 8 turns a day. Stop when the top of the weight is level')
L.append('with the bottom of the dial. The hour hand covers the square for about an hour around %d o\'clock: wind before or after.' % round(wb['around_hour']))
L.append('')
L.append('REGULATE  with the knurled nut under the bob: up = faster. One full turn changes the rate by about %d s a day,' % round(rg['s_per_day_per_turn']))
L.append('one of its 10 marks by about %d s a day.' % round(rg['s_per_day_per_mark']))
L.append('')
L.append('Every part was checked by src/check.py: gear meshes with parts printed 0.1 mm over or under size and arbors 0.2 mm off,')
L.append('the escapement in 12 print-error cases, the click, 3D clearances of every moving part over its full travel, run time,')
L.append('loads and printability. Results in check.json.')
txt = '\n'.join(L) + '\n'
open(os.path.join(ROOT, 'README.txt'), 'w').write(txt)

zp = os.path.join(ROOT, 'Wall-Clock-PRINT.zip')
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('Wall-Clock-PRINT/PRINT_LIST.txt', txt)
    for p in plates:
        folder = 'Wall-Clock-PRINT/%s_%s_%s' % (p['id'], p['material'], p['title'].split(' (')[0].replace(', ', '_').replace(' ', '_'))
        for n in sorted(set(p['parts'])):
            z.write(os.path.join(ROOT, 'stl', n + '.stl'), '%s/%s%s.stl' % (folder, n, '_x%d' % p['parts'].count(n) if p['parts'].count(n) > 1 else ''))
print(txt)
print('wrote', zp, '%.1f MB' % (os.path.getsize(zp)/1e6))
