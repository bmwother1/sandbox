"""Fill page_template.html from check.json, plates.json and parts.json -> ../page/index.html
Run after check.py and print_plan.py:  python3 page_build.py [check_output.txt]"""
import json, os, sys, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
ck = json.load(open(os.path.join(ROOT, 'check.json')))
plates = json.load(open(os.path.join(ROOT, 'plates.json')))
pj = json.load(open(os.path.join(ROOT, 'parts.json')))
assert not ck['fail'], ck['fail']
n_ok = None
if len(sys.argv) > 1:
    n_ok = sum(1 for l in open(sys.argv[1]) if l.startswith('  ok '))
pw, rg, rods = ck['power'], ck['regulation'], pj['rods']
gears = ck['gears']
worst_play = min(v['backlash_min'] for g in gears for v in g['variants'])
esc = ck['escapement']
min_lock = min(min(r['lock']) for r in esc)
cl = ck['click']
maxs = max(l[2] for l in pw['loads'])
err = rg['estimated_error_s_per_day']
checks = [
    'Hands: the seconds hand turns once a minute, the minute hand once an hour, the hour hand once in 12 hours; the escape wheel '
    'ticks twice a second.',
    'Pendulum: 1.000 s with the bob centre 247.3 mm below the pivot. Worked out again from the bob as drawn (%d g of BBs, '
    '%d g in all), it would %s about %d s a day before regulating: less than half a turn of the nut.' % (
        rg['bob_bb_g'], rg['pendulum_g'], 'gain' if err > 0 else 'lose', abs(err)),
    'Six gear pairs, each turned through 1.5 teeth as designed and with parts 0.1 mm over or under size and centres 0.2 mm '
    'closer or further apart: none jams, and the tightest still has %.1f degrees of play.' % worst_play,
    'Escapement in %d print-error cases (rounded corners, oversize, undersize, arbors off): all run from a 3.4 degree swing up '
    'to 9, lock by at least %.2f degrees and never recoil. The anchor\'s arms clear the wheel by 3.5 mm.' % (len(esc), min_lock),
    'Click: the drive pulls it deeper into the ratchet, so it cannot slip out; winding lifts it %.1f degrees with %.1f mm to spare '
    'at the spring post; its spring sees %d MPa in PETG.' % (cl['lift_deg'], cl['post_gap'], round(cl['stress_petg'])),
    'In 3D, every part against every other: wheels swept through whole turns, pendulum and anchor through 10 degrees each way, '
    'the click lifted, the weight from the top stop to the floor, the line, the key and a screwdriver to the wall screws. '
    'Nothing collides, and every moving part keeps at least 0.3 mm clear.',
    'Run time: one layer of %d turns on the drum is %d hours; hung with the dial centre at 1.6 m the weight has room for %d.' % (
        pw['drum_turns'], round(pw['run_hours']), int(pw['run_hours_by_centre_height']['1.6'])),
    'Loads with a 2 kg weight: the hardest-worked teeth see %.0f MPa (PLA is good for about 15 for years); the pendulum puts '
    'about 6 N on its back bearing.' % maxs,
    'Printing: all %d parts are single closed solids, fit a 256 mm bed and need no supports.' % len(ck['print']),
]
fill = {
    'RUN_H': str(round(pw['run_hours'])), 'PLATES': str(len(plates)),
    'PRINT_H': '%.0f' % (sum(p['seconds'] for p in plates)/3600), 'GRAMS': '%.0f' % sum(p['grams'] for p in plates),
    'N_CHECKS': str(n_ok) if n_ok else 'All', 'BOB_G': str(rg['bob_bb_g']), 'LINE_M': '%.2f' % pw['line_cut_m'],
    'BOTTOM_M': '%.2f' % pw['weight_bottom_below_centre_m'], 'PER_TURN': '%d' % round(rg['s_per_day_per_turn']),
    'PER_MARK': '%d' % round(rg['s_per_day_per_mark']),
    'RODS': ', '.join('%d' % v for v in rods.values()) + ' mm',
    'PLATES_JSON': json.dumps([dict(id=p['id'], title=p['title'], material=p['material'], seconds=p['seconds'], grams=p['grams'])
                               for p in plates]),
    'CHECKS_JSON': json.dumps(checks),
}
for k in 'AEFTCG':
    fill['ROD_' + k] = str(rods[k])
html = open(os.path.join(HERE, 'page_template.html')).read()
for k, v in fill.items():
    html = html.replace('{{%s}}' % k, v)
left = re.findall(r'\{\{\w+\}\}', html)
assert not left, left
os.makedirs(os.path.join(ROOT, 'page'), exist_ok=True)
open(os.path.join(ROOT, 'page', 'index.html'), 'w').write(html)
print('wrote page/index.html', len(html), 'bytes;', fill['N_CHECKS'], 'checks;', fill['PRINT_H'], 'h;', fill['GRAMS'], 'g')
