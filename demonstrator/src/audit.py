"""Connection audit for the Calibre 01 Demonstrator. Every check prints PASS or FAIL with its numbers."""
import contextlib, io, math, os, runpy
from functools import reduce
import numpy as np
import manifold3d as mf
from shapely.geometry import Point, Polygon
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, 'build.py'))
P, LAY, Z = g['parts'], g['LAY'], g['Z']
TOP, BZ0, W0, W1 = g['TOP'], g['BRIDGE_Z'], g['W0'], g['W1']
B, PV, E, bz = g['B'], g['PV'], g['E'], g['bz']
rows, fails = [], 0


def rec(section, name, ok, detail):
    global fails
    fails += 0 if ok else 1
    rows.append((section, name, ok, detail))


def section_of(z, m):
    polys = [Polygon(c) for c in m.slice(z).to_polygons() if len(c) >= 3]
    polys = [p.buffer(0) for p in polys if p.area > 1e-6]
    return reduce(lambda a, b: a.symmetric_difference(b), polys) if polys else Polygon()


def cyl_at(xy, z0, z1, r=1.5):
    return mf.Manifold.cylinder(z1 - z0, r, r, 32).translate([xy[0], xy[1], z0])


def mg(a, b, lim=5.0):
    return P[a]['mesh'].min_gap(P[b]['mesh'], lim)


# ---------------- A. every printed part is one solid piece
for n, p in P.items():
    if p.get('hardware'):
        continue
    k = len(p['mesh'].decompose())
    rec('A. Solid pieces', n, k == 1, '%d bod%s' % (k, 'y' if k == 1 else 'ies'))

# ---------------- B. fixings
plate = P['main_plate']['mesh']
for name, (shape, feet, arbs) in g['bridges'].items():
    for f in feet:
        inside = shape.contains(Point(*f))
        margin = shape.exterior.distance(Point(*f)) if inside else -Point(*f).distance(shape)
        post = section_of(BZ0 - 0.5, plate)
        on_post = post.contains(Point(f[0] + 3.5, f[1]))
        rec('B. Fixings', '%s screw at (%.0f, %.0f)' % (name, *f), inside and margin >= g['M3_HEAD']/2 + 0.8 and on_post,
            'hole %.1f mm inside the bridge edge; post under it: %s' % (margin, on_post))
    for a in arbs:
        mrg = shape.exterior.distance(Point(*LAY[a])) if shape.contains(Point(*LAY[a])) else -1
        rec('B. Fixings', '%s bearing wall over %s arbor' % (name, a), mrg >= g['BEARING_D']/2 + 1.2, 'arbor %.1f mm from the bridge edge' % mrg)
pc_post = section_of(Z['pcock'][0] - 0.5, plate)
pc_shape = g['pcock_shape']
for f in g['pc_feet']:
    m_ = pc_shape.exterior.distance(Point(*f)) if pc_shape.contains(Point(*f)) else -1
    rec('B. Fixings', 'pallet cock screw at (%.0f, %.0f)' % tuple(f), m_ >= g['M3_HEAD']/2 + 0.5 and pc_post.contains(Point(f[0] + 3.5, f[1])),
        'hole %.1f mm inside the cock edge; post under it: %s' % (m_, pc_post.contains(Point(f[0] + 3.5, f[1]))))
mrg = pc_shape.exterior.distance(Point(*PV))
rec('B. Fixings', 'pallet cock bearing wall', mrg >= g['BEARING_D']/2 + 1.2, 'arbor %.1f mm from the cock edge' % mrg)

bb = g['bridges']['barrel_bridge'][0]
Q, STOP = g['Q'], g['STOP']
rec('B. Fixings', 'click pivot is over the barrel bridge', bb.contains(Point(*Q)) and bb.exterior.distance(Point(*Q)) >= 4.5,
    'pivot %.1f mm inside the bridge edge' % (bb.exterior.distance(Point(*Q)) if bb.contains(Point(*Q)) else -1))
