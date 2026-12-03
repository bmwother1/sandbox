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
# direction: driving (clockwise) must lift the click; backwards must push it deeper
RW = affinity.translate(g['RAT_W'], *bz)
def click_torque(deg):
    r = affinity.rotate(RW, deg, origin=tuple(bz))
    ov = r.intersection(pawl)
    if ov.area < 1e-6:
        return 0.0, 0.0
    c = np.array(ov.centroid.coords[0])
    v = np.sign(deg)*np.array([-(c - bz)[1], (c - bz)[0]])
    return (c - Q)[0]*v[1] - (c - Q)[1]*v[0], ov.area
tq_fwd = next((t for t in (click_torque(-d) for d in np.arange(0.2, 8, 0.2)) if t[1] > 0), (0, 0))[0]
tq_back = next((t for t in (click_torque(d) for d in np.arange(0.2, 8, 0.2)) if t[1] > 0), (0, 0))[0]
S = g['CLICK_S']
rec('B. Fixings', 'click lets the barrel turn forward (clockwise)', np.sign(tq_fwd) == -S, 'tooth pushes the click %s' % ('out of the teeth' if np.sign(tq_fwd) == -S else 'deeper in'))
rec('B. Fixings', 'click stops the barrel turning backwards', np.sign(tq_back) == S, 'tooth pushes the click %s' % ('deeper in' if np.sign(tq_back) == S else 'out'))
tab = np.array(affinity.translate(Point(*g['HS_TAB']), *B).coords[0])
rec('B. Fixings', 'hairspring tab hole lines up with the stud', np.linalg.norm(tab - g['STUD_W']) < 0.01, 'offset %.3f mm' % np.linalg.norm(tab - g['STUD_W']))
rec('B. Fixings', 'hairspring tab touches the stud', mg('hairspring_1.0', 'balance_cock') <= 0.1, 'gap %.2f mm' % mg('hairspring_1.0', 'balance_cock'))
pin = mf.Manifold.cylinder(6.0, 1.5, 1.5, 32).translate([g['pin_c'][0], g['pin_c'][1], Z['roller'][0]])
pg = pin.min_gap(P['pallet_fork']['mesh'], 3.0)
rec('B. Fixings', 'impulse pin sits in the fork notch', 0.1 <= pg <= 0.5 and Z['roller'][0] + 6 >= Z['fork'][1], 'side clearance %.2f mm; pin top %.1f vs fork top %.1f' % (pg, Z['roller'][0] + 6, Z['fork'][1]))
pr = pin.min_gap(P['balance_roller']['mesh'], 1.0)
iv = (pin ^ P['balance_roller']['mesh']).volume()
rec('B. Fixings', 'impulse pin is a press fit in the roller', 0 < iv < 1.0 and pr <= 0.05, 'interference %.2f mm3 (hole 2.96 mm for a 3.00 mm pin)' % iv)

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
    ok = 0.1 <= bottom <= 0.5 and 0.1 <= upper <= 0.5 and all(abs(x) <= 0.05 for x in gaps)
    rec('C. Arbor stacks', a, ok, '%d pieces; end play %.1f below, %.1f above; largest inner gap %.2f mm' % (len(items), bottom, upper, max([abs(x) for x in gaps] + [0])))
kz = {n: P[n]['mesh'].bounding_box() for n in ('winding_collar', 'spacer_winding', 'crown_wheel_knob')}
ok = 0.1 <= BZ0 - kz['winding_collar'][5] <= 0.5 and 0.1 <= kz['spacer_winding'][2] - TOP <= 0.5 and abs(kz['crown_wheel_knob'][2] - kz['spacer_winding'][5]) < 0.05
rec('C. Arbor stacks', 'K (winding)', ok, 'collar %.1f below the bridge, washer %.1f above it, crown wheel on the washer' % (BZ0 - kz['winding_collar'][5], kz['spacer_winding'][2] - TOP))
rods = {n[4:]: p['mesh'].bounding_box() for n, p in P.items() if n.startswith('rod_')}
for a, (n, zt) in {'Bz': ('ratchet_wheel', W1), 'C': ('centre_hand', TOP + 1.8), 'F': ('seconds_hand', TOP + 1.8), 'K': ('crown_wheel_knob', W1 + 15.5)}.items():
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
rec('E. Sweeps', 'balance rim and timing-screw heads (radius 42.5)', d > 42.5 + 0.5, 'nearest other part: %s at %.1f mm from the staff' % (n, d))
for zz in (Z['roller'][0] + 1.0, Z['fork'][0] + 0.9, Z['roller'][0] + 5.5):
    d, n = nearest(B, zz, 'B')
    ok = d > g['esc'].PIN_R + 1.5 + 0.5 or n == 'pallet_fork'
    rec('E. Sweeps', 'impulse pin circle at Z %.1f' % zz, ok, 'nearest: %s at %.1f mm' % (n, d))
for hand, arb, reach in (('seconds_hand', 'F', 33.6), ('centre_hand', 'C', 19.6)):
    d, n = nearest(LAY[arb], TOP + 1.2, arb)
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
