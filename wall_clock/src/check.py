"""Checks for the wall clock. Run after build.py:  python3 check.py [--esc]  -> ../check.json and a printed report.

1. what the hands do: ratios, directions, beat, pendulum period, regulation
2. every gear pair driven through 1.5 teeth, as designed and with print and placement errors
3. escapement with print errors (esc_sim variants; --esc re-runs them, ~20 min)
4. click and ratchet: holds under drive, lifts for winding, spring stress
5. 3D: no two parts touch, with turning parts as their full swept envelopes and the pendulum, anchor, click,
   weight, line, key and screwdriver swept through their travel
6. power, run time, loads and tooth stresses
7. printability: one closed body per part, fits the bed; hardware list
"""
import json, math, os, sys
import numpy as np
import trimesh
import manifold3d as mf
from shapely.geometry import Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity

import build as B
import escapement as esc
import esc_sim
import pendulum as pend

R = {}
FAIL = []


def ok(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        FAIL.append(msg)
    return bool(cond)


# ---------------------------------------------------------------- 1 kinematics
print('1. What the hands do')
tr = B.TRAIN
g_per_h = 1/tr['great_to_centre']                                  # great wheel turns per hour
f_rpm = tr['centre_to_third']*tr['third_to_fourth']/60             # fourth wheel (seconds hand) turns per minute
e_rps = f_rpm*tr['fourth_to_escape']/60
ticks = e_rps*esc.N*2
hour_ratio = tr['cannon_to_minute']*tr['minute_to_hour']
T_design, M_pend, L_eq, m_bob = pend.period(B.H_BOB)
ok(abs(f_rpm - 1) < 1e-9, 'seconds hand turns once a minute (%.4f turns a minute)' % f_rpm)
ok(True, 'minute hand turns once an hour (it is on the centre arbor)')
ok(abs(hour_ratio - 12) < 1e-9, 'hour hand turns once in 12 hours (motion works %g : 1)' % hour_ratio)
ok(abs(ticks - 2.0) < 1e-9, 'escape wheel turns once in %.0f s: %g ticks a second' % (1/e_rps, ticks))
ok(abs(T_design - 1.0) < 1e-4, 'pendulum swings there and back in %.4f s (bob centre %.1f mm below the pivot)' % (T_design, B.H_BOB))
# directions seen from the front: each external mesh reverses; the weight hangs on the left of the drum
sgn = {'G': +1}
sgn['C'] = -sgn['G']; sgn['T'] = -sgn['C']; sgn['F'] = -sgn['T']; sgn['E'] = -sgn['F']
torque_dir = np.sign(-(B.CORD_X - B.G[0])*1.0)        # line on the left pulled down -> anticlockwise
ok(torque_dir == sgn['G'] and sgn['C'] < 0 and sgn['F'] < 0 and sgn['E'] > 0,
   'weight turns the drum anticlockwise: minute and seconds hands turn clockwise, escape wheel anticlockwise as drawn')
ok(-sgn['C'] * 1 > 0, 'hour hand: cannon (clockwise) -> minute wheel (anticlockwise) -> hour wheel clockwise')
R['kinematics'] = dict(seconds_rpm=f_rpm, hour_ratio=hour_ratio, ticks_per_s=ticks, great_wheel_hours_per_turn=1/g_per_h,
                       pendulum_period=T_design, bob_centre_below_pivot=B.H_BOB)

# the bob as actually drawn: BB cavity = inner disc minus the central ridge and the four screw bosses
ri = B.BOB_R - B.BOB_WALL
cav2d = Point(0, 0).buffer(ri, 256).difference(box(-4.8, -B.BOB_R, 4.8, B.BOB_R)).difference(
    unary_union([Point(*s).buffer(4.2, 64) for s in B.BOB_SCREWS]))
t_in = B.BOB_T - 2*B.BOB_WALL
g_ = np.arange(-ri, ri, 0.5) + 0.25
X, Y = np.meshgrid(g_, g_)
import shapely
inside = shapely.contains_xy(cav2d, X, Y)
area = inside.sum()*0.25
m_fill = area*t_in*pend.BB_BULK
k2_fill = ((X[inside]**2 + Y[inside]**2).mean())
shell_vol = (B.parts['bob_front']['mesh'].volume() + B.parts['bob_back']['mesh'].volume())
m_shell = shell_vol*pend.PLA*0.85
k2_shell = B.BOB_R**2/2*1.15


def period_real(h):
    mb = m_fill + m_shell
    kb2 = (m_shell*k2_shell + m_fill*k2_fill)/mb
    mr = pend.ROD_DENS*pend.ROD_LEN
    yr = pend.ROD_TOP + pend.ROD_LEN/2
    hub_m = B.parts['pendulum_hub']['mesh'].volume()*pend.PLA*0.6
    nut = B.parts['regulating_nut']['mesh'].volume()*pend.PLA*0.6 + 0.0035      # printed knob (60 % infill) + M5 nut
    y_lo, y_hi = h + B.BOB_R + 4.2, h - B.BOB_R - 4.2                         # regulating nut below, lock nut above
    I = hub_m*pend.HUB_Y**2 + mr*(pend.ROD_LEN**2/12 + yr**2) + mb*(h**2 + kb2) + nut*(y_lo**2 + y_hi**2)
    M = hub_m + mr + mb + 2*nut
    cm = (hub_m*pend.HUB_Y + mr*yr + mb*h + nut*(y_lo + y_hi))/M
    return 2*math.pi*math.sqrt(I/(M*cm)/1000/pend.G), M, mb


T_real, M_real, mb_real = period_real(B.H_BOB)
err_day = (T_real - 1.0)*86400                                        # + means the pendulum is slow
per_turn = (period_real(B.H_BOB + 0.8)[0] - T_real)*86400            # one turn of the nut moves the bob 0.8 mm
room_down = (B.NUT_LO_Y - 8.0) - B.ROD_Y1 - 2.0                      # thread left under the regulating nut (mm)
room_up = (B.A[1] - B.HUB['bot']) - (B.BOB_C[1] + B.BOB_R + 8.0) - 5.0   # room above the lock nut, below the hub
need = abs(err_day/per_turn)*0.8
print('  bob as drawn: %.0f g of BBs + %.0f g of plastic; whole pendulum %.0f g' % (m_fill*1000, m_shell*1000, M_real*1000))
print('  with the bob as drawn the clock would %s %.0f s a day before regulating (%.1f turns of the nut)' % (
    'lose' if err_day > 0 else 'gain', abs(err_day), abs(err_day/per_turn)))
print('  regulating nut: one turn (0.8 mm) = %.0f s a day; one of its 10 marks = %.0f s a day' % (per_turn, per_turn/10))
ok(need + 3 < min(room_down, room_up),
   'the nut can correct that with room to spare (%.0f mm of thread below the nut, %.0f mm above the bob; needs %.1f mm)' % (
       room_down, room_up, need))
R['regulation'] = dict(s_per_day_per_turn=round(per_turn, 1), s_per_day_per_mark=round(per_turn/10, 1),
                       estimated_error_s_per_day=round(-err_day), bob_bb_g=round(m_fill*1000), pendulum_g=round(M_real*1000))

# ---------------------------------------------------------------- 2 gear meshes
print('2. Gear meshes (driver turned through 1.5 teeth; with print and placement errors)')


from meshsim import mesh_run


PAIRS = [('great wheel 48 -> centre pinion 16', B.GW_W, B.CP_P, 48, 16, 1.5),
         ('centre wheel 64 -> third pinion 8', B.CW_W, B.TP_P, 64, 8, 1.25),
         ('third wheel 60 -> fourth pinion 8', B.TW_W, B.FP_P, 60, 8, 1.25),
         ('fourth wheel 48 -> escape pinion 24', B.FW_W, B.EP_P, 48, 24, 1.25),
         ('cannon 15 -> minute wheel 45', B.CN_W, B.MW_W, 15, 45, 1.25),
         ('minute pinion 12 -> hour wheel 48', B.MP_W, B.HW_W, 12, 48, 1.25)]
GEAR_VARIANTS = [('as designed', 0, 0), ('0.1 oversize', 0.1, 0), ('0.1 undersize', -0.1, 0), ('0.2 closer', 0, -0.2),
                 ('0.2 apart', 0, 0.2), ('0.1 over + 0.2 closer', 0.1, -0.2), ('0.1 under + 0.2 apart', -0.1, 0.2)]


def gear_job(args):
    pi, vi = args
    name, Wd, Pn, nw, npn, m = PAIRS[pi]
    vn, g, dc = GEAR_VARIANTS[vi]
    res = mesh_run(Wd, Pn, (nw + npn)*m/2, nw, npn, grow=g, dcd=dc)
    if isinstance(res, str):
        return dict(variant=vn, ok=False, why=res, pitch=round(360/npn, 2))
    lags = np.array([r[1] for r in res]); bl = np.array([r[2] for r in res])
    return dict(variant=vn, ok=True, backlash_min=round(float(bl.min()), 2), backlash_max=round(float(bl.max()), 2),
                error_range=round(float(lags.max() - lags.min()), 2), pitch=round(360/npn, 2))


from multiprocessing import Pool
jobs = [(i, j) for i in range(len(PAIRS)) for j in range(len(GEAR_VARIANTS))]
with Pool(4) as pool:
    flat = pool.map(gear_job, jobs)
R['gears'] = []
for i, (name, *_r) in enumerate(PAIRS):
    rows = flat[i*len(GEAR_VARIANTS):(i + 1)*len(GEAR_VARIANTS)]
    nw, npn, m = _r[2], _r[3], _r[4]
    R['gears'].append(dict(pair=name, centre_distance=(nw + npn)*m/2, variants=rows))
    good = all(r['ok'] and r['backlash_min'] > 0.05 and r['error_range'] < 0.35*r['pitch'] for r in rows)
    ok(good, '%-36s play %s deg; worst running error %.0f%% of a tooth%s' % (
        name, '/'.join(('%.1f' % r['backlash_min']) if r['ok'] else 'X' for r in rows),
        100*max((r['error_range']/r['pitch'] for r in rows if r['ok']), default=1),
        '' if good else '  ' + str([r for r in rows if not r['ok'] or r['backlash_min'] <= 0.05])))

# ---------------------------------------------------------------- 3 escapement
print('3. Escapement with print errors')
vfile = os.path.join(B.HERE, '..', 'esc_variants.json')
if '--esc' in sys.argv or not os.path.exists(vfile):
    json.dump(esc_sim.all_variants(), open(vfile, 'w'), indent=1)
res = json.load(open(vfile))
for r in res:
    good = r['runs_4_5'] and r['runs_3_4'] and r['max_swing'] >= 8 and min(r['lock']) >= 0.5 and r['recoil'] < 0.01
    ok(good, esc_sim.fmt(r))
R['escapement'] = res
wheel_disc = Point(0, 0).buffer(esc.R, 360)
pal = unary_union([B.ENT, B.EXT]).buffer(0.05)
arm_gap = min(affinity.rotate(B.ARMS_L.difference(pal), a, origin=tuple(esc.P)).distance(wheel_disc) for a in np.arange(-10, 10.01, 0.5))
ok(arm_gap > 1.0, "anchor arms clear the escape wheel's tips by %.1f mm at any swing up to 10 deg" % arm_gap)

# ---------------------------------------------------------------- 4 click and ratchet
print('4. Click and ratchet')
rat, clk, piv = B.RAT2D, B.CLICK2D, tuple(B.PIVOT)
ok(not clk.intersects(rat), 'at rest the click nose sits in a gap, clear of the ratchet (%.2f mm)' % clk.distance(rat))
hitang = next((a for a in np.arange(0, 6.01, 0.05) if affinity.rotate(rat, a, origin=(0, 0)).intersection(clk).area > 1e-3), None)
ok(hitang is not None and hitang < 1.0, 'running, the ratchet meets the click after %.2f deg and is held' % (hitang if hitang is not None else -1))
contact = np.array([0.0, (B.RAT_ROOT + B.RAT_TIP)/2])
rv = contact - np.array(piv)
moment = rv[0]*0.0 - rv[1]*(-1.0)                    # push along -x at the top of the ratchet
ok(moment > 0, 'the push turns the click deeper into the teeth (self-locking, lever %.1f mm)' % moment)
lifts = []
for a in np.arange(0, -B.RAT_PITCH*1.2, -0.25):
    r_ = affinity.rotate(rat, a, origin=(0, 0))
    t = 0.0
    while affinity.rotate(clk, -t, origin=piv).intersection(r_).area > 1e-4 and t < 25:
        t += 0.1
    lifts.append(t)
lift = max(lifts)
ok(lift < 15, 'winding lifts the click by up to %.1f deg about its pin, then it drops into the next gap' % lift)
post = Point(*B.SPRING_POST).buffer(B.SPRING_POST_R, 64)
spring_line = LineString([(-3.0, 21.6), (6.0, 24.0), tuple(B.SPRING_END)])
body_only = clk.difference(spring_line.buffer(B.SPRING_W/2 + 0.3).difference(Point(-3.0, 21.6).buffer(1.0)))
gap_post = min(affinity.rotate(body_only, -t, origin=piv).distance(post) for t in np.arange(0, lift + 0.51, 0.25))
ok(gap_post > B.SPRING_W + 0.4, 'lifted for winding, the click body stays %.2f mm from the spring post: room for the %.1f mm spring tip' % (gap_post, B.SPRING_W))
preload = B.SPRING_W/2 + B.SPRING_POST_R - spring_line.distance(Point(*B.SPRING_POST))
rel = np.asarray(B.SPRING_END) - np.array(piv)
defl = preload + math.radians(lift)*abs(rel[0])                       # the arm end rises towards the post as the click lifts
L_spring = spring_line.length
sig = lambda E: 3*E*B.SPRING_W*defl/(2*L_spring**2)
print('  spring arm %.1f mm long, %.1f mm thick: preload %.2f mm, %.2f mm while winding -> %.0f MPa in PETG, %.0f MPa in PLA' % (
    L_spring, B.SPRING_W, preload, defl, sig(2000), sig(3500)))
ok(sig(2000) < 25, 'click spring stress in PETG stays under 25 MPa (PETG yields at ~50)')
R['click'] = dict(lift_deg=round(lift, 1), post_gap=round(gap_post, 2), preload_mm=round(preload, 2), spring_mm=round(defl, 2),
                  stress_petg=round(sig(2000), 1), stress_pla=round(sig(3500), 1), self_locking_lever=round(moment, 1))

# ---------------------------------------------------------------- 5 3D clearances
print('5. 3D clearances')
P = B.parts
AX = dict(B.LAY)


def to_tm(m):
    mg = m.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mg.vert_properties)[:, :3], faces=np.asarray(mg.tri_verts), process=False)


