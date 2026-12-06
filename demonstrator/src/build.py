"""Calibre 01 Demonstrator: a hand-turned, large-scale watch movement for 3D printing.

Units mm. Assembly frame: plate top face at Z = 0, seen from the bridge side.
Run:  python3 build.py      -> ../stl/*.stl, ../stl/assembly.glb, ../parts.json
"""
import json, math, os
import numpy as np
import trimesh
import manifold3d as mf
from shapely.geometry import Point, Polygon, LineString, MultiPolygon
from shapely.ops import unary_union
from shapely import affinity

import gears
import escapement as esc

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'stl')
os.makedirs(OUT, exist_ok=True)
mf.set_circular_segments(96)

# ---------------------------------------------------------------- parameters
PLATE_R, PLATE_T = 120.0, 6.0
BRIDGE_Z, BRIDGE_T = 39.0, 6.0
BEARING_D, BEARING_H = 6.1, 2.6        # MR63ZZ 3x6x2.5, pocket with a little room
ROD_HOLE_PRESS = 2.95                  # printed part pressed onto 3 mm rod (check with the fit test)
ROD_CLEAR = 3.4
POST_R = 5.0
M3_PILOT, M3_CLEAR, M3_HEAD = 2.6, 3.4, 6.2
HEAD_D, HEAD_H = 5.7, 1.65               # ISO 7380 button-head M3: low enough to sit inside every counterbore
TAB_PILOT = 2.7                           # the M3 stud screw threads straight into the PETG hairspring tab
ENDSHAKE = 0.4
BEAR_RELIEF = 4.6                      # hole under/over each bearing: wider than the inner ring (NSK db max 3.7), so only the outer ring sits on plastic
FACE_D = 3.6                           # spacer ends that press on a bearing are chamfered down to this, so they touch only the inner ring
MIR = -1                               # -1: escapement mirrored so the train turns the right way when seen from the hands
LAY = {k: np.array(v) for k, v in json.load(open(os.path.join(HERE, 'layout.json'))).items()}

# levels (see layout.py)
Z = dict(third_w=(1.0, 5.0), fourth_p=(0.8, 5.6),
         barrel=(6.2, 10.8), centre_p=(6.0, 11.0),
         centre_w=(11.6, 14.6), third_p=(11.2, 15.4),
         fourth_w=(16.2, 19.2), escape_p=(15.8, 19.8),
         escape_w=(20.8, 23.8), fork=(24.2, 26.0), stones=(20.8, 26.0), roller=(27.0, 28.8), pin=(22.8, 28.8),
         pcock=(26.6, 30.2), balance=(31.0, 35.0), hspring=(35.6, 38.0))
TOP = BRIDGE_Z + BRIDGE_T
W0, W1 = TOP + 1.0, TOP + 5.0          # winding level above the barrel bridge (ratchet and crown wheel)
HANDS = dict(centre=(TOP + 0.6, TOP + 1.8), seconds=(TOP + 2.6, TOP + 3.8))   # seconds hand passes over the centre hand
PIN_RAD = 1.5                          # impulse pin: 3 mm steel rod
HEX_AF = 6.0                           # hex on top of the barrel tube that drives the ratchet
TUBE_R = 4.0                           # barrel tube, running in a plain hole in the barrel bridge


# ---------------------------------------------------------------- 2D -> 3D helpers
def contours(g):
    polys = [g] if isinstance(g, Polygon) else list(getattr(g, 'geoms', []))
    cs = []
    for p in polys:
        if p.is_empty:
            continue
        cs.append(np.asarray(p.exterior.coords)[:-1])
        cs += [np.asarray(i.coords)[:-1] for i in p.interiors]
    return cs


def ext(g, z0, z1):
    cs = mf.CrossSection(contours(g), mf.FillRule.EvenOdd)
    return mf.Manifold.extrude(cs, z1 - z0).translate([0, 0, z0])


def cyl(r, z0, z1, x=0, y=0):
    return mf.Manifold.cylinder(z1 - z0, r, r).translate([x, y, z0])


def cone(r0, r1, z0, z1, x=0, y=0):
    return mf.Manifold.cylinder(z1 - z0, r0, r1).translate([x, y, z0])


def tube(r_out, r_in, z0, z1, x, y, chamfer_lo=0.0, chamfer_hi=0.0):
    """Tube with optional 45-degree chamfers so an end that presses on a bearing touches only its inner ring."""
    lo, hi = z0 + chamfer_lo, z1 - chamfer_hi
    body = [cyl(r_out, lo, hi, x, y)]
    if chamfer_lo:
        body.append(cone(r_out - chamfer_lo, r_out, z0, lo + 0.001, x, y))
    if chamfer_hi:
        body.append(cone(r_out, r_out - chamfer_hi, hi - 0.001, z1, x, y))
    return union(body) - cyl(r_in, z0 - 1, z1 + 1, x, y)


def bearing_tube(r_out, r_in, z0, z1, x, y, lo=False, hi=False, foot=0.15):
    """Tube whose end(s) pressing on a bearing narrow to FACE_D, so they touch only the inner ring (NSK: a shaft
    shoulder at most 3.7 mm across). Each such end is a short straight foot at FACE_D, then a taper out to r_out:
    45 degrees where the tube is long enough, steeper on short ones. Print that end facing up (narrowing upwards
    needs no support)."""
    if not (lo or hi):
        return tube(r_out, r_in, z0, z1, x, y)
    n = int(lo) + int(hi)
    t = min(r_out - FACE_D/2, ((z1 - z0) - 0.12)/n - foot)          # keep at least one 0.12 mm layer at full width
    assert t >= 0.1, (z0, z1)
    body = [cyl(r_out, z0 + (foot + t if lo else 0.0), z1 - (foot + t if hi else 0.0), x, y)]
    if lo:
        body += [cyl(FACE_D/2, z0, z0 + foot + 0.001, x, y), cone(FACE_D/2, r_out, z0 + foot, z0 + foot + t + 0.001, x, y)]
    if hi:
        body += [cyl(FACE_D/2, z1 - foot - 0.001, z1, x, y), cone(r_out, FACE_D/2, z1 - foot - t - 0.001, z1 - foot, x, y)]
    return union(body) - cyl(r_in, z0 - 1, z1 + 1, x, y)


def disk(r, x=0, y=0, res=64):
    return Point(x, y).buffer(r, res)


def capsule(p, q, w):
    return LineString([tuple(p), tuple(q)]).buffer(w/2, 32)


