"""Geometry for the explainer page, taken from the real parts: plan-view outlines sliced from every part, the
escapement cycle from deep_check.py, and each arbor's side profile. Writes ../explainer/explainer_data.json.
Run after deep_check.py and page_data.py."""
import contextlib, io, json, math, os, runpy
from functools import reduce
import numpy as np
from shapely.geometry import Polygon, Point
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, 'build.py'))
P, LAY, Z, esc = g['parts'], g['LAY'], g['Z'], g['esc']
TOP, BZ0, W0, W1, HANDS = g['TOP'], g['BRIDGE_Z'], g['W0'], g['W1'], g['HANDS']
dc = json.load(open(os.path.join(ROOT, 'deep_check.json')))
pdata = json.load(open(os.path.join(ROOT, 'page_data.json')))


def section(mesh, z):
    polys = [Polygon(c).buffer(0) for c in mesh.slice(z).to_polygons() if len(c) >= 3]
    polys = [p for p in polys if p.area > 1e-4]
    return reduce(lambda a, b: a.symmetric_difference(b), polys) if polys else Polygon()


def path(geom, tol=0.03):
    """SVG path (even-odd) in model millimetres; y is flipped by the page."""
    geom = geom.simplify(tol, preserve_topology=True)
    out = []
    for p in getattr(geom, 'geoms', [geom]):
        if p.is_empty:
            continue
        for ring in [p.exterior] + list(p.interiors):
            c = np.asarray(ring.coords)[:-1]
            out.append('M' + 'L'.join('%.2f %.2f' % (x, y) for x, y in c) + 'Z')
    return ''.join(out)


# ------------------------------------------------------------------ plan view (seen from above)
SL = [  # (part, z of the slice, layer, arbor the outline turns about)
    ('main_plate', -3.0, 'plate', None),
    ('barrel', sum(Z['barrel'])/2, 'wheel', 'Bz'), ('centre_wheel', sum(Z['centre_p'])/2, 'pinion', 'C'),
    ('third_wheel', sum(Z['third_w'])/2, 'wheel', 'T'), ('fourth_wheel', sum(Z['fourth_p'])/2, 'pinion', 'F'),
    ('centre_wheel', sum(Z['centre_w'])/2, 'wheel', 'C'), ('third_wheel', sum(Z['third_p'])/2, 'pinion', 'T'),
    ('fourth_wheel', sum(Z['fourth_w'])/2, 'wheel', 'F'), ('escape_wheel', sum(Z['escape_p'])/2, 'pinion', 'E'),
    ('escape_wheel', sum(Z['escape_w'])/2, 'wheel', 'E'), ('pallet_fork', 25.1, 'fork', 'PV'),
    ('balance_roller', sum(Z['roller'])/2, 'roller', 'B'), ('balance_wheel', sum(Z['balance'])/2, 'balance', 'B'),
    ('hairspring_1.0', sum(Z['hspring'])/2, 'spring', None),
    ('train_bridge', BZ0 + 3, 'bridge', None), ('barrel_bridge', BZ0 + 3, 'bridge', None), ('escape_bridge', BZ0 + 3, 'bridge', None),
    ('balance_cock', BZ0 + 3, 'bridge', None), ('pallet_cock', sum(Z['pcock'])/2, 'bridge', None),
    ('ratchet_wheel', W0 + 2, 'wheel', 'Bz'), ('crown_wheel_knob', W0 + 2, 'wheel', 'K'), ('click', W0 + 1.7, 'click', None),
    ('crown_wheel_knob', W1 + 13, 'knob', 'K'),
    ('centre_hand', sum(HANDS['centre'])/2, 'hand', 'C'), ('seconds_hand', sum(HANDS['seconds'])/2, 'hand', 'F'),
]
plan = []
for name, z, layer, arb in SL:
    sec = section(P[name]['mesh'], z)
    assert not sec.is_empty, (name, z)
    plan.append(dict(part=name, layer=layer, arbor=arb, z=round(z, 2), d=path(sec, 0.06 if layer in ('plate', 'bridge') else 0.03)))
pin_c = np.array(P['impulse_pin']['mesh'].bounding_box()).reshape(2, 3).mean(axis=0)[:2]
kin = {k['arbor']: k for k in dc['kinematics']['arbors']}
arbors = {a: dict(x=round(float(LAY[a][0]), 2), y=round(float(LAY[a][1]), 2),
                  dir=(-1 if kin[a]['dir'] == 'clockwise' else 1) if a in kin else 0,
                  period=kin[a]['period_s'] if a in kin else None) for a in ['Bz', 'C', 'T', 'F', 'E', 'PV', 'B', 'K']}
TEETH = dict(barrel=60, centre_wheel=54, centre_pinion=15, third_wheel=48, third_pinion=12, fourth_wheel=48, fourth_pinion=12,
             escape_wheel=15, escape_pinion=12, ratchet=48, crown=24)