br = P['barrel_bridge']['mesh']
boss = section_of(W0 - 0.3, br).contains(Point(Q[0] + 3.0, Q[1]))
post = section_of(W0 + 2.0, br).contains(Point(*STOP))
rec('B. Fixings', 'click boss and spring post are printed on the bridge', boss and post, 'boss: %s, post: %s' % (boss, post))
rest = P['click']['mesh'].min_gap(br, 2.0)
rec('B. Fixings', 'click sits on its boss', rest <= 0.05, 'gap %.2f mm' % rest)
pawl = g['pawl']
depth = g['STOP_R'] - Point(*STOP).distance(pawl)
rec('B. Fixings', 'click spring arm is pre-loaded against its post', 0.4 <= depth <= 1.0, 'arm bent %.2f mm by the post (designed %.1f)' % (depth, g['PRELOAD']))
tipgap = P['click']['mesh'].min_gap(P['ratchet_wheel']['mesh'], 3.0)
rec('B. Fixings', 'click tip reaches into the ratchet teeth', tipgap <= 0.35 and np.linalg.norm(g['Gt'] - bz) < g['RAT_I']['tip'] - 0.8,
    'gap %.2f mm, tip %.1f mm inside the tooth tips' % (tipgap, g['RAT_I']['tip'] - np.linalg.norm(g['Gt'] - bz)))
# direction: driving forward must lift the click; backwards must push it deeper
RW = affinity.translate(g['RAT_W'], *bz)
def click_torque(deg):
    r = affinity.rotate(RW, deg, origin=tuple(bz))
    ov = r.intersection(pawl)
    if ov.area < 1e-6:
        return 0.0, 0.0
    c = np.array(ov.centroid.coords[0])
    v = np.sign(deg)*np.array([-(c - bz)[1], (c - bz)[0]])
    return (c - Q)[0]*v[1] - (c - Q)[1]*v[0], ov.area
FWD = g['DIRS']['Bz']
tq_fwd = next((t for t in (click_torque(FWD*d) for d in np.arange(0.2, 8, 0.2)) if t[1] > 0), (0, 0))[0]
tq_back = next((t for t in (click_torque(-FWD*d) for d in np.arange(0.2, 8, 0.2)) if t[1] > 0), (0, 0))[0]
S = g['CLICK_S']
rec('B. Fixings', 'click lets the barrel turn forward (%s)' % ('anticlockwise' if FWD > 0 else 'clockwise'), np.sign(tq_fwd) == -S, 'tooth pushes the click %s' % ('out of the teeth' if np.sign(tq_fwd) == -S else 'deeper in'))
rec('B. Fixings', 'click stops the barrel turning backwards', np.sign(tq_back) == S, 'tooth pushes the click %s' % ('deeper in' if np.sign(tq_back) == S else 'out'))
tab = np.array(affinity.translate(Point(*g['HS_TAB']), *B).coords[0])
rec('B. Fixings', 'hairspring tab hole lines up with the stud', np.linalg.norm(tab - g['STUD_W']) < 0.01, 'offset %.3f mm' % np.linalg.norm(tab - g['STUD_W']))
rec('B. Fixings', 'hairspring tab touches the stud', mg('hairspring_1.0', 'balance_cock') <= 0.1, 'gap %.2f mm' % mg('hairspring_1.0', 'balance_cock'))
pin = P['impulse_pin']['mesh']
pg = pin.min_gap(P['pallet_fork']['mesh'], 3.0)
rec('B. Fixings', 'impulse pin hangs down into the fork notch', 0.1 <= pg <= 0.5 and Z['pin'][0] <= Z['fork'][0] - 1.0 and Z['pin'][1] >= Z['roller'][1] - 0.01,
    'side clearance %.2f mm; pin %.1f-%.1f spans the fork %.1f-%.1f' % (pg, Z['pin'][0], Z['pin'][1], Z['fork'][0], Z['fork'][1]))