def place(g2d, center, angle_rad=0.0):
    g = affinity.rotate(g2d, angle_rad, origin=(0, 0), use_radians=True)
    return affinity.translate(g, center[0], center[1])


def union(ms):
    ms = [m for m in ms if m is not None]
    return mf.Manifold.batch_boolean(ms, mf.OpType.Add) if len(ms) > 1 else ms[0]


# ---------------------------------------------------------------- gears
def gear_pair(Nw, Np, m):
    W, wi = gears.wheel(Nw, m, Np)
    P, pi_ = gears.pinion(Np, m, wi['addendum'])
    return W, wi, P, pi_


BAR_W, BAR_I, CEN_P, CEN_PI = gear_pair(60, 15, 1.5)
CEN_W, CEN_WI, THI_P, THI_PI = gear_pair(54, 12, 1.25)
THI_W, THI_WI, FOU_P, FOU_PI = gear_pair(48, 12, 1.25)
FOU_W, FOU_WI, ESC_P, ESC_PI = gear_pair(48, 12, 1.25)
RAT_W, RAT_I = gears.wheel(48, 1.25, 24, thick=0.44, ded=2.0)   # ded 2.0: 0.3-0.4 mm tip clearance in this wheel-to-wheel pair
CRN_W, CRN_I = gears.wheel(24, 1.25, 48, thick=0.44, ded=2.0)


def spoked(W, info, n=5, hub=7.0, rim=3.2, width=3.0):
    return gears.spokes(W, hub, info['root'] - rim, n, width)


def bore(g, d=ROD_HOLE_PRESS):
    return g.difference(disk(d/2, res=32))


# ---------------------------------------------------------------- escapement in world coordinates
E, PV, B = LAY['E'], LAY['PV'], LAY['B']
ESC_ANG = math.atan2(PV[1] - E[1], PV[0] - E[0]) - math.pi/2      # local +y (towards pallets) -> world
SIGN = +1
STONES = esc.design(SIGN)


def esc_local_to_world(g):
    if MIR < 0:
        g = affinity.scale(g, xfact=-1, yfact=1, origin=(0, 0))
    return place(g, E, ESC_ANG)


# running direction of each arbor seen from above (+1 anticlockwise, -1 clockwise). The escapement's local frame
# turns the escape wheel clockwise; mirroring it reverses the whole train.
DIRS = dict(E=-MIR, F=MIR, T=-MIR, C=MIR, Bz=-MIR, K=MIR)


def fork_2d(clear=0.3):
    """Fork drawn in the escapement's local frame at alpha = 0.
    The notch and the flared horns are cut along the impulse pin's real path: while the pin drives the fork,
    and while it leaves or comes back with the fork resting on either banking. A straight deep notch would
    trap the pin when the fork reaches its banking."""
    Pl = esc.P
    Bl = Pl + np.array([0.0, esc.LEVER])
    bank = esc.HALF_LIFT + esc.RUN
    pin_c = lambda th: Bl + esc.PIN_R*np.array([math.sin(math.radians(th)), -math.cos(math.radians(th))])
    centred = lambda th: -math.degrees(math.atan2(*(pin_c(th) - Pl)))      # fork angle with the pin mid-notch
    th_e = next(t/100 for t in range(9000) if abs(centred(t/100)) >= bank)  # balance angle where the pin leaves
    hub = disk(5.0, *Pl)
    arms = [STONES[k][0].union(hub).convex_hull for k in ('entry', 'exit')]
    L0, L1 = 26.0, esc.LEVER - esc.PIN_R + 2.8          # notch bottom, horn tips
    lever = Polygon([(Pl[0] - 2.2, Pl[1]), (Pl[0] + 2.2, Pl[1]), (Pl[0] + 5.5, Pl[1] + L1), (Pl[0] - 5.5, Pl[1] + L1)])
    r = PIN_RAD + clear
    cut = [Polygon([(Pl[0] - r, Pl[1] + L0), (Pl[0] + r, Pl[1] + L0), (Pl[0] + r, Pl[1] + L1 + 2), (Pl[0] - r, Pl[1] + L1 + 2)])]
    for th in np.arange(-th_e, th_e + 0.01, 0.5):
        cut.append(Point(*esc.rot(pin_c(th), -centred(th), Pl)).buffer(r, 32))
    for th in np.arange(th_e - 3, 95, 0.5):
        cut.append(Point(*esc.rot(pin_c(th), bank, Pl)).buffer(r, 32))
        cut.append(Point(*esc.rot(pin_c(-th), -bank, Pl)).buffer(r, 32))
    body = unary_union(arms + [hub, lever]).difference(unary_union(cut))
    return max(body.geoms, key=lambda g: g.area) if hasattr(body, 'geoms') else body


def banking_points(pin_r=1.6, along=12.0, touch=0.05):
    """Two banking post centres (local frame), found from the fork outline so the lever just touches
    one post at each end of its swing."""
    Pl = esc.P
    a = esc.HALF_LIFT + esc.RUN
    body = fork_2d()
    pins = []
    for side, alpha in [(-1, +a), (+1, -a)]:
        fb = affinity.rotate(body, SIGN*alpha, origin=tuple(Pl))
        for s in np.arange(0.0, 8.0, 0.01):
            p = esc.rot(np.array([Pl[0] + side*s, Pl[1] + along]), SIGN*alpha, Pl)
            if Point(*p).buffer(pin_r, 64).distance(fb) >= touch:
                pins.append(p)
                break
    return pins


# ---------------------------------------------------------------- balance and hairspring
PLA_RHO, PETG_E = 1.24e3, 2.0e9
BAL_RO, BAL_RI = 40.0, 34.0
SCREW_MASS, SCREW_R = 0.28e-3, 37.0          # M3x6 grub (set) screws as timing screws, flush in the rim


def balance_inertia():
    h = (Z['balance'][1] - Z['balance'][0])*1e-3
    ro, ri = BAL_RO*1e-3, BAL_RI*1e-3
    m_rim = PLA_RHO*math.pi*(ro**2 - ri**2)*h
    I = 0.5*m_rim*(ro**2 + ri**2)
    m_sp = PLA_RHO*4*(ri - 0.005)*0.0035*h
    I += m_sp*(ri**2)/3
    I += 8*SCREW_MASS*(SCREW_R*1e-3)**2
    return I