def envelope(m, c, dz=0.2):
    """Solid swept by m turning a full turn about the z axis through c (stacked discs, 0.2 mm bands)."""
    t = to_tm(m)
    tri = t.triangles
    pts = np.concatenate([tri.reshape(-1, 3), tri.mean(axis=1), (tri[:, 0] + tri[:, 1])/2, (tri[:, 1] + tri[:, 2])/2,
                          (tri[:, 0] + tri[:, 2])/2])
    rr = np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1])
    z0, z1 = pts[:, 2].min(), pts[:, 2].max()
    ms = []
    for za in np.arange(z0, z1, dz):
        zb = min(za + dz, z1)
        sel = (pts[:, 2] >= za - 1e-6) & (pts[:, 2] <= zb + 1e-6)
        if sel.any():
            ms.append(B.cyl(rr[sel].max() + 0.02, za, zb + 0.001, *c))
    return B.union(ms)


def swing(m, about, angles):
    ms = [m.translate([-about[0], -about[1], 0]).rotate([0, 0, float(a)]).translate([about[0], about[1], 0]) for a in angles]
    return mf.Manifold.batch_boolean(ms, mf.OpType.Add)


groups = {}
for n, p in P.items():
    if p.get('loose') or p.get('visual'):
        continue
    if n.startswith('weight'):
        key = 'weight'
    elif n.startswith('bearing') or n.startswith('screw') or not p['moving']:
        key = 'static'
    elif p['arbor'] == 'A':
        key = 'swing_A'
    elif p['arbor'] in ('E', 'F', 'T', 'C', 'G', 'M'):
        key = 'rot_' + p['arbor']
    else:
        key = 'static'
    groups.setdefault(key, []).append(n)
