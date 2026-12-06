"""Deep check of the demonstrator: everything audit.py does not cover.

  1. kinematics   - which way and how fast every arbor turns
  2. gear meshes  - each pair turned through a full tooth: backlash, transmission error, binding,
                    also with the centres 0.15 mm closer / further and with teeth printed 0.1 mm fat
  3. clearances   - every rotating part swept through a full turn (the fork through its swing)
                    against every other part, with the arbors lifted and dropped by their end play
  4. escapement   - a full tick-tock with the real wheel and stone outlines: lock, impulse, drop,
                    where each tooth lands, draw; nominal and as-printed (rounded corners, +-0.1 mm)
  5. impulse pin  - the balance driving the fork: entry into the notch, lift angle, exit
  6. hairspring   - coil gaps when wound and unwound
  7. printability - every STL sliced layer by layer: unsupported overhangs, thin walls, bed contact
  8. torque       - what it takes at the knob to keep the balance swinging, and tooth stresses
  9. hardware     - counts derived from the model
Writes ../deep_check.json (used by the explainer page) and prints a report.
"""
import contextlib, io, json, math, os, runpy, sys, time
import numpy as np
import manifold3d as mf
import trimesh
from shapely.geometry import Point, Polygon, MultiPolygon, LineString, box
from shapely.ops import nearest_points, unary_union
from shapely import affinity

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
T0 = time.time()
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path('build.py')
import escapement as esc

P = g['parts']; Z = g['Z']; LAY = g['LAY']; DIRS = g['DIRS']
ENDSHAKE = g['ENDSHAKE']
OUT = {}
FAILS, WARNS = [], []


def note(kind, msg):
    (FAILS if kind == 'fail' else WARNS).append(msg)
    print('   %s: %s' % (kind.upper(), msg))


def head(t):
    print('\n' + t + '\n' + '-'*len(t))


# =========================================================== 1. kinematics
head('1. Kinematics')
f_bal = g['hairspring_freq'](1.0, g['HS_TURNS'], g['I_BAL'])
ticks = 2*f_bal                              # one tick per half swing
esc_rev = 15/ticks                           # 15 teeth, one tooth per two ticks... (24 deg per full swing)
esc_rev = (360/12.0)/ticks                   # the wheel advances 12 deg per tick
TRAIN = [('E', 'escape wheel', 1.0), ('F', 'fourth wheel (seconds hand)', 12/48), ('T', 'third wheel', 12/48*12/48),
         ('C', 'centre wheel (centre hand)', 12/48*12/48*12/54), ('Bz', 'barrel / ratchet', 12/48*12/48*12/54*15/60),
         ('K', 'winding knob', 12/48*12/48*12/54*15/60*48/24)]
kin = []
for a, name, ratio in TRAIN:
    period = esc_rev/ratio
    kin.append(dict(arbor=a, name=name, dir='clockwise' if DIRS[a] < 0 else 'anticlockwise', period_s=period))
    print('   %-30s %-14s one turn every %s' % (name, kin[-1]['dir'], ('%.1f s' % period) if period < 120 else ('%.1f min' % (period/60))))
MESH_PAIRS = [('Bz', 'C'), ('C', 'T'), ('T', 'F'), ('F', 'E'), ('K', 'Bz')]
for a, b in MESH_PAIRS:
    if DIRS[a] == DIRS[b]:
        note('fail', 'arbors %s and %s mesh but turn the same way' % (a, b))
if DIRS['C'] > 0 or DIRS['F'] > 0:
    note('fail', 'a hand turns anticlockwise')
print('   balance %.3f Hz -> %.2f ticks per second; seconds hand %.1f s per turn' % (f_bal, ticks, kin[1]['period_s']))
OUT['kinematics'] = dict(freq=f_bal, ticks_per_s=ticks, arbors=kin)


# =========================================================== 2. gear meshes
head('2. Gear meshes (one full tooth of the driver, 48 steps)')


def overlaps(a, b):
    return a.intersects(b) and a.intersection(b).area > 1e-5