def hairspring_2d(t, r_in=4.6, r_out=27.5, turns=None, I=None, f=1.0):
    h = (Z['hspring'][1] - Z['hspring'][0])*1e-3
    if turns is None:
        k = I*(2*math.pi*f)**2
        L = PETG_E*h*(t*1e-3)**3/(12*k)
        turns = L*1e3/(math.pi*(r_in + r_out))
    th = np.linspace(0, turns*2*math.pi, int(turns*240))
    r = r_in + (r_out - r_in)*th/th[-1]
    pts = np.stack([r*np.cos(th), r*np.sin(th)], 1)
    spiral = LineString(pts).buffer(t/2, 8)
    collet = disk(4.4).difference(disk(ROD_HOLE_PRESS/2, res=32))
    end = pts[-1]
    tab_dir = end/np.linalg.norm(end)
    tab = capsule(end, end + tab_dir*4.5, 3.0).union(disk(3.6, *(end + tab_dir*6.5)))
    tab = tab.difference(disk(TAB_PILOT/2, *(end + tab_dir*6.5), res=32))
    return unary_union([spiral, collet, tab]), turns, end + tab_dir*6.5


def hairspring_freq(t, turns, I, r_in=4.6, r_out=27.5):
    h = (Z['hspring'][1] - Z['hspring'][0])*1e-3
    L = turns*math.pi*(r_in + r_out)*1e-3
    k = PETG_E*h*(t*1e-3)**3/(12*L)
    return math.sqrt(k/I)/(2*math.pi)


# ---------------------------------------------------------------- build all parts
parts = {}      # name -> dict(mesh (assembly pose), arbor, material, qty, note, print_flip)


def add(name, mesh, arbor=None, material='PLA', qty=1, note='', flip=False, moving=True):
    parts[name] = dict(mesh=mesh, arbor=arbor, material=material, qty=qty, note=note, flip=flip, moving=moving)


def gear_part(name, arbor, pieces, note, flip=False, extra=()):
    """pieces: list of (2D geom centred at origin, z0, z1[, rotation]). extra: solids (local, centred at origin)."""
    c = LAY[arbor]
    ms = [ext(place(bore(pc[0]), c, pc[3] if len(pc) > 3 else 0.0), pc[1], pc[2]) for pc in pieces]
    ms += [e.translate([c[0], c[1], 0]) - cyl(ROD_HOLE_PRESS/2, -10, 80, *c) for e in extra]
    add(name, union(ms), arbor=arbor, note=note, flip=flip)


def phase(fixed_world, local, centre, n, steps=72):
    """Rotation of `local` (about its own centre, placed at `centre`) that sits it in mesh with `fixed_world`."""
    best = (1e9, 0.0)
    for i in range(steps):
        a = i/steps*2*math.pi/n
        ov = fixed_world.intersection(place(local, centre, a)).area
        if ov < best[0] - 1e-9:
            best = (ov, a)
    return best[1]


# barrel (direct drive in v1: pressed on the arbor with the ratchet)
bz = LAY['Bz']
barrel_teeth = bore(spoked(BAR_W, BAR_I, n=6, hub=8, rim=6))
drum = disk(BAR_I['root'] - 1.0).difference(disk(BAR_I['root'] - 3.2))
cover = disk(BAR_I['root'] - 1.0).difference(disk(8)).difference(MultiPolygon())
HEX = Polygon([(HEX_AF/math.sqrt(3)*math.cos(math.radians(30 + 60*k)), HEX_AF/math.sqrt(3)*math.sin(math.radians(30 + 60*k))) for k in range(6)])
# the knob's torque must never pass through a press fit on the smooth rod (PLA cannot grip it hard enough), so the
# barrel, its tube and the hex are one print and the ratchet sits on the hex
add('barrel', union([ext(place(barrel_teeth, bz), 6.2, 10.2), ext(place(drum, bz), 6.2, 10.8),
                     ext(place(bore(disk(8)), bz), 6.2, 10.8),
                     ext(place(bore(disk(TUBE_R), 3.2), bz), 10.8 - 0.01, TOP + 0.2),
                     ext(place(bore(HEX, 3.2), bz), TOP + 0.2 - 0.01, W1)]), arbor='Bz',
    note='Barrel, its tube and the hex that drives it, in one piece. The tube turns in a plain hole in the barrel bridge.')
# mesh phases for the assembly pose (wheel and pinion of one part may sit at any relative angle)
ph_cp = phase(place(BAR_W, bz), CEN_P, LAY['C'], 15)
ph_tp = phase(place(CEN_W, LAY['C']), THI_P, LAY['T'], 12)
ph_fp = phase(place(THI_W, LAY['T']), FOU_P, LAY['F'], 12)
ph_ep = phase(place(FOU_W, LAY['F']), ESC_P, E, 12)
# every pinion sits on solid material when printed: a wide hub under it, or a 45-degree cone up to its tip circle
PS = lambda info: info['tip'] + 0.3
gear_part('centre_wheel', 'C', [(CEN_P, 6.0, 11.0, ph_cp), (disk(PS(CEN_PI)), 11.0, 11.6), (spoked(CEN_W, CEN_WI, hub=PS(CEN_PI) + 0.5), 11.6, 14.6)],
          'Centre wheel (54) with its pinion (15). Print wheel-side down.', flip=True)
gear_part('third_wheel', 'T', [(spoked(THI_W, THI_WI), 1.0, 5.0), (disk(4.2), 5.0, 11.2), (THI_P, 11.2, 15.4, ph_tp)],
          'Third wheel (48) with its pinion (12). Print wheel-side down.',
          extra=[cone(4.2, PS(THI_PI), 11.2 - (PS(THI_PI) - 4.2), 11.2 + 0.01)])
gear_part('fourth_wheel', 'F', [(FOU_P, 0.8, 5.6, ph_fp), (disk(4.2), 5.6, 16.2), (spoked(FOU_W, FOU_WI), 16.2, 19.2)],
          'Fourth wheel (48) with its pinion (12); carries the seconds hand. Print wheel-side down.', flip=True,
          extra=[cone(PS(FOU_PI), 4.2, 5.6 - 0.01, 5.6 + (PS(FOU_PI) - 4.2))])

# escape wheel + pinion
ew = esc.wheel_poly().union(disk(7.0)).difference(disk(ROD_HOLE_PRESS/2, res=32))
ew = gears.spokes(ew, PS(ESC_PI) + 0.5, 15.4, 5, 2.6)
# assembly pose: fork centred (alpha = 0) part-way through the entry impulse
F_IMP = (esc.HALF_LIFT - esc.LOCK)/(2*esc.HALF_LIFT - esc.LOCK)
W_POSE = -F_IMP*esc.IMPULSE_WHEEL


