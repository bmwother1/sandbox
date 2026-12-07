"""Quasi-static escapement simulation: the anchor is swung through full beats; at every step the wheel turns
forward (anticlockwise) as far as the pallets let it. Used by check.py; run directly for a quick report."""
import numpy as np
from shapely.geometry import Point
from shapely import affinity
import escapement as esc


def overlaps(a, b):
    return a.intersects(b) and a.intersection(b).area > 1e-5


def run(wheel, pallets, pivot, amp=5.0, dalpha=0.04, cycles=1.5, extra=None):
    """Swing the anchor between +amp and -amp. pallets: list of polygons in the anchor frame (alpha = 0).
    extra: other anchor-frame polygons that must never touch the wheel (arms, hub); their clearance is tracked.
    Returns a trace [(half, alpha, w, gap_entry, gap_exit, gap_extra)] or None if the wheel jams."""
    piv = tuple(pivot)
    win = Point(0, 0).buffer(esc.R + 3).intersection(Point(*piv).buffer(esc.D))
    wpose = lambda w: affinity.rotate(wheel, w, origin=(0, 0)).intersection(win)
    apose = lambda a, ps: [affinity.rotate(p, a, origin=piv) for p in ps]
    hit = lambda w, ss: any(overlaps(wpose(w), s) for s in ss)

    def settle(a, w):
        ss = apose(a, pallets)
        if hit(w, ss):                      # a pallet is pressing into the wheel: push the wheel back (recoil)
            lo = w
            while hit(lo, ss):
                lo -= 0.05
                if w - lo > 3:
                    return None
            hi = lo + 0.05
        else:
            lo, hi = w, w + 0.05
            while not hit(hi, ss):
                lo, hi = hi, hi + 0.05
                if hi - w > 14:
                    return None             # ran away: no pallet stops the wheel
        for _ in range(16):
            mid = (lo + hi)/2
            lo, hi = (lo, mid) if hit(mid, ss) else (mid, hi)
        return lo

    tr = []
    ss = apose(amp, pallets)
    w = esc.W_A + esc.PITCH/2 - 3.0          # just behind the exit lock: find a free spot and let the wheel run up
    while hit(w, ss) and w < esc.W_A + esc.PITCH:
        w += 0.25
    w = settle(amp, w)
    if w is None:
        return None
    legs = [(amp, -amp), (-amp, amp), (amp, -amp), (-amp, amp)][:int(cycles*2) + 1]
    for half, (a0, a1) in enumerate(legs):
        n = int(round(abs(a1 - a0)/dalpha))
        for i in range(n + 1):
            a = a0 + (a1 - a0)*i/n
            w = settle(a, w)
            if w is None:
                return None
            W = wpose(w)
            ss = apose(a, pallets)
            ex = apose(a, extra) if extra else []
            tr.append((half, a, w, W.distance(ss[0]), W.distance(ss[1]), min((W.distance(e) for e in ex), default=99)))
    return tr


def beats(tr):
    """Per half-swing after the first: where the wheel starts to move (unlock), impulse, drop and the lock the
    landing tooth gets. Lock at landing = how far the anchor still has to come back before that tooth unlocks."""
    out = []
    halves = sorted(set(h for h, *_ in tr))
    info = {}
    for h in halves:
        t = [x for x in tr if x[0] == h]
        w0 = t[0][2]
        ui = next((i for i, x in enumerate(t) if x[2] > w0 + 0.02), None)
        if ui is None:
            info[h] = None
            continue
        jumps = [(t[i][2] - t[i-1][2], i) for i in range(ui, len(t))]
        drop, di = max(jumps)
        info[h] = dict(unlock_alpha=t[ui - 1][1], drop_alpha=t[di][1], impulse_wheel=t[di - 1][2] - t[ui - 1][2],
                       drop=drop, recoil=max(0.0, w0 - min(x[2] for x in t)), advance=t[-1][2] - w0,
                       closest=min(min(x[3], x[4]) for x in t[di + 2:]) if di + 2 < len(t) else 99,
                       closest_extra=min(x[5] for x in t))
    for h in halves[1:-1]:
        a, b = info.get(h), info.get(h + 1)
        if not a or not b:
            return None
        a = dict(a)
        a['lock_at_landing'] = abs(a['drop_alpha'] - b['unlock_alpha'])
        out.append(a)
    return out