def mesh_sweep(Wd, Nd, Pf, Nf, cd, m, fat=0.0, steps=48):
    """Driver at the origin turning anticlockwise, follower at (cd, 0). Returns per-step driven angle and free play."""
    if fat:
        Wd, Pf = Wd.buffer(fat), Pf.buffer(fat)
    rd = Nd*m/2
    pp = (rd*cd/(Nd*m/2 + Nf*m/2), 0)
    win = Point(pp).buffer(5*m + 3)
    ratio = Nd/Nf
    pitch_f = 360/Nf

    def drv(th):
        return affinity.rotate(Wd, th, origin=(0, 0)).intersection(win)

    def fol(ph):
        return affinity.translate(affinity.rotate(Pf, ph, origin=(0, 0)), cd, 0).intersection(win)

    # starting phase: the follower angle (within one pitch) with the most free play
    d0 = drv(0)
    best = None
    for ph in np.linspace(0, pitch_f, 121)[:-1]:
        if not overlaps(d0, fol(ph)):
            dd = d0.distance(fol(ph))
            if best is None or dd > best[0]:
                best = (dd, ph)
    if best is None:
        return dict(bind=True)
    ph_mid = best[1]
    out = []
    for i in range(steps + 1):
        th = i/steps*360/Nd
        d = drv(th)
        guess = ph_mid - (th - (out[-1][0] if out else 0))*ratio if out else ph_mid
        if overlaps(d, fol(guess)):
            # try to find any free angle nearby
            free = [ph for ph in np.linspace(guess - pitch_f/2, guess + pitch_f/2, 241) if not overlaps(d, fol(ph))]
            if not free:
                return dict(bind=True, at=th)
            guess = min(free, key=lambda ph: abs(ph - guess))

        def edge(direction):
            lo, step = guess, 0.02*direction
            hi = lo + step
            while not overlaps(d, fol(hi)):
                lo, hi = hi, hi + step
                if abs(hi - guess) > pitch_f:
                    return None
            for _ in range(22):
                mid = (lo + hi)/2
                if overlaps(d, fol(mid)):
                    hi = mid
                else:
                    lo = mid
            return lo
        up, dn = edge(+1), edge(-1)
        if up is None or dn is None:
            return dict(bind=False, lost=True, at=th)
        out.append((th, up, dn))
        ph_mid = (up + dn)/2
    th = np.array([o[0] for o in out]); up = np.array([o[1] for o in out]); dn = np.array([o[2] for o in out])
    # driver anticlockwise pushes the follower clockwise: the driven flank is at the follower's upper limit
    te = (up - up[0]) + th*ratio
    play_mm = np.radians(up - dn)*Nf*m/2
    return dict(bind=False, te_pp_deg=float(te.max() - te.min()), te_pct_pitch=float((te.max() - te.min())/pitch_f*100),
                play_min_mm=float(play_mm.min()), play_max_mm=float(play_mm.max()),
                curve=[[round(float(a), 3), round(float(b), 4)] for a, b in zip(th, te)])


GP = [('barrel -> centre pinion', g['BAR_W'], 60, g['CEN_P'], 15, 1.5, 'Bz', 'C'),
      ('centre wheel -> third pinion', g['CEN_W'], 54, g['THI_P'], 12, 1.25, 'C', 'T'),
      ('third wheel -> fourth pinion', g['THI_W'], 48, g['FOU_P'], 12, 1.25, 'T', 'F'),
      ('fourth wheel -> escape pinion', g['FOU_W'], 48, g['ESC_P'], 12, 1.25, 'F', 'E'),
      ('crown wheel (knob) -> ratchet', g['CRN_W'], 24, g['RAT_W'], 48, 1.25, 'K', 'Bz')]
meshes = []
for name, Wd, Nd, Pf, Nf, m, a, b in GP:
    cd = float(np.linalg.norm(LAY[a] - LAY[b]))
    row = dict(name=name, cd=cd, module=m)
    for tag, dcd, fat in [('nominal', 0, 0), ('centres 0.15 closer', -0.15, 0), ('centres 0.15 apart', 0.15, 0), ('teeth 0.1 fat', 0, 0.1)]:
        r = mesh_sweep(Wd, Nd, Pf, Nf, cd + dcd, m, fat)
        row[tag] = r
        if r.get('bind'):
            txt = 'BINDS'
            note('fail' if tag == 'nominal' else 'warn', '%s binds when %s' % (name, tag))
        elif r.get('lost'):
            txt = 'loses contact'
            note('fail' if tag == 'nominal' else 'warn', '%s loses contact when %s' % (name, tag))
        else:
            txt = 'play %.2f-%.2f mm, smoothness error %.2f deg (%.0f%% of a tooth)' % (r['play_min_mm'], r['play_max_mm'], r['te_pp_deg'], r['te_pct_pitch'])
            if tag == 'nominal' and r['te_pct_pitch'] > 10:
                note('warn', '%s: transmission error %.0f%% of a tooth' % (name, r['te_pct_pitch']))
        print('   %-32s %-20s %s' % (name if tag == 'nominal' else '', tag, txt))
    meshes.append(row)
OUT['meshes'] = meshes


# =========================================================== 3. clearances
head('3. Clearances: every rotating part swept through a full turn, arbors shifted by their end play')
SKIP = {'fit_test', 'hairspring_0.85', 'hairspring_1.15'}


def profile(mesh, c, dz=0.4):
    """Solid of revolution of `mesh` about c: list of (z0, z1, r_in, r_out)."""
    v = mesh.to_mesh().vert_properties[:, :3]
    zs = sorted(set(np.round(v[:, 2], 3)))
    cuts = []
    for z0, z1 in zip(zs[:-1], zs[1:]):
        n = max(1, int(math.ceil((z1 - z0)/dz)))
        cuts += [(z0 + (z1 - z0)*i/n, z0 + (z1 - z0)*(i + 1)/n) for i in range(n)]
    slabs = []
    cp = Point(*c)
    for z0, z1 in cuts:
        ro, ri = 0, 1e9
        for zz in (z0 + 0.002, z1 - 0.002):
            polys = mesh.slice(zz).to_polygons()
            if not polys:
                continue
            pts = np.vstack(polys)
            ro = max(ro, float(np.max(np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1]))))
            sec = unary_union([Polygon(p).buffer(0) for p in polys if len(p) > 2])
            ri = min(ri, 0.0 if sec.contains(cp) else sec.distance(cp))
        if ro > 0:
            slabs.append((z0, z1, ri, ro))
    # merge equal neighbours
    merged = []
    for s in slabs:
        if merged and abs(merged[-1][2] - s[2]) < 0.05 and abs(merged[-1][3] - s[3]) < 0.05 and abs(merged[-1][1] - s[0]) < 1e-6:
            merged[-1] = (merged[-1][0], s[1], min(merged[-1][2], s[2]), max(merged[-1][3], s[3]))
        else:
            merged.append(s)
    return merged