def _wheel_hits(rot_deg):
    w = affinity.rotate(esc.wheel_poly(), rot_deg, origin=(0, 0))
    return any(w.intersects(STONES[k][0]) and w.intersection(STONES[k][0]).area > 1e-6 for k in ('entry', 'exit'))


# settle the assembly pose on the real outlines: from the ideal estimate, turn the wheel forwards (clockwise in the
# local frame) until a tooth just touches the entry stone's impulse face, as it does mid-impulse
lo = W_POSE
while _wheel_hits(lo):
    lo += 0.05
hi = lo - 0.05
while not _wheel_hits(hi):
    lo, hi = hi, hi - 0.05
for _ in range(24):
    mid = (lo + hi)/2
    lo, hi = (lo, mid) if _wheel_hits(mid) else (mid, hi)
W_POSE = lo
ew_world = esc_local_to_world(affinity.rotate(ew, W_POSE, origin=(0, 0)))
add('escape_wheel', union([ext(place(bore(ESC_P), E, ph_ep), 15.8, 19.8), ext(place(bore(disk(PS(ESC_PI))), E), 19.8, 20.8),
                           ext(ew_world, 20.8, 23.8)]), arbor='E',
    note='Escape wheel (15 hooked teeth) with its pinion (12). Print wheel-side down.', flip=True)

# pallet fork at alpha = 0
fork_local = fork_2d().difference(disk(ROD_HOLE_PRESS/2, *esc.P, res=32))
stones_local = unary_union([STONES['entry'][0], STONES['exit'][0]])
fork_m = union([ext(esc_local_to_world(fork_local), *Z['fork']),
                ext(esc_local_to_world(stones_local), Z['stones'][0], Z['fork'][0] + 0.01)])
add('pallet_fork', fork_m, arbor='PV',
    note='Pallet fork with both stones. Print fork-side down, stones pointing up.', flip=True)

# balance: roller with impulse pin hole, wheel with timing-screw holes, hairspring
pin_dir = (PV - B)/np.linalg.norm(PV - B)
pin_c = B + pin_dir*esc.PIN_R
roller = disk(9.0).difference(disk(ROD_HOLE_PRESS/2, res=32)).difference(disk(1.48, *(pin_dir*esc.PIN_R), res=32))
add('balance_roller', ext(place(roller, B), *Z['roller']), arbor='B',
    note='Roller. Press a 6 mm piece of 3 mm rod down through the off-centre hole as the impulse pin, flush with the top.')
parts['impulse_pin'] = dict(mesh=cyl(1.5, Z['pin'][0], Z['pin'][1], *pin_c), arbor='B', material='steel', qty=1, moving=True, flip=False,
                           note='Impulse pin: 6 mm of 3 mm rod', hardware=True)
I_BAL = balance_inertia()
bal2d = disk(BAL_RO, res=160).difference(disk(BAL_RI, res=160))
for k in range(4):
    a = k*math.pi/2 + math.pi/4
    bal2d = bal2d.union(affinity.rotate(Polygon([(0, -1.75), (BAL_RI + 0.5, -1.75), (BAL_RI + 0.5, 1.75), (0, 1.75)]), a, origin=(0, 0), use_radians=True))
bal2d = bal2d.union(disk(5.5)).difference(disk(ROD_HOLE_PRESS/2, res=32))
bal_m = ext(place(bal2d, B), *Z['balance'])
zc = sum(Z['balance'])/2
for k in range(8):
    a = k*math.pi/4
    hole = mf.Manifold.cylinder(6.0, 1.25, 1.25, 24).rotate([0, 90, 0]).translate([BAL_RO - 5.5, 0, 0]).rotate([0, 0, math.degrees(a)])
    bal_m = bal_m - hole.translate([B[0], B[1], zc])
add('balance_wheel', bal_m, arbor='B', note='Balance wheel. Eight M3x6 grub screws in the rim are the timing screws.')
ts = []
for k in range(8):
    a = k*math.pi/4
    ts.append(mf.Manifold.cylinder(6.0, 1.5, 1.5, 24).rotate([0, 90, 0]).translate([BAL_RI, 0, 0]).rotate([0, 0, math.degrees(a)]).translate([B[0], B[1], zc]))
parts['timing_screws'] = dict(mesh=union(ts), arbor='B', material='steel', qty=8, moving=True, flip=False, note='8 x M3x6 grub screws', hardware=True)
HS_T = 1.0
hs2d, HS_TURNS, HS_TAB = hairspring_2d(HS_T, I=I_BAL, f=1.0)
add('hairspring_1.0', ext(place(hs2d, B), *Z['hspring']), arbor='B', material='PETG',
    note='Hairspring, 1.0 mm coils. Print in PETG. Fit only one hairspring.')
for t in (0.85, 1.15):
    g, _, _ = hairspring_2d(t, turns=HS_TURNS)
    add('hairspring_%.2f' % t, ext(place(g, B), *Z['hspring']), arbor='B', material='PETG', moving=False,
        note='Alternative hairspring (%.2f mm coils) to make the balance %s.' % (t, 'slower' if t < 1 else 'faster'))

# ---------------------------------------------------------------- ratchet, crown wheel, click (above the barrel bridge)
k_dir = np.array([math.cos(math.radians(-46)), math.sin(math.radians(-46))])
K = bz + 45.0*k_dir
LAY['K'] = K
HEX_HOLE = HEX.buffer(0.1, join_style=2)
add('ratchet_wheel', union([ext(place(RAT_W.difference(HEX_HOLE), bz), W0, W1),
                            ext(place(disk(6.0).difference(HEX_HOLE), bz), TOP + 0.2, W0 + 0.01)]), arbor='Bz',
    note='Ratchet wheel (48). Its hex hole slides onto the hex on the barrel tube; the boss underneath stops the barrel arbor lifting. Print teeth-side down, boss up.',
    flip=True)
add('barrel_cap', tube(4.0, ROD_HOLE_PRESS/2, W1, W1 + 2.0, *bz), arbor='Bz',
    note='Cap pressed onto the top of the barrel rod; it holds the ratchet down on its hex.')
ph_cw = phase(place(RAT_W, bz), CRN_W, K, 24)
grip = Polygon([(20*math.cos(a)*(1 - 0.03*(i % 2)), 20*math.sin(a)*(1 - 0.03*(i % 2))) for i, a in enumerate(np.linspace(0, 2*math.pi, 97)[:-1])])
knob_m = union([ext(place(bore(CRN_W), K, ph_cw), W0, W1), ext(place(bore(disk(10.0)), K), W1 - 0.01, W1 + 1.0),
                cone(10.0, 20.0, W1 + 1.0 - 0.01, W1 + 11.0, *K) - cyl(ROD_HOLE_PRESS/2, W1, W1 + 12, *K),
                ext(place(bore(grip), K), W1 + 11.0 - 0.01, W1 + 15.5)])