pr = pin.min_gap(P['balance_roller']['mesh'], 1.0)
iv = (pin ^ P['balance_roller']['mesh']).volume()
rec('B. Fixings', 'impulse pin is a press fit in the roller', 0 < iv < 1.0 and pr <= 0.05, 'interference %.2f mm3 (hole 2.96 mm for a 3.00 mm pin)' % iv)
rec('B. Fixings', 'roller rides above the fork (balance can be lowered in after the fork)', Z['roller'][0] - Z['fork'][1] >= 0.6,
    'roller underside %.1f, fork top %.1f' % (Z['roller'][0], Z['fork'][1]))
# every screw: head seated, shank clear in the clamped part, thread engaged in the part below
printed = [n for n, p in P.items() if not p.get('hardware') and n not in ('fit_test', 'hairspring_0.85', 'hairspring_1.15')]
for n, p in P.items():
    if not n.startswith('screw_'):
        continue
    xy, seat, L = p['xy'], p['seat'], p['length']
    major = mf.Manifold.cylinder(L, 1.5, 1.5, 32).translate([xy[0], xy[1], seat - L])
    head = mf.Manifold.cylinder(1.0, g['HEAD_D']/2, g['HEAD_D']/2, 32).translate([xy[0], xy[1], seat - 0.6])
    seated = [m for m in printed if (head ^ P[m]['mesh']).volume() > 0.5]
    eng = {}
    for m in printed:
        ov = major ^ P[m]['mesh']
        if ov.volume() > 0.3:
            bb = ov.bounding_box()
            eng[m] = bb[5] - bb[2]           # length of thread cut into this part
    held = max(eng, key=eng.get) if eng else None
    tip = seat - L
    near = min((P[m]['mesh'].min_gap(cyl_at(xy, tip - 0.01, seat), 3.0), m) for m in P if P[m].get('moving') and m != held)
    ok = len(seated) == 1 and held is not None and eng[held] >= 2.0 and held not in seated and near[0] >= 0.5
    rec('B. Fixings', '%s (M3x%d)' % (n[6:].replace('_', ' '), L), ok,
        'head on %s, thread %.1f mm into %s, tip at Z %.1f, %s' % (
            seated[0] if seated else 'nothing', eng.get(held, 0), held, tip,
            'no moving part within 3 mm' if near[0] >= 3.0 else 'nearest moving part %s %.1f mm' % (near[1], near[0])))

# ---------------- C. arbor stacks: continuous from bearing to bearing
tops = dict(Bz=BZ0, C=BZ0, T=BZ0, F=BZ0, E=BZ0, B=BZ0, PV=Z['pcock'][0])
for a, top in tops.items():
    items = []
    for n, p in P.items():
        if p.get('arbor') == a and not p.get('hardware') and n not in ('hairspring_0.85', 'hairspring_1.15'):
            bbx = p['mesh'].bounding_box()
            if bbx[5] <= top + 0.01:
                items.append((Z['fork'][0] if n == 'pallet_fork' else bbx[2], bbx[5], n))
    items.sort()
    gaps = [items[i+1][0] - items[i][1] for i in range(len(items) - 1)]
    bottom, upper = items[0][0], top - items[-1][1]
    if a == 'Bz':        # barrel: its tube runs on up through a plain hole; the ratchet's boss is the upper stop
        bar = P['barrel']['mesh'].bounding_box()
        items = sorted([it for it in items if it[2] != 'barrel'] + [(bar[2], bar[2], 'barrel')])
        gaps = [items[i+1][0] - items[i][1] for i in range(len(items) - 1)]
        bottom, upper = items[0][0], P['ratchet_wheel']['mesh'].bounding_box()[2] - TOP
    ok = 0.1 <= bottom <= 0.5 and 0.1 <= upper <= 0.5 and all(abs(x) <= 0.05 for x in gaps)
    rec('C. Arbor stacks', a, ok, '%d pieces; end play %.1f below, %.1f above; largest inner gap %.2f mm' % (len(items), bottom, upper, max([abs(x) for x in gaps] + [0])))