def revolve(slabs, c):
    ms = []
    for z0, z1, ri, ro in slabs:
        t = mf.Manifold.cylinder(z1 - z0, ro, ro, 96).translate([c[0], c[1], z0])
        if ri > 0.05:
            t = t - mf.Manifold.cylinder(z1 - z0 + 0.2, ri, ri, 96).translate([c[0], c[1], z0 - 0.1])
        ms.append(t)
    return mf.Manifold.batch_boolean(ms, mf.OpType.Add)


rot_parts = {n: p for n, p in P.items() if p.get('moving') and p.get('arbor') and n not in SKIP
             and n not in ('pallet_fork', 'hairspring_1.0') and not n.startswith('spacer_pallet') and n != 'rod_PV'}
static = {n: p for n, p in P.items() if not p.get('moving') and n not in SKIP}
static['click'] = P['click']
PROF, REV = {}, {}
for n, p in rot_parts.items():
    c = LAY[p['arbor']]
    PROF[n] = profile(p['mesh'], c)
    REV[n] = revolve(PROF[n], c)
# the fork swings +-(half lift + run) about its arbor: union of copies across the swing
amax = esc.HALF_LIFT + esc.RUN
PV = LAY['PV']
fork_parts = [n for n in P if n == 'pallet_fork' or n.startswith('spacer_pallet') or n == 'rod_PV']


def rot_about(m, deg, c):
    return m.translate([-c[0], -c[1], 0]).rotate([0, 0, deg]).translate([c[0], c[1], 0])


fork_sweep = mf.Manifold.batch_boolean([rot_about(P['pallet_fork']['mesh'], a, PV) for a in np.linspace(-amax, amax, 13)], mf.OpType.Add)
REV['pallet_fork (swing)'] = fork_sweep
ARB = {n: P[n]['arbor'] for n in rot_parts}
ARB['pallet_fork (swing)'] = 'PV'
for n in fork_parts:
    if n != 'pallet_fork':
        ARB[n] = 'PV'
        REV[n] = P[n]['mesh']
# hairspring: its coils stay inside r_out + 1.5 while breathing; the tab is fixed to the stud
hs_body = revolve([(Z['hspring'][0], Z['hspring'][1], 0.0, 27.5 + 0.5 + 1.5)], LAY['B'])
REV['hairspring coils (breathing)'] = hs_body
ARB['hairspring coils (breathing)'] = 'B'

# intended interactions: gear teeth, escapement, impulse pin/fork, ratchet/click, hairspring tab/stud
INTENDED = {('pallet_fork (swing)', 'main_plate'), ('barrel', 'barrel_bridge'), ('ratchet_wheel', 'barrel_bridge'),
            ('barrel', 'centre_wheel'), ('centre_wheel', 'third_wheel'), ('third_wheel', 'fourth_wheel'),
            ('fourth_wheel', 'escape_wheel'), ('ratchet_wheel', 'crown_wheel_knob'), ('escape_wheel', 'pallet_fork (swing)'),
            ('impulse_pin', 'pallet_fork (swing)'), ('ratchet_wheel', 'click')}


def intended(a, b):
    return (a, b) in INTENDED or (b, a) in INTENDED


def zband_overlap(a, b):
    ba, bb = a.bounding_box(), b.bounding_box()
    return not (ba[3] < bb[0] or bb[3] < ba[0] or ba[4] < bb[1] or bb[4] < ba[1] or ba[5] < bb[2] or bb[5] < ba[2])


rows = []
names = list(REV)
LIM = 3.0
for i, a in enumerate(names):
    # against static parts
    for s, sp in static.items():
        if intended(a, s):
            continue
        if a == 'hairspring coils (breathing)' and s == 'balance_cock':
            continue      # the tab is screwed to the stud; coil-to-stud room is in section 6
        if not zband_overlap(REV[a].translate([0, 0, -1]), sp['mesh'].translate([0, 0, 0])) and not zband_overlap(REV[a].translate([0, 0, 1]), sp['mesh']):
            continue
        g0 = REV[a].min_gap(sp['mesh'], LIM)
        if g0 >= LIM:
            continue
        up = REV[a].translate([0, 0, ENDSHAKE/2]).min_gap(sp['mesh'], LIM)
        dn = REV[a].translate([0, 0, -ENDSHAKE/2]).min_gap(sp['mesh'], LIM)
        rows.append(dict(a=a, b=s, kind='moving/static', nominal=round(g0, 3), worst=round(min(up, dn), 3)))
    # against other rotating parts on other arbors
    for b in names[i+1:]:
        if ARB[a] == ARB[b] or intended(a, b):
            continue
        A, Bm = REV[a], REV[b]
        if not zband_overlap(A.translate([0, 0, -1]), Bm) and not zband_overlap(A.translate([0, 0, 1]), Bm):
            continue
        g0 = A.min_gap(Bm, LIM)
        if g0 >= LIM:
            continue
        ws = [A.translate([0, 0, s*ENDSHAKE/2]).min_gap(Bm.translate([0, 0, -s*ENDSHAKE/2]), LIM) for s in (1, -1)]
        rows.append(dict(a=a, b=b, kind='moving/moving', nominal=round(g0, 3), worst=round(min(ws), 3)))