for n in ['minute_hand', 'hour_hand', 'hour_wheel', 'cannon_pinion', 'drive_collar', 'end_cap']:
    groups['rot_C'].remove(n)
    groups['rot_C_' + n] = [n]
groups['rot_F'].remove('seconds_hand')
groups['rot_F_hand'] = ['seconds_hand']

SOL = {}
for gk, names in groups.items():
    if gk.startswith('rot_'):
        c = AX[gk.split('_')[1]]
        ms = []
        for n in names:
            m = P[n]['mesh']
            if n == 'click':                      # winding lifts the click about its pin
                pv = B.G + esc.rot(B.PIVOT, B.ph['gw'])
                m = swing(m, pv, np.arange(-(lift + 1), 0.01, 1.0))
            ms.append(m)
        SOL[gk] = envelope(B.union(ms), c)
    elif gk == 'swing_A':
        SOL[gk] = swing(B.union([P[n]['mesh'] for n in names]), AX['A'], np.arange(-10, 10.01, 1.0))
# the weight goes up and down under the line; you stop winding when its lid is level with the bottom of the dial
wb = B.union([P[n]['mesh'] for n in groups['weight']]).bounding_box()
LID_TOP_DRAWN = B.CAN_TOP_Y + 2.4
WEIGHT_TOP = -B.DIAL_OUT
dy_up = WEIGHT_TOP - LID_TOP_DRAWN
eye_top = wb[4] + dy_up
EYE_Y = B.CAN_TOP_Y + 10.4 + dy_up                                  # centre of the eye hole at the top stop
can_sweep = mf.Manifold.cylinder(WEIGHT_TOP + 1500, B.CAN_R, B.CAN_R, 96).rotate([90, 0, 0]).translate([B.WEIGHT_X, WEIGHT_TOP, B.CAN_Z])
eye_sweep = mf.Manifold.cube([14, eye_top + 1500, 5]).translate([B.WEIGHT_X - 7, -1500, B.CAN_Z - 2.5])
SOL['weight'] = can_sweep + eye_sweep
SOL['line'] = mf.Manifold.cube([1.2, 1500, B.DRUM_ZONE[1] - B.DRUM_ZONE[0] + 1.0]).translate(
    [B.CORD_X - 0.6, B.G[1] - 1500, B.DRUM_ZONE[0] - 0.5])