kz = {n: P[n]['mesh'].bounding_box() for n in ('winding_collar', 'spacer_winding', 'crown_wheel_knob')}
ok = 0.1 <= BZ0 - kz['winding_collar'][5] <= 0.5 and 0.1 <= kz['spacer_winding'][2] - TOP <= 0.5 and abs(kz['crown_wheel_knob'][2] - kz['spacer_winding'][5]) < 0.05
rec('C. Arbor stacks', 'K (winding)', ok, 'collar %.1f below the bridge, washer %.1f above it, crown wheel on the washer' % (BZ0 - kz['winding_collar'][5], kz['spacer_winding'][2] - TOP))
# a moving part may press on a bearing only within its inner ring (NSK: shaft shoulder at most 3.7 mm across);
# anything wider can rub the shield, which is fixed to the outer ring
RC = g['BEARING_H'] - 2.5               # a 2.5 mm bearing sits this far inside its 2.6 mm pocket
faces = ([(a, LAY[a], -RC, +1, 'plate') for a in ['Bz', 'C', 'T', 'F', 'E', 'PV', 'B']] +
         [(a, LAY[a], BZ0 + RC, -1, 'bridge') for a in ['C', 'T', 'F', 'E', 'B']] +
         [('PV', PV, Z['pcock'][0] + RC, -1, 'pallet cock'), ('K', LAY['K'], BZ0 + RC, -1, 'lower'), ('K', LAY['K'], TOP - RC, +1, 'upper')])
ring = lambda xy, z0, z1, r0, r1: cyl_at(xy, min(z0, z1), max(z0, z1), r1) - cyl_at(xy, min(z0, z1) - 1, max(z0, z1) + 1, r0)
for a, xy, zf, d, where in faces:
    reach = zf + d*(g['ENDSHAKE'] + 2*RC + 0.05)       # every position the arbor can take in its end play
    mine = [n for n, p in P.items() if p.get('arbor') == a and p.get('moving') and not p.get('hardware')]
    near = [n for n in mine if (ring(xy, zf, reach, 1.5, g['BEARING_D']/2 + 0.3) ^ P[n]['mesh']).volume() > 1e-4]
    ok, det = len(near) == 1, ''
    if ok:
        bb = P[near[0]]['mesh'].bounding_box()
        zc = bb[2] if d > 0 else bb[5]                  # the end that meets the bearing
        wide = (ring(xy, zc, zc + d*0.05, 1.85, 3.3) ^ P[near[0]]['mesh']).volume()   # contact face wider than 3.7 mm
        shield = (ring(xy, zc, zc + d*0.15, 2.0, 3.3) ^ P[near[0]]['mesh']).volume()  # anything within 0.15 mm of the shield
        ok = wide < 1e-4 and shield < 1e-4
        det = '%s: face within 3.7 mm%s, shield side %s' % (near[0], '' if wide < 1e-4 else ' NO', 'clear by 0.15 mm' if shield < 1e-4 else 'TOO CLOSE')
    else:
        det = 'parts within reach of the face: %s' % (', '.join(near) or 'none')
    rec('C. Arbor stacks', '%s %s bearing: only its inner ring is touched' % (a, where), ok, det)
rods = {n[4:]: p['mesh'].bounding_box() for n, p in P.items() if n.startswith('rod_')}
for a, (n, zt) in {'Bz': ('barrel_cap', W1 + 2.0), 'C': ('centre_hand', g['HANDS']['centre'][1]), 'F': ('seconds_hand', g['HANDS']['seconds'][1]), 'K': ('crown_wheel_knob', W1 + 15.5)}.items():
    rec('C. Arbor stacks', 'rod %s reaches the %s' % (a, n.replace('_', ' ')), rods[a][5] >= zt - 0.05, 'rod top %.1f, part top %.1f' % (rods[a][5], zt))

# ---------------- D. meshing pairs
def overlap(z1, z2):
    return min(z1[1], z2[1]) - max(z1[0], z2[0])
MESH = [('barrel', 'centre_wheel', 'Bz', 'C', 60, 15, 1.5, (6.2, 10.2), Z['centre_p']),
        ('centre_wheel', 'third_wheel', 'C', 'T', 54, 12, 1.25, Z['centre_w'], Z['third_p']),
        ('third_wheel', 'fourth_wheel', 'T', 'F', 48, 12, 1.25, Z['third_w'], Z['fourth_p']),
        ('fourth_wheel', 'escape_wheel', 'F', 'E', 48, 12, 1.25, Z['fourth_w'], Z['escape_p']),
        ('ratchet_wheel', 'crown_wheel_knob', 'Bz', 'K', 48, 24, 1.25, (W0, W1), (W0, W1))]