def printed(poly, r=0.2, grow=0.0):
    p = poly.buffer(-r, 16).buffer(r, 16) if r else poly
    return p.buffer(grow, 16) if grow else p


if __name__ == '__main__':
    import time
    t0 = time.time()
    ent, ext, info = esc.pallets()
    W = esc.wheel_poly()
    for amp in (2.6, 4.0, 8.0):
        tr = run(W, [ent, ext], esc.P, amp=amp, cycles=1.5)
        b = beats(tr) if tr else None
        print('amp %.1f' % amp, 'JAM' if not tr else '', 'beats:' if b else 'no beats')
        for x in b or []:
            print('   unlock %.2f  drop at %.2f  impulse %.2f  drop %.2f  lock at landing %.2f  recoil %.3f  advance %.2f  closest %.2f' % (
                x['unlock_alpha'], x['drop_alpha'], x['impulse_wheel'], x['drop'], x['lock_at_landing'], x['recoil'], x['advance'], x['closest']))
    print('%.1f s' % (time.time() - t0))


# ---------------------------------------------------------------- print-error variants
# (name, corner rounding r, growth of every printed edge (mm, + = oversize), pivot moved towards (-) / away from (+) the wheel)
VARIANTS = [('as designed', 0, 0, 0), ('printed (0.2 mm corner rounding)', 0.2, 0, 0),
            ('parts 0.1 mm oversize', 0.2, 0.1, 0), ('parts 0.15 mm oversize', 0.2, 0.15, 0),
            ('parts 0.1 mm undersize', 0.2, -0.1, 0), ('parts 0.15 mm undersize', 0.2, -0.15, 0),
            ('arbors 0.15 mm closer', 0.2, 0, -0.15), ('arbors 0.15 mm apart', 0.2, 0, 0.15),
            ('0.1 oversize + 0.15 closer', 0.2, 0.1, -0.15), ('0.1 undersize + 0.15 apart', 0.2, -0.1, 0.15),
            ('0.15 oversize + 0.15 closer', 0.2, 0.15, -0.15), ('0.15 undersize + 0.15 apart', 0.2, -0.15, 0.15)]


def variant(v, wheel=None):
    from shapely import affinity as af
    name, r, g, dc = v
    W0 = wheel if wheel is not None else esc.carved_wheel()
    e0, x0, _ = esc.pallets()
    W = printed(W0, r, g)
    pv = esc.P + np.array([0, dc])
    pal = [af.translate(printed(p, r, g), 0, dc) for p in (e0, x0)]
    res = dict(name=name, rounding=r, growth=g, shift=dc)
    tr_lo = run(W, pal, pv, amp=3.4, cycles=1.5, dalpha=0.08)
    tr = run(W, pal, pv, amp=4.5, cycles=1.5, dalpha=0.08)
    b = beats(tr) if tr else None
    res['runs_3_4'] = bool(tr_lo)
    res['runs_4_5'] = bool(b)
    if b:
        res.update(lock=[round(x['lock_at_landing'], 2) for x in b], unlock=[round(x['unlock_alpha'], 2) for x in b],
                   drop=[round(x['drop'], 2) for x in b], impulse=round(min(x['impulse_wheel'] for x in b), 2),
                   recoil=round(max(x['recoil'] for x in b), 3))
    mx = 0
    for amp in (6, 7, 8, 9):
        if run(W, pal, pv, amp=amp, cycles=1.5, dalpha=0.12) is None:
            break
        mx = amp
    res['max_swing'] = mx
    return res


def all_variants(procs=4):
    from multiprocessing import Pool
    esc.carved_wheel()                       # build (or load) the cached wheel once before forking
    with Pool(procs) as p:
        return p.map(variant, VARIANTS)


def fmt(r):
    if not r['runs_4_5']:
        return '%-30s JAM at 4.5 deg' % r['name']
    return '%-30s lock %.2f/%.2f  unlock %.2f/%.2f  drop %.2f/%.2f  impulse %.2f  recoil %.3f  runs at 3.4: %s  max swing %d' % (
        r['name'], r['lock'][0], r['lock'][1], r['unlock'][0], r['unlock'][1], r['drop'][0], r['drop'][1], r['impulse'], r['recoil'],
        'yes' if r['runs_3_4'] else 'NO', r['max_swing'])
