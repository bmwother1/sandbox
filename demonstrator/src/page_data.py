"""Collect everything the demonstrator page needs into ../page_data.json."""
import contextlib, io, json, os, runpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, 'build.py'))
parts, LAY, Z, esc = g['parts'], g['LAY'], g['Z'], g['esc']
ARB = {'Bz': 'Barrel arbor', 'C': 'Centre arbor', 'T': 'Third arbor', 'F': 'Fourth arbor', 'E': 'Escape arbor',
       'PV': 'Pallet arbor', 'B': 'Balance staff', 'K': 'Winding arbor'}
PRINT = {
    'gear': ('0.12 mm layers, 3 walls, 40% infill', 'Flat, as exported'),
    'struct': ('0.20 mm layers, 3 walls, 15% gyroid infill', 'Flat, as exported'),
    'spring': ('PETG, 0.20 mm layers, 0.5 mm line width, 2 walls', 'Flat, as exported'),
    'small': ('0.12 mm layers, 100% infill', 'Upright, as exported'),
    'pawl': ('PETG, 0.12 mm layers, 100% infill (solid spring arm)', 'Flat, as exported'),
}
KIND = lambda n: ('spring' if 'hairspring' in n else 'pawl' if n == 'click' else 'small' if n.startswith('spacer') or n == 'winding_collar' else
                  'struct' if n in ('main_plate', 'barrel_bridge', 'train_bridge', 'escape_bridge', 'balance_cock', 'pallet_cock', 'fit_test') else 'gear')
TITLE = {
    'main_plate': 'Main plate', 'barrel': 'Barrel', 'centre_wheel': 'Centre wheel and pinion', 'third_wheel': 'Third wheel and pinion',
    'fourth_wheel': 'Fourth wheel and pinion', 'escape_wheel': 'Escape wheel and pinion', 'pallet_fork': 'Pallet fork',
    'balance_roller': 'Roller (impulse pin carrier)', 'balance_wheel': 'Balance wheel', 'hairspring_1.0': 'Hairspring, 1.0 mm',
    'hairspring_0.85': 'Hairspring, 0.85 mm (slower)', 'hairspring_1.15': 'Hairspring, 1.15 mm (faster)', 'ratchet_wheel': 'Ratchet wheel',
    'crown_wheel_knob': 'Crown wheel and winding knob', 'click': 'Click with spring arm', 'winding_collar': 'Winding collar', 'spacer_winding': 'Winding washer', 'seconds_hand': 'Seconds hand',
    'centre_hand': 'Centre hand', 'balance_cock': 'Balance cock', 'barrel_bridge': 'Barrel bridge', 'train_bridge': 'Train bridge',
    'escape_bridge': 'Escape bridge', 'pallet_cock': 'Pallet cock', 'fit_test': 'Fit test'}
out_parts, stacks = [], {}
for n, p in parts.items():
    if p.get('hardware'):
        continue
    bb = p['mesh'].bounding_box()
    kind = KIND(n)
    rec = dict(name=n, title=TITLE.get(n, n.replace('_', ' ')), material=p['material'], arbor=p['arbor'],
               z0=round(bb[2], 2), z1=round(bb[5], 2), cx=round((bb[0] + bb[3])/2, 2), cy=round((bb[1] + bb[4])/2, 2),
               settings=PRINT[kind][0], kind=kind, note=p['note'],
               volume_cm3=round(p['mesh'].volume()/1000, 1), in_assembly=n not in ('fit_test', 'hairspring_0.85', 'hairspring_1.15'))
    ext = sorted([bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]], reverse=True)
    rec['size'] = '%.0f × %.0f × %.1f mm' % tuple(ext) if ext[2] < 10 else '%.0f × %.0f × %.0f mm' % tuple(ext)
    out_parts.append(rec)
    if p['arbor'] and n not in ('hairspring_0.85', 'hairspring_1.15'):
        stacks.setdefault(p['arbor'], []).append((round(bb[2], 1), round(bb[5], 1), TITLE.get(n, n.replace('_', ' ').replace('spacer ', 'Spacer ')), n))
for a in stacks:
    stacks[a] = sorted(stacks[a])
data = dict(parts=out_parts, layout={k: [round(float(v[0]), 2), round(float(v[1]), 2)] for k, v in LAY.items()},
            stacks={ARB[a]: [dict(z0=s[0], z1=s[1], title=s[2], name=s[3]) for s in v] for a, v in stacks.items()},
            rods={ARB[k]: v for k, v in json.load(open(os.path.join(HERE, '..', 'parts.json')))['rods'].items()},
            esc=dict(half_lift=esc.HALF_LIFT, run=esc.RUN, sign=g['SIGN'], w_pose=g['W_POSE'], lever=esc.LEVER, pin_r=esc.PIN_R),
            bank=[[round(float(p[0]), 2), round(float(p[1]), 2)] for p in g['bank_world']],
            freq={'0.85': round(g['hairspring_freq'](0.85, g['HS_TURNS'], g['I_BAL']), 2), '1.0': round(g['hairspring_freq'](1.0, g['HS_TURNS'], g['I_BAL']), 2),
                  '1.15': round(g['hairspring_freq'](1.15, g['HS_TURNS'], g['I_BAL']), 2)},
            hs_turns=round(g['HS_TURNS'], 1), posts=len(g['posts']), pc_feet=len(g['pc_feet']), top=g['TOP'], bridge_z=g['BRIDGE_Z'])
PP = os.path.join(HERE, '..', 'plates.json')  # from print_plan.py
if os.path.exists(PP):
    data['plates'] = json.load(open(PP))
json.dump(data, open(os.path.join(HERE, '..', 'page_data.json'), 'w'), indent=1)
for a, v in data['stacks'].items():
    print(a, '|', ' → '.join('%s (%.1f–%.1f)' % (s['title'], s['z0'], s['z1']) for s in v))
print('rods', data['rods'])