add('crown_wheel_knob', knob_m,
    arbor='K', note='Crown wheel (24) with winding knob. Turn the knob %s to drive the movement.' % ('clockwise' if DIRS['K'] < 0 else 'anticlockwise'))
# the winding arbor sits in two bearings, one in each face of the barrel bridge; a collar below and a washer
# above press only on the bearings' inner rings, so nothing rubs on the bridge
add('winding_collar', bearing_tube(2.4, ROD_HOLE_PRESS/2, BRIDGE_Z - 0.8, BRIDGE_Z - 0.2, *K, hi=True), arbor='K',
    note='Collar pressed onto the bottom of the winding arbor, under the bridge, so the knob cannot lift out. Narrow end up.')
add('spacer_winding', bearing_tube(2.4, ROD_HOLE_PRESS/2 + 0.1, TOP + 0.2, W0, *K, lo=True), arbor='K',
    note='Washer between the top bearing and the crown wheel. Print narrow end up; fit narrow end down.', flip=True)

# click: a one-piece PETG pawl. It pivots on an M3 screw over a boss on the barrel bridge; its own spring arm
# is pre-bent against a post on the bridge, which holds the tip in the ratchet teeth.
rad = bz/np.linalg.norm(bz)
q_ang = math.atan2(rad[1], rad[0]) + math.radians(70)
Q = bz + 38.5*np.array([math.cos(q_ang), math.sin(q_ang)])
tip_ang = q_ang + DIRS['Bz']*math.radians(17)     # tip trails the pivot in the running direction
Gt = bz + (RAT_I['root'] + 0.9)*np.array([math.cos(tip_ang), math.sin(tip_ang)])
perp = lambda v: np.array([-v[1], v[0]])
CLICK_S = np.sign(np.dot(perp(Gt - Q), bz - Gt))        # rotation sense that pushes the tip into the teeth
ARM_L, ARM_W, PRELOAD, STOP_R = 15.0, 1.4, 0.7, 2.5
best = None
a_back = math.atan2(*(Q - Gt)[::-1])
for da in np.radians(np.arange(-80, 81, 2)):
    d = np.array([math.cos(a_back + da), math.sin(a_back + da)])
    end = Q + ARM_L*d
    seg = [Q + t*ARM_L*d for t in np.linspace(0.3, 1, 15)]
    ok_rat = min(np.linalg.norm(p - bz) for p in seg) - RAT_I['tip']
    ok_crn = np.linalg.norm(end - K) - CRN_I['tip'] - 3
    ok_plate = 116 - np.linalg.norm(end)
    score = min(ok_rat - 2.0, ok_crn, ok_plate)
    if best is None or score > best[0]:
        best = (score, d)
ARM_D = best[1]
ARM_END = Q + ARM_L*ARM_D
ARM_M = CLICK_S*perp(ARM_D)                              # post pushes the arm end this way
PAD_R = 1.2
STOP = ARM_END - ARM_M*(STOP_R + PAD_R - PRELOAD)
pawl = unary_union([disk(4.6, *Q), capsule(Q, Gt, 4.0), capsule(Q, ARM_END, ARM_W), disk(PAD_R, *ARM_END)])
pawl = pawl.difference(disk(M3_CLEAR/2, *Q, res=32)).difference(place(RAT_W.buffer(0.3), bz))
if hasattr(pawl, 'geoms'):                               # drop any sliver cut off by the ratchet teeth
    pawl = max(pawl.geoms, key=lambda gg: gg.area)
add('click', ext(pawl, W0, W0 + 3.5), material='PETG', moving=False,
    note='Click with built-in spring arm (one PETG part). Pivots on an M3 screw; the arm presses on the post beside it.')

# ---------------------------------------------------------------- hands
sec = unary_union([capsule((0, -9), (0, 32), 1.6), disk(3.2), disk(2.2, 0, -9)]).difference(disk(ROD_HOLE_PRESS/2, res=32))
add('seconds_hand', ext(place(sec, LAY['F']), *HANDS['seconds']), arbor='F', note='Seconds hand, on the fourth-wheel arbor.')
cen = unary_union([Polygon([(-2.2, 0), (2.2, 0), (0.6, 19), (-0.6, 19)]), disk(3.6)]).difference(disk(ROD_HOLE_PRESS/2, res=32))
add('centre_hand', ext(place(cen, LAY['C']), *HANDS['centre']), arbor='C', note='Centre hand, on the centre-wheel arbor.')

# ---------------------------------------------------------------- static structure
moving_circles = []   # (centre, radius, z0, z1) for clearance search


def mc(c, r, z):
    moving_circles.append((np.asarray(c), r, z[0], z[1]))


mc(bz, BAR_I['tip'], Z['barrel']); mc(LAY['C'], CEN_PI['tip'], Z['centre_p']); mc(LAY['C'], CEN_WI['tip'], Z['centre_w'])
mc(LAY['T'], THI_WI['tip'], Z['third_w']); mc(LAY['T'], THI_PI['tip'], Z['third_p'])
mc(LAY['F'], FOU_PI['tip'], Z['fourth_p']); mc(LAY['F'], FOU_WI['tip'], Z['fourth_w'])
FORK_REACH = max(np.hypot(x - esc.P[0], y - esc.P[1]) for gg in [fork_2d(), STONES['entry'][0], STONES['exit'][0]]
                 for x, y in np.asarray(gg.exterior.coords))
mc(E, ESC_PI['tip'], Z['escape_p']); mc(E, esc.R + 0.2, Z['escape_w']); mc(PV, FORK_REACH + 1.0, (Z['stones'][0], Z['fork'][1]))
mc(B, 9.5, (Z['pin'][0], Z['pin'][1])); mc(B, 43.0, (Z['balance'][0], Z['hspring'][1]))
for a in ['Bz', 'C', 'T', 'F', 'E', 'B']:
    mc(LAY[a], 2.6, (0, BRIDGE_Z))
mc(PV, 2.6, (0, Z['pcock'][0])); mc(bz, TUBE_R + 0.3, (Z['barrel'][1], TOP))