rows.sort(key=lambda r: r['worst'])
for r in rows[:22]:
    flag = 'CLASH' if r['worst'] <= 0.001 else ('tight' if r['worst'] < 0.3 else '')
    print('   %-30s vs %-24s nominal %5.2f mm, worst case %5.2f mm %s' % (r['a'], r['b'], r['nominal'], r['worst'], flag))
    if r['worst'] <= 0.001:
        note('fail', '%s hits %s when swept through a turn (worst-case gap %.2f mm)' % (r['a'], r['b'], r['worst']))
    elif r['worst'] < 0.3:
        note('warn', '%s passes %s with only %.2f mm in the worst case' % (r['a'], r['b'], r['worst']))
print('   (%d pairs closer than %.0f mm checked; the rest have more room)' % (len(rows), LIM))
OUT['clearances'] = rows
OUT['profiles'] = {n: [[round(x, 2) for x in s] for s in v] for n, v in PROF.items()}


# =========================================================== 4. escapement
head('4. Escapement: two full beats with the real outlines (local frame, wheel turning clockwise)')
WHEEL0 = esc.wheel_poly()
ST0 = {k: g['STONES'][k][0] for k in ('entry', 'exit')}
FORK0 = g['fork_2d']()
Pl = esc.P.copy()
S = g['SIGN']
BANK = esc.HALF_LIFT + esc.RUN


def run_escapement(wheel, stones, pivot, dalpha=0.05):
    """The fork is swung banking to banking three times; at every step the wheel advances as far as the stones
    let it (or is pushed back, if a stone presses on it). Returns [(half, alpha, w, gap_entry, gap_exit)]."""
    wwin = Point(0, 0).buffer(esc.R + 2).intersection(Point(*pivot).buffer(20))
    wpose = lambda w: affinity.rotate(wheel, -w, origin=(0, 0)).intersection(wwin)
    spose = lambda a: [affinity.rotate(stones[k], a, origin=tuple(pivot)) for k in ('entry', 'exit')]
    hit = lambda w, ss: any(overlaps(wpose(w), x) for x in ss)

    def settle(a, w):
        ss = spose(a)
        if hit(w, ss):
            lo = w
            while hit(lo, ss):
                lo -= 0.05
                if w - lo > 8:
                    return None
            hi = lo + 0.05
        else:
            lo, hi = w, w + 0.05
            while not hit(hi, ss):
                lo, hi = hi, hi + 0.05
                if hi - w > 30:
                    return None
        for _ in range(18):
            mid = (lo + hi)/2
            lo, hi = (lo, mid) if hit(mid, ss) else (mid, hi)
        return lo
    tr = []
    w = settle(S*BANK, -2.0)
    if w is None:
        return None
    for half, (a0, a1) in enumerate([(S*BANK, -S*BANK), (-S*BANK, S*BANK), (S*BANK, -S*BANK)]):
        n = int(round(abs(a1 - a0)/dalpha))
        for i in range(n + 1):
            a = a0 + (a1 - a0)*i/n
            w = settle(a, w)
            if w is None:
                return None
            W = wpose(w)
            ss = spose(a)
            tr.append((half, a, w, W.distance(ss[0]), W.distance(ss[1])))
    return tr


def beats(tr):
    """Lock, recoil (draw), impulse, drop and landing for the two complete beats (halves 1 and 2)."""
    out = []
    for half in (1, 2):
        t = [x for x in tr if x[0] == half]
        w0 = t[0][2]
        ui = next((i for i, x in enumerate(t) if x[2] > w0 + 0.02), None)
        if ui is None:
            return None                                    # the wheel never moved: the escapement is stuck
        jumps = [(t[i][2] - t[i-1][2], i) for i in range(ui + 1, len(t))]
        drop, di = max(jumps)
        if drop < 0.5:
            return None                                    # no drop: the tooth never left the stone
        nxt = [x for x in tr if x[0] == half + 1] if half == 1 else None
        b = dict(lock_deg=abs(t[ui][1] - t[0][1]), recoil_deg=w0 - min(x[2] for x in t[:ui + 1]),
                 impulse_wheel_deg=t[di - 1][2] - t[ui - 1][2], impulse_fork_deg=abs(t[di - 1][1] - t[ui][1]), drop_deg=drop,
                 run_after_drop_deg=abs(t[-1][1] - t[di][1]), closest_pass_mm=min(max(x[3], x[4]) for x in t))
        out.append(b)
    # lock at the moment of landing = the next beat's lock minus the run that followed the landing
    out[0]['lock_at_landing_deg'] = out[1]['lock_deg'] - out[0]['run_after_drop_deg']
    out[1]['lock_at_landing_deg'] = out[0]['lock_deg'] - out[1]['run_after_drop_deg']   # by symmetry of the cycle
    return out


def printed(poly, r=0.2, grow=0.0):
    p = poly.buffer(-r, 16).buffer(r, 16) if r else poly
    return p.buffer(grow, 16) if grow else p