SOL['key'] = B.cyl(7.6, B.FZ + 0.6, B.SQUARE_TOP + 25, *B.G)
SOL['screwdriver'] = B.union([B.cyl(4.4, 1.0, 400, *p) for p in B.STANDOFFS_TOP])
static = {n: P[n]['mesh'] for n in groups['static']}

FZ, MZ, Z = B.FZ, B.MZ, B.Z
# meshing pairs: their envelopes overlap where the teeth mesh (checked tooth by tooth in section 2); outside that slab
# nothing may touch
MESH = {frozenset(['rot_G', 'rot_C']): (Z['gw'][0] - 0.01, Z['gw'][1] + 0.01),
        frozenset(['rot_C', 'rot_T']): (Z['cw'][0] - 0.01, Z['cw'][1] + 0.01),
        frozenset(['rot_T', 'rot_F']): (Z['tw'][0] - 0.01, Z['tw'][1] + 0.01),
        frozenset(['rot_F', 'rot_E']): (Z['fw'][0] - 0.01, Z['fw'][1] + 0.01),
        frozenset(['rot_E', 'swing_A']): (Z['esc'][0] - 0.01, Z['esc'][1] + 0.01),
        frozenset(['rot_C_cannon_pinion', 'rot_M']): (MZ['mw'][0] - 0.01, MZ['mw'][1] + 0.01),
        frozenset(['rot_M', 'rot_C_hour_wheel']): (MZ['hw'][0] - 0.01, MZ['hw'][1] + 0.01)}