def clear(p, r, z0, z1, extra=1.5, skip=None):
    for c, rr, a, b in moving_circles:
        if skip is not None and np.allclose(c, skip):
            continue
        if b > z0 and a < z1 and np.linalg.norm(p - c) < r + rr + extra:
            return False
    return True


def pick_post(target, z1, avoid=(), near=None, rmax=112.0):
    """Find a post position close to `near` (or target) that is clear of everything below z1."""
    best = None
    near = target if near is None else near
    for rr in np.arange(30, rmax, 2.0):
        for a in np.linspace(0, 2*math.pi, 180, endpoint=False):
            p = np.array([rr*math.cos(a), rr*math.sin(a)])
            if not clear(p, POST_R, 0, z1):
                continue
            if any(np.linalg.norm(p - q) < 2*POST_R + 3 for q in avoid):
                continue
            d = np.linalg.norm(p - near)
            if best is None or d < best[0]:
                best = (d, p)
    return best[1]


posts = []
# bridges: (name, arbors covered, foot targets as directions)
STUD_W = np.array(place(Point(*hairspring_2d(1.0, I=I_BAL, f=1.0)[2]), B).coords[0])
bridge_defs = [('balance_cock', ['B'], [B + 34*(B/np.linalg.norm(B))]),
               ('barrel_bridge', ['Bz', 'K'], [bz + 30*rad + 25*np.array([-rad[1], rad[0]]), bz + 34*rad - 30*np.array([-rad[1], rad[0]])]),  # extended under the click below
               ('train_bridge', ['C', 'T', 'F'], [np.array([-60, 50.0]), np.array([-30, -40.0])]),
               ('escape_bridge', ['E'], [E + 22*(E/np.linalg.norm(E)) + 12*np.array([0, 1.0]), E + 20*(E/np.linalg.norm(E)) - 14*np.array([0, 1.0])])]
bridges = {}
taken = None
for name, arbs, feet in bridge_defs:
    fp = [pick_post(f, BRIDGE_Z, avoid=posts, near=f) for f in feet]
    posts += fp
    shape = unary_union([disk(9.0 if a != 'K' else 10.0, *LAY[a]) for a in arbs] +
                        [capsule(LAY[a], f, 12.0 if name != 'balance_cock' else 16.0) for a in arbs for f in fp] +
                        [disk(8.0, *f) for f in fp] +
                        ([capsule(LAY[arbs[i]], LAY[arbs[i+1]], 12.0) for i in range(len(arbs) - 1)] if name == 'train_bridge' else []) +
                        ([capsule(B, STUD_W, 10.0), disk(6.5, *STUD_W)] if name == 'balance_cock' else []) +
                        ([capsule(bz, Q, 12.0), disk(7.0, *Q), capsule(Q, STOP, 8.0), disk(5.0, *STOP)] if name == 'barrel_bridge' else []))
    if taken is not None:                       # keep a 1.5 mm gap to bridges already drawn
        shape = shape.difference(taken.buffer(1.5))
        shape = max(shape.geoms, key=lambda g: g.area) if hasattr(shape, 'geoms') else shape
    taken = shape if taken is None else taken.union(shape)
    bridges[name] = (shape, fp, arbs)

# pallet cock (low bridge over the fork) on two short posts
pc_feet = []
for f in [PV + 16*np.array([-(B - PV)[1], (B - PV)[0]])/35, PV - 16*np.array([-(B - PV)[1], (B - PV)[0]])/35]:
    pc_feet.append(pick_post(f, Z['pcock'][0], avoid=posts + pc_feet, near=f))
pcock_shape = unary_union([disk(7.0, *PV)] + [capsule(PV, f, 9.0) for f in pc_feet] + [disk(6.5, *f) for f in pc_feet])

# banking posts
bank = [esc.rot(p, 0) for p in banking_points()]
bank_world = [np.array(esc_local_to_world(Point(*p)).coords[0]) for p in bank]


def bridge_mesh(shape, z0, z1, arbs, feet, bearing_side='under'):
    m = ext(shape, z0, z1)
    for a in arbs:
        c = LAY[a]
        if a == 'Bz':    # the barrel tube turns slowly in a plain hole (no bearing)
            m = m - cyl(TUBE_R + 0.25, z0 - 1, z1 + 1, *c)
        elif a == 'K':   # cantilevered winding arbor: one bearing in each face, a web between them
            m = (m - cyl(BEARING_D/2, z0 - 1, z0 + BEARING_H, *c) - cyl(BEARING_D/2, z1 - BEARING_H, z1 + 1, *c)
                 - cyl(BEAR_RELIEF/2, z0 - 1, z1 + 1, *c))
        else:
            m = m - cyl(BEARING_D/2, z0 - 1, z0 + BEARING_H, *c) - cyl(BEAR_RELIEF/2, z0 - 1, z1 + 1, *c)
    for f in feet:
        m = m - cyl(M3_CLEAR/2, z0 - 1, z1 + 1, *f) - cyl(M3_HEAD/2, z1 - 2.2, z1 + 1, *f)
    return m


for name, (shape, fp, arbs) in bridges.items():
    m = bridge_mesh(shape, BRIDGE_Z, TOP, arbs, fp)
    if name == 'barrel_bridge':
        boss = cyl(4.0, TOP - 0.01, W0, *Q)                         # the click rests on this boss
        post = cyl(STOP_R, TOP - 0.01, W0 + 3.5, *STOP)               # the click's spring arm presses on this post
        m = (m + boss + post) - cyl(M3_PILOT/2, TOP - 6, W0 + 1, *Q)
    if name == 'balance_cock':     # hairspring stud hanging under the cock
        stud = cyl(4.0, Z['hspring'][0] - 0.2, BRIDGE_Z + 0.01, *(B + (HS_TAB - 0) if False else place(Point(*HS_TAB), B).coords[0]))
        sp = np.array(place(Point(*HS_TAB), B).coords[0])
        stud = cyl(4.2, Z['hspring'][1] + 0.05, BRIDGE_Z + 0.01, *sp)
        m = (m + stud) - cyl(M3_CLEAR/2, Z['hspring'][1] - 0.5, TOP + 1, *sp) - cyl(M3_HEAD/2, TOP - 1.2, TOP + 1, *sp)
        STUD_SEAT = TOP - 1.2
        LAY['STUD'] = sp
    note = {'balance_cock': 'Balance cock, with the hairspring stud underneath. Print top-face down.',
            'barrel_bridge': 'Bridge. Print bottom-face down: the click boss and spring post stand on its top face.'}.get(name, 'Bridge. Print top-face down.')
    add(name, m, material='PLA', moving=False, note=note, flip=name != 'barrel_bridge')