VARIANTS = [('as designed', 0.0, 0.0, 0.0), ('as printed (0.2 mm corner rounding)', 0.2, 0.0, 0.0),
            ('printed, parts 0.1 mm oversize', 0.2, 0.1, 0.0), ('printed, parts 0.15 mm oversize', 0.2, 0.15, 0.0),
            ('printed, parts 0.1 mm undersize', 0.2, -0.1, 0.0), ('printed, arbors 0.1 mm closer', 0.2, 0.0, -0.1),
            ('printed, arbors 0.1 mm apart', 0.2, 0.0, 0.1), ('printed, 0.1 oversize AND arbors 0.1 closer', 0.2, 0.1, -0.1),
            ('printed, 0.1 undersize AND arbors 0.1 apart', 0.2, -0.1, 0.1)]
escape = []
nominal_trace = None
for tag, r, grow, dcd in VARIANTS:
    wheel = printed(WHEEL0, r, grow)
    pivot = Pl + np.array([0, dcd])
    stones = {k: affinity.translate(printed(v, r, grow), 0, dcd) for k, v in ST0.items()}
    tr = run_escapement(wheel, stones, pivot)
    bt = beats(tr) if tr else None
    if not bt:
        print('   %-44s STOPS (the wheel jams or never releases)' % tag)
        note('fail' if tag == 'as designed' else 'warn', 'escapement stops: %s' % tag)
        escape.append(dict(variant=tag, ok=False))
        continue
    if tag == 'as designed':
        nominal_trace = tr
    escape.append(dict(variant=tag, ok=True, beats=bt))
    lock = min(b['lock_deg'] for b in bt); land = min(b['lock_at_landing_deg'] for b in bt)
    rec = min(b['recoil_deg'] for b in bt); drop = max(b['drop_deg'] for b in bt); cp = min(b['closest_pass_mm'] for b in bt)
    imp = min(b['impulse_wheel_deg'] for b in bt)
    print('   %-44s lock %.2f deg (%.2f when the tooth lands), draw recoil %.2f deg, impulse %.1f deg, drop %.1f deg, closest pass %.2f mm'
          % (tag, lock, land, rec, imp, drop, cp))
    if land < (0.3 if 'AND' in tag else 1.0):        # single errors need 1 deg; the two-error worst cases must still land on the lock
        note('fail' if tag == 'as designed' else 'warn', '%s: only %.2f deg of lock when a tooth lands' % (tag, land))
    if rec <= 0.01:
        note('warn', '%s: no draw' % tag)
    if cp < 0.05:
        note('warn', '%s: a tooth passes a stone with only %.2f mm' % (tag, cp))
OUT['escapement'] = escape
OUT['esc_trace'] = [[h, round(a, 3), round(w, 3)] for h, a, w, _, _ in nominal_trace if h > 0][::2] if nominal_trace else []


# =========================================================== 5. impulse pin and fork
head('5. Impulse pin and fork notch (steel pin, printed fork)')
B_l = Pl + np.array([0.0, esc.LEVER])
PIN_RAD = g['PIN_RAD']


def pin_sweep(fork_poly, start_alpha, th0, th1, unlock, dlever=0.0, dpin=0.0, dth=0.05):
    """One beat. The balance turns th0 -> th1; the fork starts on its banking at start_alpha.
    1. Unlocking: the pin pushes the fork (one side of the notch) until the fork has turned `unlock` degrees and the
       escape wheel lets go. If the pin would push it through the far banking, the movement jams.
    2. Impulse, drop and run: from then on the escape wheel (and after the drop its draw) drives the fork on towards
       the far banking, as far as the pin lets it (the other side of the notch pushes the pin along). The fork can only
       move forwards: if the pin would have to push it back, or hits it once it rests on its banking, the movement jams.
    Returns where the pin first touches and at what balance angle the fork comes to rest on its banking."""
    Bx = Pl + np.array([0.0, esc.LEVER + dlever])
    pc = lambda th: Bx + (esc.PIN_R + dpin)*np.array([math.sin(math.radians(th)), -math.cos(math.radians(th))])
    fork = lambda a: affinity.rotate(fork_poly, a, origin=tuple(Pl))
    end = -start_alpha
    d = np.sign(end - start_alpha)
    a, first, reached, phase = start_alpha, None, None, 1
    n = int(abs(th1 - th0)/dth)
    for i in range(n + 1):
        th = th0 + (th1 - th0)*i/n
        pin = Point(*pc(th)).buffer(PIN_RAD, 32)
        if phase == 1:
            if overlaps(fork(a), pin):
                first = th if first is None else first
                while overlaps(fork(a), pin):
                    a += 0.01*d
                    if (a - end)*d > 1e-9:
                        return dict(jam=True, theta=th, first=first, why='the pin pushes the fork through its banking')
            if first is not None and (a - start_alpha)*d >= unlock:
                phase = 2
            continue
        if overlaps(fork(a), pin):                          # the pin may push the fork forwards, never back
            while overlaps(fork(a), pin) and (end - a)*d > 1e-9:
                a += min(0.01, abs(end - a))*d
            if overlaps(fork(a), pin):
                return dict(jam=True, theta=th, first=first,
                            why='the pin hits the fork resting on its banking' if reached is not None else 'the pin forces the fork back')
        while (end - a)*d > 1e-9:                           # wheel and draw: on towards the banking as far as the pin allows
            na = a + min(0.01, abs(end - a))*d
            if overlaps(fork(na), pin):
                break
            a = na
        if reached is None and abs(a - end) < 1e-9:
            reached = th
    if reached is None:
        return dict(jam=True, theta=th1, first=first, why='the fork never reaches its banking')
    return dict(jam=False, first=first, reached=reached)