# parts on the centre arbor sit on or turn on each other (their full-turn envelopes are filled to the axis)
STACK = {'rot_C', 'rot_C_cannon_pinion', 'rot_C_drive_collar', 'rot_C_hour_wheel', 'rot_C_minute_hand', 'rot_C_hour_hand', 'rot_C_end_cap'}
SKIP = {frozenset(['rot_F', 'rot_F_hand']), frozenset(['line', 'rot_G']), frozenset(['line', 'weight']), frozenset(['key', 'rot_G'])}
# meant to touch: the minute wheel turns on its stud, the drum's tube runs in the front plate
ALLOW_STATIC = {('rot_M', 'front_plate'), ('rot_M', 'stud_washer'), ('rot_G', 'front_plate')}
dyn = list(SOL)
clash, tight = [], []
TIGHT = 0.3


def test(a, b, ma, mb, slab=None):
    inter = ma ^ mb
    if slab is not None and not inter.is_empty():
        inter = inter - mf.Manifold.cube([2000, 2000, slab[1] - slab[0]]).translate([-1000, -1000, slab[0]])
    v = inter.volume()
    if v > 0.01:
        clash.append((a, b, round(v, 2)))
        return
    if slab is None:
        g = ma.min_gap(mb, 1.0)
        if g < TIGHT:
            tight.append((a, b, round(g, 2)))