pc = ext(pcock_shape, *Z['pcock'])
pc = pc - cyl(BEARING_D/2, Z['pcock'][0] - 1, Z['pcock'][0] + BEARING_H, *PV) - cyl(BEAR_RELIEF/2, Z['pcock'][0] - 1, Z['pcock'][1] + 1, *PV)
for f in pc_feet:
    pc = pc - cyl(M3_CLEAR/2, Z['pcock'][0] - 1, Z['pcock'][1] + 1, *f) - cyl(M3_HEAD/2, Z['pcock'][1] - 1.8, Z['pcock'][1] + 1, *f)
add('pallet_cock', pc, material='PLA', moving=False, note='Pallet cock: the small bridge holding the top of the pallet-fork arbor.', flip=True)

# main plate with integral posts
plate = cyl(PLATE_R, -PLATE_T, 0)
for a in ['Bz', 'C', 'T', 'F', 'E', 'PV', 'B']:
    c = LAY[a]
    plate = plate - cyl(BEARING_D/2, -BEARING_H, 1, *c) - cyl(BEAR_RELIEF/2, -PLATE_T - 1, 1, *c)
post_ms = []
for p in posts:
    post_ms.append(cyl(POST_R, -0.01, BRIDGE_Z, *p) - cyl(M3_PILOT/2, BRIDGE_Z - 14, BRIDGE_Z + 1, *p))
for p in pc_feet:
    post_ms.append(cyl(POST_R, -0.01, Z['pcock'][0], *p) - cyl(M3_PILOT/2, Z['pcock'][0] - 12, Z['pcock'][0] + 1, *p))
for p in bank_world:
    post_ms.append(cyl(1.6, -0.01, Z['fork'][1], *p))
plate = union([plate] + post_ms)
# screw heads (button head), modelled so every clearance check sees them
def screw_head(name, xy, z_seat, length):
    # head plus a 2.5 mm core for the shank (the thread crests, 3.0 mm, cut into the 2.6-2.7 mm pilot by design)
    m = cyl(HEAD_D/2, z_seat, z_seat + HEAD_H, *xy) + cyl(1.25, z_seat - length, z_seat + 0.01, *xy)
    parts['screw_' + name] = dict(mesh=m, arbor=None, material='steel', qty=1, moving=False,
                                  flip=False, note='M3x%d button head' % length, hardware=True, length=length, seat=z_seat, xy=np.asarray(xy))


for name, (shape, fp, arbs) in bridges.items():
    for i, f in enumerate(fp):
        screw_head('%s_%d' % (name, i), f, TOP - 2.2, 12)
for i, f in enumerate(pc_feet):
    screw_head('pallet_cock_%d' % i, f, Z['pcock'][1] - 1.8, 10)
screw_head('click_pivot', Q, W0 + 3.5, 10)
screw_head('hairspring_stud', LAY['STUD'], STUD_SEAT, 8)
add('main_plate', plate, material='PLA', moving=False,
    note='Main plate with the bridge posts and the two banking pins printed in. Print as is, bottom face down.')

# spacers (collars) on each arbor: fill the gaps between parts and bearings
arbor_items = {}
for nm, p in parts.items():
    if p['arbor'] and p['moving'] and p['arbor'] != 'K' and not p.get('hardware'):
        bb = p['mesh'].bounding_box()
        z_lo = Z['fork'][0] if nm == 'pallet_fork' else bb[2]     # the fork's hub, not its stones, sits on the spacer
        arbor_items.setdefault(p['arbor'], []).append((z_lo, bb[5], nm))
tops = {a: BRIDGE_Z for a in ['Bz', 'C', 'T', 'F', 'E', 'B']}
tops['PV'] = Z['pcock'][0]
spacers = []
for a, items in arbor_items.items():
    items = sorted([it for it in items if it[0] < tops[a]])
    z = 0.0 + ENDSHAKE/2
    for z0, z1, nm in items:
        if z0 - z > 0.6:
            spacers.append((a, z, z0))
        z = max(z, z1)
    if z < tops[a] and tops[a] - ENDSHAKE/2 - z > 0.3:
        spacers.append((a, z, tops[a] - ENDSHAKE/2))
spacer_list = []
for i, (a, z0, z1) in enumerate(spacers):
    r_out = 2.4
    lo = z0 < ENDSHAKE/2 + 0.01                        # bottom end sits on the plate bearing
    hi = z1 > tops[a] - ENDSHAKE/2 - 0.01               # top end meets the bridge or cock bearing
    m = bearing_tube(r_out, ROD_HOLE_PRESS/2 + 0.1, z0, z1, *LAY[a], lo=lo, hi=hi)
    nm = 'spacer_%s_%d' % ({'Bz': 'barrel', 'C': 'centre', 'T': 'third', 'F': 'fourth', 'E': 'escape', 'PV': 'pallet', 'B': 'balance'}[a], i)
    assert not (lo and hi), nm
    add(nm, m, arbor=a, flip=lo,        # the narrow bearing end always prints facing up
        note='Spacer collar %.1f mm long.%s' % (z1 - z0, ' Narrow end goes %s, against the bearing.' % ('down' if lo else 'up') if (lo or hi) else ''))
    spacer_list.append((nm, round(z1 - z0, 1)))

# steel rods (hardware, checked for collisions but not exported)
ROD_SPAN = dict(Bz=(-2.6, W1 + 2.0), C=(-2.6, HANDS['centre'][1]), T=(-2.6, TOP), F=(-2.6, HANDS['seconds'][1]), E=(-2.6, TOP),
                PV=(-2.6, Z['pcock'][1]), B=(-2.6, TOP), K=(BRIDGE_Z - 0.8, W1 + 15.5))
for a, (z0, z1) in ROD_SPAN.items():
    parts['rod_' + a] = dict(mesh=cyl(1.5, z0, z1, *LAY[a]), arbor=a, material='steel', qty=1, moving=True, flip=False,
                             note='3 mm steel rod', hardware=True)

# fit test
# top row: bearing pockets around BEARING_D; bottom row: rod holes around the press fit, the spacers' slide fit and
# the screw clearance. A notch in each long edge points at the size the parts are made with.
FIT_POCKETS = [BEARING_D - 0.1, BEARING_D, BEARING_D + 0.1, BEARING_D + 0.2]
FIT_HOLES = [ROD_HOLE_PRESS - 0.1, ROD_HOLE_PRESS, ROD_HOLE_PRESS + 0.1, ROD_HOLE_PRESS + 0.2, M3_CLEAR]
fx = lambda i: 8 + i*13.0
ft = ext(Polygon([(0, 0), (66, 0), (66, 17), (0, 17)]), 0, 5)
for i, d in enumerate(FIT_POCKETS):
    ft = ft - cyl(d/2, 5 - BEARING_H, 6, fx(i), 5)