for a, b, pa, pb, n1, n2, m, z1, z2 in MESH:
    cd = np.linalg.norm(LAY[pa] - LAY[pb]); err = cd - (n1 + n2)*m/2
    ov = overlap(z1, z2); gap = mg(a, b, 2.0); col = (P[a]['mesh'] ^ P[b]['mesh']).volume()
    rec('D. Meshing', '%s / %s' % (a, b), abs(err) < 0.01 and ov >= 2.5 and gap <= 0.15 and col < 0.05,
        'centre distance off by %.3f mm, tooth faces overlap %.1f mm, gap %.2f mm' % (err, ov, gap))
ov = overlap(Z['escape_w'], Z['stones'])
rec('D. Meshing', 'escape wheel / pallet stones', ov >= 2.5 and mg('escape_wheel', 'pallet_fork', 2.0) <= 0.15, 'faces overlap %.1f mm, gap %.2f mm' % (ov, mg('escape_wheel', 'pallet_fork', 2.0)))

# ---------------- E. sweeps of moving parts
static = [n for n, p in P.items() if not p.get('arbor') and n != 'fit_test']
def nearest(centre, z, exclude_arbor):
    best = (1e9, '')
    for n, p in P.items():
        if n == 'fit_test' or n.startswith('hairspring_0') or n.startswith('hairspring_1.1') or p.get('arbor') == exclude_arbor:
            continue
        bbx = p['mesh'].bounding_box()
        if not (bbx[2] <= z <= bbx[5]):
            continue
        sec = section_of(z, p['mesh'])
        if not sec.is_empty:
            d = Point(*centre).distance(sec)
            best = min(best, (d, n))
    return best
zc = sum(Z['balance'])/2
d, n = nearest(B, zc, 'B')
rec('E. Sweeps', 'balance rim, with timing screws backed out 2.5 mm (radius 42.5)', d > 42.5 + 0.5, 'nearest other part: %s at %.1f mm from the staff' % (n, d))
for zz in (Z['pin'][0] + 0.3, Z['fork'][0] + 0.9, Z['roller'][0] + 0.9):
    d, n = nearest(B, zz, 'B')
    ok = d > g['esc'].PIN_R + 1.5 + 0.5 or n == 'pallet_fork'
    rec('E. Sweeps', 'impulse pin circle at Z %.1f' % zz, ok, 'nearest: %s at %.1f mm' % (n, d))
for hand, arb, reach in (('seconds_hand', 'F', 33.6), ('centre_hand', 'C', 19.6)):
    d, n = nearest(LAY[arb], sum(g['HANDS'][hand.split('_')[0]])/2, arb)
    rec('E. Sweeps', '%s sweep (radius %.1f)' % (hand.replace('_', ' '), reach), d > reach + 0.5, 'nearest: %s at %.1f mm' % (n, d))
with contextlib.redirect_stdout(io.StringIO()) as buf:
    runpy.run_path(os.path.join(HERE, 'swing_check.py'))
txt = buf.getvalue()
okfork = 'overlap 0.000' in txt and txt.count('overlap 0.000') == 4
rec('E. Sweeps', 'pallet fork at both bankings', okfork, ' '.join(l.strip() for l in txt.splitlines() if 'gap' in l)[:160])

# ---------------- report
cur = None
for s, n, ok, det in rows:
    if s != cur:
        print('\n' + s); cur = s
    print('  %s  %-52s %s' % ('PASS' if ok else 'FAIL', n, det))
print('\n%d checks, %d failed' % (len(rows), fails))
import json
json.dump(dict(checks=len(rows), failed=fails, rows=[[s_, n_, bool(ok_), d_] for s_, n_, ok_, d_ in rows]), open(os.path.join(HERE, '..', 'audit.json'), 'w'))