# ------------------------------------------------------------------ escapement cycle (local frame, from deep_check)
eg = dc['esc_geom']
Pl, Bl = np.array(eg['P']), np.array(eg['B'])
LEVER, PIN_R = esc.LEVER, esc.PIN_R
centred = lambda th: -math.degrees(math.atan2(PIN_R*math.sin(math.radians(th)), LEVER - PIN_R*math.cos(math.radians(th))))


def th_for(alpha):
    lo, hi = -89.0, 89.0                    # centred() falls as th rises
    for _ in range(60):
        mid = (lo + hi)/2
        lo, hi = (mid, hi) if centred(mid) > alpha else (lo, mid)
    return (lo + hi)/2


th_e = next(t/100 for t in range(9000) if abs(centred(t/100)) >= eg['bank'])
loc = lambda coords: Polygon(coords)
halves = []
tr = dc['esc_trace']                         # [half, alpha, w] for halves 1 and 2 (every other step)
for h in (1, 2):
    t = [x for x in tr if x[0] == h]
    w0 = t[0][2]
    ui = next(i for i, x in enumerate(t) if x[2] > w0 + 0.02)
    jumps = [(t[i][2] - t[i - 1][2], i) for i in range(ui + 1, len(t))]
    di = max(jumps)[1]
    frames = [[round(a, 3), round(w - w0, 3)] for _, a, w in t]
    halves.append(dict(frames=frames, w0=round(w0, 3), start=t[0][1], unlock=round(t[ui][1], 3), drop=round(t[di][1], 3), w_end=round(t[-1][2] - w0, 3),
                       recoil=round(w0 - min(x[2] for x in t[:ui + 1]), 3)))

# balance and roller outlines in the escapement's local frame (inverse of build.esc_local_to_world)
def to_local(geom):
    geom = affinity.translate(geom, -g['E'][0], -g['E'][1])
    geom = affinity.rotate(geom, -g['ESC_ANG'], origin=(0, 0), use_radians=True)
    return affinity.scale(geom, xfact=-1, yfact=1, origin=(0, 0)) if g['MIR'] < 0 else geom


chk = to_local(Point(*LAY['B']))
# the printed escape wheel and fork (with stones), brought into the local frame at w = 0 and alpha = 0
loc_wheel = affinity.rotate(to_local(section(P['escape_wheel']['mesh'], sum(Z['escape_w'])/2)), -g['W_POSE'], origin=(0, 0))
loc_fork = to_local(section(P['pallet_fork']['mesh'], 25.1))
assert loc_fork.symmetric_difference(Polygon(eg['fork'])).area < 0.25*Polygon(eg['fork']).area
assert abs(chk.x - Bl[0]) < 1e-3 and abs(chk.y - Bl[1]) < 1e-3, (chk, Bl)
loc_bal = to_local(section(P['balance_wheel']['mesh'], sum(Z['balance'])/2))
loc_rol = to_local(section(P['balance_roller']['mesh'], sum(Z['roller'])/2))
loc_pin = to_local(Point(*pin_c))
pin_th = math.degrees(math.atan2(loc_pin.x - Bl[0], -(loc_pin.y - Bl[1])))     # balance angle of the pin in the assembly
escape = dict(wheel=path(loc_wheel), wheel_outline=path(Polygon(eg['wheel'])), w_pose=round(-g['W_POSE'], 3), bank_pin_r=1.6,
              stones=path(affinity.rotate(to_local(section(P['pallet_fork']['mesh'], sum(Z['escape_w'])/2)), 0, origin=(0, 0))), entry=path(Polygon(eg['entry'])), exit=path(Polygon(eg['exit'])), fork=path(loc_fork),
              balance=path(affinity.rotate(loc_bal, -pin_th, origin=tuple(Bl))), roller=path(affinity.rotate(loc_rol, -pin_th, origin=tuple(Bl))),
              P=[round(float(x), 3) for x in Pl], B=[round(float(x), 3) for x in Bl], pin_r=PIN_R, pin_rad=eg['pin_rad'], R=esc.R,
              bank=eg['bank'], half_lift=esc.HALF_LIFT, lock=esc.LOCK, run=esc.RUN, impulse=esc.IMPULSE_WHEEL, th_e=th_e, lever=LEVER,
              bank_pts=eg['bank_pts'], mir=eg['mir'], sign=eg['sign'], halves=halves, esc_angle=math.degrees(g['ESC_ANG']))
# results of the print-error runs, for the table on the page
escape['variants'] = [dict(variant=v['variant'], ok=v['ok'], lock=min(b['lock_deg'] for b in v['beats']) if v['ok'] else None,
                           land=min(b['lock_at_landing_deg'] for b in v['beats']) if v['ok'] else None,
                           drop=max(b['drop_deg'] for b in v['beats']) if v['ok'] else None,
                           impulse=min(b['impulse_wheel_deg'] for b in v['beats']) if v['ok'] else None,
                           passing=min(b['closest_pass_mm'] for b in v['beats']) if v['ok'] else None) for v in dc['escapement']]