for i, a in enumerate(dyn):
    for b in dyn[i + 1:]:
        pr = frozenset([a, b])
        if pr in SKIP or ({a, b} <= STACK) or {a, b} <= {'key', 'screwdriver', 'line'}:
            continue
        if 'key' in (a, b) and ({a, b} & {'rot_C_hour_hand', 'rot_C_minute_hand'}):
            continue                               # the hands pass over the square: see "when can you wind" below
        test(a, b, SOL[a], SOL[b], MESH.get(pr))
for a in dyn:
    for n, m in static.items():
        if (a, n) in ALLOW_STATIC:
            continue
        if n.startswith('bearing') and (a == 'rot_' + n[-1] or (a == 'swing_A' and n.endswith('_A'))):
            continue
        if n == 'screw_minute_stud' and a == 'rot_M':
            continue
        test(a, n, SOL[a], m)
sn = list(static)
for i, a in enumerate(sn):
    for b in sn[i + 1:]:
        if any(x.startswith(('screw', 'bearing')) for x in (a, b)):
            continue
        if {a, b} & {'pillar', 'pillar_1', 'pillar_2', 'pillar_3'} and {a, b} & {'back_plate', 'front_plate'}:
            continue
        v = (static[a] ^ static[b]).volume()
        if v > 0.01:
            clash.append((a, b, round(v, 2)))
ok(not clash, 'nothing collides, moving or still%s' % ('' if not clash else ': ' + str(clash)))
ok(not tight, 'every moving part keeps at least %.1f mm from its neighbours%s' % (TIGHT, '' if not tight else ': ' + str(tight)))
info = []
for a, b in [('swing_A', 'back_plate'), ('weight', 'dial'), ('weight', 'front_plate'), ('rot_G', 'front_plate'),
             ('rot_C_minute_hand', 'dial'), ('rot_F_hand', 'dial')]:
    info.append((a, b, round(SOL[a].min_gap(static[b], 30.0), 2)))
print('  closest approaches:', ', '.join('%s/%s %.1f mm' % x for x in info))
R['collisions'] = clash
R['tight'] = tight
R['gaps'] = info
ok(MZ['sec'][0] - (MZ['dial'][1] + B.MARK_H) >= 0.5 and MZ['hour'][0] - MZ['sec'][1] >= 0.5 and MZ['minute'][0] - MZ['hour'][1] >= 0.3,
   'hands pass over the dial marks and each other: seconds %.1f mm above the marks, hour %.1f above seconds, minute %.1f above hour' % (
       MZ['sec'][0] - MZ['dial'][1] - B.MARK_H, MZ['hour'][0] - MZ['sec'][1], MZ['minute'][0] - MZ['hour'][1]))