for i, d in enumerate(FIT_HOLES):
    ft = ft - cyl(d/2, -1, 6, fx(i), 12.5)
for x, y, s_ in [(fx(FIT_POCKETS.index(BEARING_D)), 0, 1), (fx(FIT_HOLES.index(ROD_HOLE_PRESS)), 17, -1)]:
    ft = ft - ext(Polygon([(x - 1.2, y - s_*0.01), (x + 1.2, y - s_*0.01), (x, y + s_*1.3)]), -1, 6)
parts['fit_test'] = dict(mesh=ft, arbor=None, material='PLA', qty=1, moving=False, flip=False,
                         note='Print first. Top row: bearing pockets %s mm. Bottom row: rod holes %s mm. The notches point at the sizes the parts use.' % (
                             ', '.join('%.2f' % d for d in FIT_POCKETS), ', '.join('%.2f' % d for d in FIT_HOLES)))

# ---------------------------------------------------------------- checks
print('Balance inertia %.2e kg m2' % I_BAL)
print('Pallet fork reach %.1f mm' % FORK_REACH)
for t in (0.85, 1.0, 1.15):
    print('  hairspring %.2f mm, %.1f turns -> %.2f Hz' % (t, HS_TURNS, hairspring_freq(t, HS_TURNS, I_BAL)))

print('Escapement: assembly pose has the tooth %.3f mm from the entry stone (mid-impulse); full cycle in deep_check.py'
      % affinity.rotate(esc.wheel_poly(), W_POSE, origin=(0, 0)).distance(STONES['entry'][0]))

names = [n for n in parts if n not in ('fit_test', 'hairspring_0.85', 'hairspring_1.15')]
HW = [n for n in parts if parts[n].get('hardware')]
clashes = []
for i, a in enumerate(names):
    for b in names[i+1:]:
        pa, pb = parts[a], parts[b]
        if pa['arbor'] and pa['arbor'] == pb['arbor']:
            continue
        inter = pa['mesh'] ^ pb['mesh']
        v = inter.volume()
        if v > 0.05:
            clashes.append((a, b, round(v, 2)))
print('Collisions between parts (mm3):', clashes if clashes else 'none')
gaps = []
for i, a in enumerate(names):
    for b in names[i+1:]:
        pa, pb = parts[a], parts[b]
        if pa['arbor'] and pa['arbor'] == pb['arbor']:
            continue
        if not (pa['moving'] or pb['moving']):
            continue
        g = pa['mesh'].min_gap(pb['mesh'], 3.0)
        if g < 0.6:
            gaps.append((a, b, round(g, 2)))
print('Moving parts closer than 0.6 mm:', gaps if gaps else 'none')

# ---------------------------------------------------------------- export
COLORS = dict(main_plate=(205, 208, 214), barrel=(214, 180, 98), ratchet_wheel=(190, 196, 204), crown_wheel_knob=(190, 196, 204),
              pallet_fork=(150, 156, 166), escape_wheel=(160, 166, 176), balance_wheel=(214, 170, 104), balance_roller=(160, 166, 176),
              click=(180, 186, 194), click_spring=(80, 110, 200), seconds_hand=(50, 80, 190), centre_hand=(50, 80, 190))
scene = trimesh.Scene()
manifest = []
for n, p in parts.items():
    if p.get('hardware'):
        continue
    mg = p['mesh'].to_mesh()
    tm = trimesh.Trimesh(vertices=np.asarray(mg.vert_properties)[:, :3], faces=np.asarray(mg.tri_verts), process=True)
    if n not in ('fit_test', 'hairspring_0.85', 'hairspring_1.15'):
        col = COLORS.get(n, (214, 180, 98) if any(k in n for k in ('wheel', 'barrel')) else (200, 160, 90) if 'hairspring' in n else (226, 229, 233) if 'bridge' in n or 'cock' in n else (150, 156, 166))
        t2 = tm.copy(); t2.visual.face_colors = list(col) + [255]
        scene.add_geometry(t2, node_name=n)
    pm = tm.copy()
    if p['flip']:
        pm.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    b0 = pm.bounds
    pm.apply_translation([-(b0[0][0] + b0[1][0])/2, -(b0[0][1] + b0[1][1])/2, -b0[0][2]])
    pm.export(os.path.join(OUT, n + '.stl'))
    ext_ = pm.bounds[1] - pm.bounds[0]
    manifest.append(dict(name=n, material=p['material'], qty=p['qty'], size_mm=[round(float(x), 1) for x in ext_],
                         fits_bed=bool(ext_[0] <= 256 and ext_[1] <= 256 and ext_[2] <= 256), note=p['note'],
                         volume_cm3=round(float(p['mesh'].volume())/1000, 1)))
scene.export(os.path.join(OUT, '..', 'assembly.glb'))
rods = {}
for a in ['Bz', 'C', 'T', 'F', 'E', 'PV', 'B']:
    top = dict(Bz=W1 + 2.0, C=HANDS['centre'][1], F=HANDS['seconds'][1], PV=Z['pcock'][1]).get(a, TOP)
    rods[a] = round(top + BEARING_H, 1)
rods['K'] = round(W1 + 15.5 - (BRIDGE_Z - 0.8), 1)
json.dump(dict(parts=manifest, rods=rods, spacers=spacer_list, fit=dict(pockets=FIT_POCKETS, holes=FIT_HOLES, pocket=BEARING_D, press=ROD_HOLE_PRESS, slide=ROD_HOLE_PRESS + 0.2, screw=M3_CLEAR), layout={k: [round(float(x), 2) for x in v] for k, v in LAY.items()},
               bearings=7 + 5 + 1 + 2, hairspring_turns=round(HS_TURNS, 2),
               freq={str(t): round(hairspring_freq(t, HS_TURNS, I_BAL), 2) for t in (0.85, 1.0, 1.15)}),
          open(os.path.join(HERE, '..', 'parts.json'), 'w'), indent=1)
print('Exported %d parts to %s' % (len(manifest), os.path.abspath(OUT)))
for m in manifest:
    print('  %-22s %-5s %s%s' % (m['name'], m['material'], m['size_mm'], '' if m['fits_bed'] else '  TOO BIG'))