# ------------------------------------------------------------------ side views: every arbor's parts as solids of revolution
def profile(mesh, c, dz=0.4):
    """Same as deep_check.profile, for the parts it leaves out (fork, its spacers, hairspring): (z0, z1, r_in, r_out)."""
    v = mesh.to_mesh().vert_properties[:, :3]
    zs = sorted(set(np.round(v[:, 2], 3)))
    cuts = []
    for z0, z1 in zip(zs[:-1], zs[1:]):
        k = max(1, int(math.ceil((z1 - z0)/dz)))
        cuts += [(z0 + (z1 - z0)*i/k, z0 + (z1 - z0)*(i + 1)/k) for i in range(k)]
    slabs, cp = [], Point(*c)
    for z0, z1 in cuts:
        ro, ri = 0, 1e9
        for zz in (z0 + 0.002, z1 - 0.002):
            sec = section(mesh, zz)
            if sec.is_empty:
                continue
            pts = np.vstack([np.asarray(r.coords) for q in getattr(sec, 'geoms', [sec]) for r in [q.exterior]])
            ro = max(ro, float(np.max(np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1]))))
            filled = reduce(lambda x, y: x.union(y), [Polygon(q.exterior) for q in getattr(sec, 'geoms', [sec])])
            ri = min(ri, 0.0 if filled.contains(cp) else filled.distance(cp))
        if ro > 0:
            slabs.append((z0, z1, ri, ro))
    merged = []
    for s_ in slabs:
        if merged and abs(merged[-1][2] - s_[2]) < 0.05 and abs(merged[-1][3] - s_[3]) < 0.05 and abs(merged[-1][1] - s_[0]) < 1e-6:
            merged[-1] = (merged[-1][0], s_[1], min(merged[-1][2], s_[2]), max(merged[-1][3], s_[3]))
        else:
            merged.append(s_)
    return merged


RC = g['BEARING_H'] - 2.5
side = {}
for a in ['Bz', 'C', 'T', 'F', 'E', 'PV', 'B', 'K']:
    items = []
    for n, p in P.items():
        if p.get('arbor') != a or p.get('hardware') or n in ('hairspring_0.85', 'hairspring_1.15'):
            continue
        prof = dc['profiles'].get(n) or profile(p['mesh'], LAY[a])
        items.append(dict(part=n, prof=[[round(float(v), 2) for v in s] for s in prof], kind='spring' if n.startswith('hairspring') else 'part'))
    rod = P['rod_' + a]['mesh'].bounding_box()
    bear = ([[-g['BEARING_H'] + 0.0, -RC]] if a != 'K' else []) + \
           ([[BZ0 + RC, BZ0 + g['BEARING_H']]] if a in ('C', 'T', 'F', 'E', 'B', 'K') else []) + \
           ([[Z['pcock'][0] + RC, Z['pcock'][0] + g['BEARING_H']]] if a == 'PV' else []) + \
           ([[TOP - g['BEARING_H'], TOP - RC]] if a == 'K' else [])
    side[a] = dict(items=items, rod=[round(rod[2], 2), round(rod[5], 2)], bearings=[[round(x, 2) for x in b] for b in bear])

titles = {p['name']: p['title'] for p in pdata['parts']}
notes = {p['name']: p['note'] for p in pdata['parts']}
out = dict(plan=plan, arbors=arbors, teeth=TEETH, escape=escape, side=side, titles=titles, notes=notes,
           levels=dict(plate=[-g['PLATE_T'], 0], bridge=[BZ0, TOP], pcock=list(Z['pcock']), winding=[W0, W1], hands=HANDS, top=TOP, pin=list(Z['pin'])),
           plate_r=g['PLATE_R'], bearing=dict(d=6.0, h=2.5, bore=3.0), pin=[round(float(pin_c[0]), 2), round(float(pin_c[1]), 2)],
           click_pivot=[round(float(x), 2) for x in g['Q']],
           kinematics=dc['kinematics'], pin_check=dc['pin'], hairspring=dict(turns=dc['hairspring']['turns'], pitch=dc['hairspring']['pitch'], k=dc['hairspring']['k'], rows=dc['hairspring']['rows']),
           parts=[{k: q.get(k) for k in ('name', 'title', 'note', 'material', 'size', 'settings', 'kind')} for q in pdata['parts']],
           torque=dc['torque'], meshes=dc['meshes'], clearances=dc['clearances'][:12], fails=dc['fails'], warns=dc['warns'],
           audit=json.load(open(os.path.join(ROOT, 'audit.json'))), freq=pdata['freq'], rods=pdata['rods'], fit=pdata['fit'])
os.makedirs(os.path.join(ROOT, 'explainer'), exist_ok=True)
js = json.dumps(out, separators=(',', ':'), default=lambda o: o.item() if hasattr(o, 'item') else str(o))
open(os.path.join(ROOT, 'explainer', 'explainer_data.json'), 'w').write(js)
print('explainer_data.json %.0f KB; %d plan outlines, escapement halves %s' % (len(js)/1e3, len(plan), [len(h['frames']) for h in halves]))