# when can you wind? the key needs the hour and minute hands clear of the square (hands drawn pointing at 12 here)
key2d = Point(*B.G).buffer(7.6)
blocked_h = [a for a in np.arange(0, 360, 0.5) if affinity.rotate(B.hh, -a, origin=(0, 0)).intersects(key2d)]
blocked_m = [a for a in np.arange(0, 360, 0.5) if affinity.rotate(B.mh, -a, origin=(0, 0)).intersects(key2d)]
hb = len(blocked_h)*0.5/30*60
mb_min = len(blocked_m)*0.5/6
print("  the hour hand covers the winding square for %.0f minutes around %.0f o'clock; the minute hand for %.0f minutes at %.0f past" % (
    hb, np.mean(blocked_h)/30, mb_min, np.mean(blocked_m)/6))
R['winding_blocked'] = dict(hour_hand_minutes=round(hb), around_hour=round(float(np.mean(blocked_h))/30, 1),
                            minute_hand_minutes=round(mb_min), around_minute=round(float(np.mean(blocked_m))/6))

# ---------------------------------------------------------------- 6 power, run time, loads
print('6. Power, run time and loads')
r_eff = (B.DRUM_R + B.CORD_D/2)/1000
line_h = 2*math.pi*r_eff*g_per_h                            # m of line per hour
turns_cap = math.floor((B.DRUM_ZONE[1] - B.DRUM_ZONE[0])/B.CORD_D)
line_top = (B.G[1] - EYE_Y)/1000                            # line hanging from the drum to the eye at the top stop
run_h = turns_cap/g_per_h
can_bottom_top = -(WEIGHT_TOP - 2.4 - B.CAN_H)/1000        # depth of the weight's bottom below the dial centre, fully wound
print('  line comes off the drum at %.0f mm an hour; one layer of %d turns holds %.2f m = %.0f hours' % (
    line_h*1000, turns_cap, turns_cap*2*math.pi*r_eff, run_h))
print('  fully wound, the bottom of the weight hangs %.2f m below the centre of the dial' % can_bottom_top)
runs = {}
for centre_h in (1.5, 1.6, 1.7, 1.8):
    drop = centre_h - can_bottom_top - 0.02
    runs[centre_h] = min(drop/line_h, run_h)
    print('  dial centre %.1f m above the floor: %.2f m of drop, runs %.0f hours' % (centre_h, drop, runs[centre_h]))
ok(run_h >= 26, 'a full drum runs the clock for more than a day (%.0f h)' % run_h)
ok(runs[1.6] >= 26, 'hung with the dial centre 1.6 m up, the weight has room to run more than a day (%.0f h)' % runs[1.6])
line_len = turns_cap*2*math.pi*r_eff + line_top + 0.25
print('  line: cut %.2f m (%d turns on the drum, %.0f mm down to the weight, 250 mm for the two knots)' % (line_len, turns_cap, line_top*1000))
pw = {kg: kg*9.80665*line_h/3600*1000 for kg in (1.0, 1.5, 2.0)}
print('  power: 1.0 kg %.2f mW, 1.5 kg %.2f mW, 2.0 kg %.2f mW' % (pw[1.0], pw[1.5], pw[2.0]))
kg = 2.0
Tg = kg*9.80665*r_eff
loads = []
for nm, T_, rp, b, m in [('great wheel teeth', Tg, 36.0, 4.0, 1.5), ('centre pinion leaves', Tg/3, 12.0, 5.6, 1.5),
                         ('centre wheel teeth', Tg/3, 40.0, 4.0, 1.25), ('third pinion leaves', Tg/24, 5.0, 5.6, 1.25),
                         ('third wheel teeth', Tg/24, 37.5, 4.0, 1.25), ('fourth pinion leaves', Tg/180, 5.0, 5.6, 1.25),
                         ('ratchet tooth', Tg, 15.8, 4.0, 2.4)]:
    F = T_/(rp/1000)
    s = F/(b*m*0.3)
    loads.append((nm, round(F, 1), round(s, 1)))