# lift angle: balance rotation during which the pin is in the notch, from the kinematics
pinres = []
locks = [b['lock_deg'] for v in escape if v['ok'] for b in v['beats']]
UNLOCKS = sorted({round(min(locks), 2), round(max(locks), 2)})       # the earliest and latest the wheel lets go
for tag, grow, dl, dp in [('as designed', 0, 0, 0), ('fork printed 0.15 mm oversize', 0.15, 0, 0), ('fork printed 0.1 mm undersize', -0.1, 0, 0),
                          ('fork 0.15 oversize, arbors 0.15 apart', 0.15, 0.15, 0), ('fork 0.15 oversize, arbors 0.15 closer', 0.15, -0.15, 0),
                          ('fork 0.15 oversize, pin 0.1 further out', 0.15, 0, 0.1), ('fork 0.15 oversize, pin 0.1 further in', 0.15, 0, -0.1)]:
    fp = FORK0.buffer(grow, 16) if grow else FORK0
    runs = [pin_sweep(fp, sa, t0, t1, u, dl, dp) for u in UNLOCKS for sa, t0, t1 in ((S*BANK, -90.0, 90.0), (-S*BANK, 90.0, -90.0))]
    bad = next((r for r in runs if r['jam']), None)
    ok = bad is None
    if ok:
        txt = 'pin meets the fork at balance %+.1f deg, fork comes to rest on its far banking at %+.1f deg, pin leaves freely' % (
            runs[0]['first'], runs[0]['reached'])
    else:
        txt = 'JAMS at balance %.1f deg: %s' % (bad['theta'], bad['why'])
    print('   %-40s %s' % (tag, txt))
    if not ok:
        note('fail' if tag == 'as designed' else 'warn', 'impulse pin jams: %s (%s)' % (tag, bad['why']))
    pinres.append(dict(variant=tag, ok=ok, first=runs[0].get('first'), reached=runs[0].get('reached')))
print('   (each case run both ways, with the wheel letting go after %s deg of fork travel)' % ' and '.join('%.2f' % u for u in UNLOCKS))
# fork knocked onto the wrong banking: the pin must be stopped by a horn, not slip past to the wrong side
Bw = Pl + np.array([0.0, esc.LEVER])
fw = affinity.rotate(FORK0, -S*BANK, origin=tuple(Pl))
stop_at = next((th/20 for th in range(-1800, 1801) if overlaps(fw, Point(*(Bw + esc.PIN_R*np.array([math.sin(math.radians(th/20)), -math.cos(math.radians(th/20))]))).buffer(PIN_RAD, 32))), None)
print('   fork knocked to the wrong side: the pin %s' % ('is stopped by a horn at balance %.1f deg (it cannot slip past; push the fork back)' % stop_at
                                                     if stop_at is not None else 'slips past the horn - no protection'))
if stop_at is None:
    note('warn', 'horns do not stop the pin when the fork is on the wrong side')
centred = lambda th: math.degrees(math.atan2(esc.PIN_R*math.sin(math.radians(th)), esc.LEVER - esc.PIN_R*math.cos(math.radians(th))))
th_e = next(t/100 for t in range(9000) if centred(t/100) >= BANK)
print('   lift angle (balance turn with the pin in the notch, banking to banking): %.1f deg; the balance must swing at least %.0f deg each way to unlock' % (2*th_e, th_e))
OUT['pin'] = dict(results=pinres, lift_angle=2*th_e, wrong_side_stopped=stop_at is not None, wrong_side_at=stop_at)
print('   no guard pin or safety roller: between ticks the fork is held on its banking by draw (recoil above), not by a guard.')


# =========================================================== 6. hairspring
head('6. Hairspring')
N = g['HS_TURNS']
pitch = (27.5 - 4.6)/N
res_hs = []
for t in (0.85, 1.0, 1.15):
    gap = pitch - t
    for amp in (180, 270, 330):
        d = pitch*(amp/360)/(N + amp/360)
        res_hs.append(dict(t=t, amp=amp, gap_rest=gap, gap_min=gap - d))
worst = min(res_hs, key=lambda r: r['gap_min'])
print('   %.2f turns, pitch %.2f mm. Gap between coils at rest %.2f mm (1.0 mm spring); smallest when wound 330 deg: %.2f mm (%.2f mm spring)' % (
    N, pitch, pitch - 1.0, worst['gap_min'], worst['t']))
if worst['gap_min'] < 1.0:
    note('warn', 'hairspring coils come within %.2f mm' % worst['gap_min'])
hs_k = g['PETG_E']*(Z['hspring'][1] - Z['hspring'][0])*1e-3*(1e-3)**3/(12*N*math.pi*(4.6 + 27.5)*1e-3)
print('   stiffness %.2e N m/rad; at 270 deg the spring pushes back with %.4f N m' % (hs_k, hs_k*math.radians(270)))
print('   vertical: balance top %.1f, coils %.1f-%.1f, cock %.1f -> %.1f mm below the coils, %.1f mm above' % (
    Z['balance'][1], Z['hspring'][0], Z['hspring'][1], g['BRIDGE_Z'], Z['hspring'][0] - Z['balance'][1], g['BRIDGE_Z'] - Z['hspring'][1]))
OUT['hairspring'] = dict(turns=N, pitch=pitch, k=hs_k, rows=res_hs)