print('  at 2 kg: ' + '; '.join('%s %.1f N %.1f MPa' % l for l in loads))
ok(max(l[2] for l in loads) < 15, 'tooth stresses stay under 15 MPa at 2 kg (PLA is good for ~50 short term, ~15 for years)')
F_click = Tg/(15.8/1000)
arm = (B.Z['click'][1] - B.Z['gw'][1])/2
pin_bend = F_click*arm/(math.pi*B.PIN_R**3/4)
print('  click pin: %.0f N on a %.1f mm pin, %.1f mm from the wheel -> %.0f MPa bending' % (F_click, 2*B.PIN_R, arm, pin_bend))
ok(pin_bend < 40, 'the click pin on the great wheel holds 2 kg with margin (bending %.0f MPa)' % pin_bend)
T_esc = Tg/360
print('  escape wheel torque at 2 kg: %.2f mN m before friction (tooth push on the pallets %.0f mN)' % (T_esc*1000, T_esc/(esc.R/1000)*1000))
Wp = M_real*9.80665
L_ab = B.S + 2.5
a_off = abs(B.ZP - (-1.25))
Fb = Wp*(L_ab + a_off)/L_ab
print('  pendulum %.0f g hangs %.0f mm behind the back bearing: back bearing %.1f N, front %.1f N (an MR63 is good for ~150 N)' % (
    M_real*1000, a_off, Fb, Fb - Wp))
R['power'] = dict(line_mm_per_hour=round(line_h*1000, 1), drum_turns=turns_cap, run_hours=round(run_h, 1), line_cut_m=round(line_len, 2),
                  mW=pw, loads=loads, escape_torque_mNm_2kg=round(T_esc*1000, 2), weight_bottom_below_centre_m=round(can_bottom_top, 2),
                  run_hours_by_centre_height=runs)

# ---------------------------------------------------------------- 7 printability and hardware
print('7. Printability and hardware')
man = json.load(open(os.path.join(B.HERE, '..', 'parts.json')))['parts']
pr = []
for m in man:
    t = trimesh.load(os.path.join(B.OUT, m['name'] + '.stl'))
    pm = P[m['name']]['mesh'] if P[m['name']].get('print_mesh') is None else P[m['name']]['print_mesh']
    bodies = len(pm.decompose())
    fn, zc = t.face_normals, t.triangles_center[:, 2]
    over = float(t.area_faces[(fn[:, 2] < -0.72) & (zc > 0.3)].sum())
    pr.append(dict(name=m['name'], bodies=bodies, watertight=bool(t.is_watertight), overhang_mm2=round(over, 1),
                   fits=m['fits_bed'], size=m['size_mm']))
bad = [p for p in pr if p['bodies'] != 1 or not p['watertight'] or not p['fits']]
ok(not bad, 'all %d printed parts are one closed body each and fit the 256 mm bed%s' % (len(pr), '' if not bad else ': ' + str(bad)))
big = sorted([(p['name'], p['overhang_mm2']) for p in pr if p['overhang_mm2'] > 30], key=lambda q: -q[1])
print('  parts with downward faces above the bed (mm2):', big if big else 'none over 30 mm2')
R['print'] = pr
rods = {a: P['rod_' + a]['length'] for a in B.ROD_SPAN}
screws = {}
for n, p in P.items():
    if n.startswith('screw_'):
        screws[p['note']] = screws.get(p['note'], 0) + 1
bearings = sum(1 for n in P if n.startswith('bearing'))
R['hardware'] = dict(rods=rods, screws=screws, bearings=bearings)
print('  steel rods (mm):', rods, ' total %d mm' % sum(rods.values()))
print('  screws in the movement:', screws, '; bearings:', bearings)

R['fail'] = FAIL
json.dump(R, open(os.path.join(B.HERE, '..', 'check.json'), 'w'), indent=1, default=float)
print('\n%s' % ('ALL CHECKS PASSED' if not FAIL else '%d CHECK(S) FAILED' % len(FAIL)))
for f in FAIL:
    print('  -', f)