# =========================================================== 7. printability
head('7. Printability: every STL sliced as it will be printed')
pdata = json.load(open(os.path.join(HERE, '..', 'page_data.json')))
KIND = {p['name']: p['kind'] for p in pdata['parts']}
LH = dict(gear=0.12, small=0.12, pawl=0.12, struct=0.20, spring=0.20)
pr_rows = []


def as_shapely(cs):
    polys = cs.to_polygons()
    if not polys:
        return Polygon()
    # even-odd: build with symmetric difference so holes come out right
    geom = Polygon()
    for p in polys:
        if len(p) > 2:
            geom = geom.symmetric_difference(Polygon(p).buffer(0))
    return geom


for fn in sorted(os.listdir(os.path.join(HERE, '..', 'stl'))):
    name = fn[:-4]
    tm = trimesh.load(os.path.join(HERE, '..', 'stl', fn), process=True)
    man = mf.Manifold(mf.Mesh(vert_properties=np.asarray(tm.vertices, np.float32), tri_verts=np.asarray(tm.faces, np.uint32)))
    zmin, zmax = tm.bounds[0][2], tm.bounds[1][2]
    h = LH.get(KIND.get(name, 'struct'), 0.2)
    zs = np.arange(zmin + h/2, zmax, h)
    prev = None
    reach, reach_z, thin_area, thin_z = 0.0, None, 0.0, None
    first = None
    for z in zs:
        L = as_shapely(man.slice(float(z)))
        if first is None:
            first = L.area
        if prev is not None and not L.is_empty:
            sup = prev.buffer(h*1.0 + 0.05, 8)           # 45 degrees: each layer may step out by one layer height
            un = L.difference(sup)
            if un.area > 0.05:
                for comp in getattr(un, 'geoms', [un]):
                    if comp.area < 0.05:
                        continue
                    rr = max(Point(xy).distance(prev) for xy in comp.exterior.coords)
                    # a bridge is held at both ends: its far edge is near support again
                    held = comp.buffer(0.3).intersection(prev.buffer(0.2).boundary).length
                    span_ok = held > 0.6*comp.length and rr < 6.0
                    if not span_ok and rr > reach:
                        reach, reach_z = rr, z - zmin
        if not L.is_empty:
            th = L.difference(L.buffer(-0.2, 8).buffer(0.2, 8))
            if th.area > thin_area:
                thin_area, thin_z = th.area, z - zmin
        prev = L
    height = zmax - zmin
    pr_rows.append(dict(part=name, layer=h, height=round(height, 2), bed_mm2=round(first or 0, 1), overhang_mm=round(reach, 2),
                        overhang_at=None if reach_z is None else round(reach_z, 2), thin_mm2=round(thin_area, 2), thin_at=None if thin_z is None else round(thin_z, 2), slender=round(height/max(1e-3, math.sqrt(first or 1)), 2)))
bad = [r for r in pr_rows if r['overhang_mm'] > 1.0]
for r in pr_rows:
    flag = []
    if r['overhang_mm'] > 1.0:
        flag.append('unsupported overhang %.1f mm at %.1f mm up' % (r['overhang_mm'], r['overhang_at']))
    if r['thin_mm2'] > 0.5:
        if r['part'].startswith(('spacer_', 'winding_collar')) and r['thin_at'] is not None and r['thin_at'] >= r['height'] - 0.7:
            flag.append('narrow bearing face on top (printed as one thin line, by design)')
        else:
            flag.append('features under 0.4 mm wide: %.1f mm2 at %.1f mm up' % (r['thin_mm2'], r['thin_at']))
            note('warn', '%s: features under 0.4 mm wide' % r['part'])
    if r['slender'] > 3.0:
        flag.append('tall and narrow: use a brim')
    print('   %-22s %4.1f mm tall, %7.0f mm2 on the bed  %s' % (r['part'], r['height'], r['bed_mm2'], '; '.join(flag) if flag else 'ok'))
    for f in flag:
        if 'overhang' in f:
            note('warn', '%s: %s' % (r['part'], f))
OUT['printability'] = pr_rows


# =========================================================== 8. torque budget
head('8. Torque at the knob needed to keep the balance swinging')
I = g['I_BAL']
k = I*(2*math.pi*f_bal)**2
# the wheel turns 12 deg per tick but gives energy only while a tooth slides on an impulse face (the rest is lock and drop)
IMP_DEG = next(min(b['impulse_wheel_deg'] for b in v['beats']) for v in escape if v['variant'].startswith('as printed') and v['ok'])
IMP = math.radians(IMP_DEG)
train = 288.0                                  # barrel to escape wheel
knob_ratio = 48/24                              # knob turns twice per barrel turn


def knob_torque(A_deg, Tb, eta_hs, eta_face, eta_mesh):
    A = math.radians(A_deg)
    bear = 2*Tb*2*A                                    # two balance bearings, path 2A per tick
    hyst = math.pi*eta_hs*k*A*A/2                      # PETG hairspring internal loss per tick
    w_max = A*2*math.pi*f_bal
    air = 4*0.5*1.2*1.2*(Z['balance'][1] - Z['balance'][0])*1e-3*(0.034**4)/4*w_max**2*(4*A/3)
    e_tick = bear + hyst + air
    T_esc = e_tick/(eta_face*IMP)
    T_bar = T_esc*train/eta_mesh**4
    return dict(e_tick=e_tick, bear=bear, hyst=hyst, air=air, T_esc=T_esc, T_barrel=T_bar, T_knob=T_bar/knob_ratio/eta_mesh)


# eta_face: share of the impulse-face work that reaches the balance (PLA sliding on PLA, plus unlocking against draw)
SCEN = [('bearings cleaned and lightly oiled, good print', 5e-6, 0.01, 0.57, 0.92),
        ('typical', 15e-6, 0.02, 0.47, 0.88),
        ('bearings as supplied (grease + shields)', 60e-6, 0.02, 0.47, 0.88),
        ('everything on the poor side', 60e-6, 0.03, 0.36, 0.82)]
print('   the escape wheel gives impulse over %.1f of its 12 deg per tick (as printed); the rest is lock and drop' % IMP_DEG)
tq = []
for tag, Tb, eh, ee, em in SCEN:
    r = {A: knob_torque(A, Tb, eh, ee, em) for A in (120, 180, 240)}
    tq.append(dict(scenario=tag, Tb=Tb, eta_hs=eh, eta_face=ee, eta_mesh=em, by_amp={str(A): v for A, v in r.items()}))
    print('   %-46s knob torque for 120/180/240 deg swing: %.2f / %.2f / %.2f N m' % (tag, r[120]['T_knob'], r[180]['T_knob'], r[240]['T_knob']))
# free swing test -> knob torque (balance alone, fork out)
E180 = 0.5*k*math.pi**2
swing = []
for nh in (5, 10, 20, 40, 80):
    e_tick = 0.75*E180/(2*nh)*1.5
    T = e_tick/(0.47*IMP)*train/0.88**4/knob_ratio/0.88
    swing.append(dict(swings=nh, T_knob=T))
print('   free-swing test (fork out, release at 180 deg, count full swings until it is down to 90 deg):')
print('   ' + ', '.join('%d swings -> %.2f N m' % (s['swings'], s['T_knob']) for s in swing))
# tooth stresses (Lewis) at a firm finger torque of 0.5 N m on the knob
T_k = 0.5
Y = {12: 0.245, 15: 0.29, 24: 0.337, 48: 0.41, 54: 0.415, 60: 0.42}
stress = []
T_bar = T_k*knob_ratio*0.88
for name, T, rp, b, m, n in [('crown wheel teeth (knob)', T_k, 24*1.25/2, 4.0, 1.25, 24), ('ratchet teeth', T_bar, 48*1.25/2, 4.0, 1.25, 48),
                             ('centre pinion leaves', T_bar, 60*1.5/2, 4.0, 1.5, 15),
                             ('third pinion leaves', T_bar/4*0.88, 54*1.25/2, 3.0, 1.25, 12)]:
    F = T/(rp*1e-3)
    s = F/(b*m*Y[n])
    stress.append(dict(part=name, force_N=F, stress_MPa=s))
    print('   at %.1f N m on the knob: %-26s %5.1f N on a tooth -> %4.1f MPa (PLA breaks near 50-60)' % (T_k, name, F, s))
OUT['torque'] = dict(I=I, k=k, impulse_deg=IMP_DEG, scenarios=tq, swing_test=swing, stress=stress, finger_Nm=T_k)


# =========================================================== 9. hardware
head('9. Hardware counted from the model')
screws = {}
for n, p in P.items():
    if n.startswith('screw_'):
        screws[p['length']] = screws.get(p['length'], 0) + 1
rods = {n[4:]: float(p['mesh'].bounding_box()[5] - p['mesh'].bounding_box()[2]) for n, p in P.items() if n.startswith('rod_')}
hw = dict(bearings=15, screws={'M3x%d button head' % L: c for L, c in sorted(screws.items())}, grub='8 x M3x6 grub (set) screws',
          rods=rods, rod_total=sum(rods.values()) + 6.0, impulse_pin=6.0)
print('   bearings 15 x MR63ZZ; ' + ', '.join('%d x %s' % (c, s) for s, c in hw['screws'].items()) + '; 8 x M3x6 grub screws')
print('   rod: ' + ', '.join('%s %.1f' % (a, v) for a, v in rods.items()) + ' + impulse pin 6.0 = %.0f mm' % hw['rod_total'])
OUT['hardware'] = hw

# =========================================================== geometry for the explainer's escapement animation
def coords(gm):
    gm = gm if not hasattr(gm, 'geoms') else max(gm.geoms, key=lambda x: x.area)
    return [[round(x, 3), round(y, 3)] for x, y in gm.exterior.coords]


OUT['esc_geom'] = dict(wheel=coords(WHEEL0), entry=coords(ST0['entry']), exit=coords(ST0['exit']), fork=coords(FORK0),
                       P=[float(Pl[0]), float(Pl[1])], B=[float(B_l[0]), float(B_l[1])], pin_r=esc.PIN_R, pin_rad=PIN_RAD,
                       bank=BANK, sign=S, mir=g['MIR'], bank_pts=[[round(float(x), 3) for x in p] for p in g['banking_points']()])
OUT['fails'], OUT['warns'] = FAILS, WARNS
json.dump(OUT, open(os.path.join(HERE, '..', 'deep_check.json'), 'w'), default=lambda o: o.item() if hasattr(o, 'item') else str(o))
head('Summary')
print('   %d failures, %d warnings  (%.0f s)' % (len(FAILS), len(WARNS), time.time() - T0))
for f in FAILS:
    print('   FAIL ' + f)
for w in WARNS:
    print('   warn ' + w)
