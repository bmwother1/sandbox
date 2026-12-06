"""Swiss-lever-type escapement for the demonstrator (2D, local frame).

Local frame: escape wheel centre at the origin, turning clockwise seen from above;
pallet arbor at (0, D) with D = R / cos 30 (pallets span 2.5 teeth); balance at (0, D + LEVER).
Fork angle alpha > 0 means rotated anticlockwise about the pallet arbor.

Hooked teeth carry the locking corner; all the lift is on the pallet stones.
The tooth tips are rounded to TIP_R so a 0.4 mm nozzle prints them as drawn: a sharp tip would come out
about 0.6 mm short and lose almost all the lock (see deep_check.py, section 4).

Lock, drop and run are several times a watch's, on purpose: FDM parts can print 0.1-0.15 mm over or under size,
and the arbors can sit 0.1 mm closer or further apart. With LOCK 3.5 and IMPULSE_WHEEL 7.5 every one of those
errors still lands each tooth with at least 1.3 deg of lock and leaves at least 0.3 mm between teeth and stones
(deep_check.py section 4 runs all of these cases. With LOCK 2.5 / IMPULSE 8.5, parts printed 0.1 mm small landed
with only 0.2 deg of lock; with LOCK 3.5 / IMPULSE 8.5, parts printed 0.15 mm large jammed.)
A watch would use about 1.5 deg of lock and 1-1.5 deg of drop.
"""
import numpy as np
from shapely.geometry import Polygon, Point, LineString
from shapely import affinity

N = 15
R = 24.0                      # tooth tip radius
D = R/np.cos(np.radians(30))
LEVER = 35.0                  # pallet arbor to balance
PIN_R = 7.0                   # impulse pin radius on the roller
HALF_LIFT = 5.25              # fork angle at the end of impulse (deg); the bankings are RUN further out
LOCK = 3.5                    # designed lock as a tooth lands: fork degrees past the locking corner at the end of impulse (total lock at the banking: LOCK + RUN)
IMPULSE_WHEEL = 7.5           # deg of wheel rotation during impulse (leaves 4.5 deg of drop: room for print error)
DROP = 24/2 - IMPULSE_WHEEL   # deg
DRAW = 12.0
RUN = 1.5                     # fork travel past full lock to the banking (deg): margin so oversize parts still release
TIP_R = 0.3                   # tooth tip radius, larger than the nozzle's 0.2 mm corner radius
STONE_LEN = 7.0
P = np.array([0.0, D])


def rot(p, a_deg, c=(0, 0)):
    a = np.radians(a_deg)
    c = np.asarray(c, float)
    v = np.asarray(p, float) - c
    return c + np.array([np.cos(a)*v[0] - np.sin(a)*v[1], np.sin(a)*v[0] + np.cos(a)*v[1]])


def tip(theta_deg):
    t = np.radians(theta_deg)
    return np.array([R*np.cos(t), R*np.sin(t)])


def to_fork(p, alpha):
    """World point -> fork frame (fork drawn at alpha = 0)."""
    return rot(p, -alpha, P)


def stone(A, Bend, u):
    return Polygon([tuple(A), tuple(Bend), tuple(Bend + STONE_LEN*u), tuple(A + STONE_LEN*u)])


def design(sign=+1):
    """Build entry and exit stones. `sign` picks which banking locks the entry pallet."""
    s = sign
    A_e = to_fork(tip(120), s*(HALF_LIFT - LOCK))
    B_e = to_fork(tip(120 - IMPULSE_WHEEL), -s*HALF_LIFT)
    A_x = to_fork(tip(60), -s*(HALF_LIFT - LOCK))
    B_x = to_fork(tip(60 - IMPULSE_WHEEL), s*HALF_LIFT)
    out = {}
    for name, A, Bend in [('entry', A_e, B_e), ('exit', A_x, B_x)]:
        best = None
        for dsign in (+1, -1):
            u = rot(A/np.linalg.norm(A), dsign*DRAW)
            st = stone(A, Bend, u)
            if not st.is_valid or st.area < 1:
                continue
            # draw: tooth force along the locking-face normal must turn the fork deeper into lock
            n = np.array([-u[1], u[0]])
            cen = np.array(st.centroid.coords[0])
            if np.dot(n, cen - A) < 0:
                n = -n                      # normal pointing into the stone
            torque = (A - P)[0]*n[1] - (A - P)[1]*n[0]     # sign of rotation the force produces
            deeper = s if name == 'entry' else -s
            if np.sign(torque) == np.sign(deeper):
                best = (st, u, A, Bend)
        out[name] = best
    return out


def wheel_poly(root=17.0, lead=4.0, tip_r=None):
    """15 hooked teeth: the tip leads, the front face leans back to its root, the back falls away.
    The tips are rounded to tip_r; the sharp outline is drawn a little taller so the rounded tip still reaches R."""
    tip_r = TIP_R if tip_r is None else tip_r

    def outline(rt):
        pts = []
        for k in range(N):
            th = 120 + k*24
            for dd, rr in [(lead, root), (0, rt), (5, 21.6), (9, 19.3), (12.5, 17.7), (15, root), (19, root)]:
                a = np.radians(th + dd)
                pts.append((rr*np.cos(a), rr*np.sin(a)))
        p = Polygon(pts).buffer(0.25).buffer(-0.25)
        return p.buffer(-tip_r, 32).buffer(tip_r, 32) if tip_r else p

    lo, hi = R, R + 3.0
    for _ in range(30):
        mid = (lo + hi)/2
        if max(np.hypot(*c) for c in outline(mid).exterior.coords) < R:
            lo = mid
        else:
            hi = mid
    return outline(lo)


def simulate(stones, sign, steps=24):
    """Walk an ideal beat cycle and report stone/tooth penetration (mm^2) per phase."""
    W = wheel_poly()
    st_e, st_x = stones['entry'][0], stones['exit'][0]
    s = sign
    rep = {}

    def pose(alpha, w):
        wheel = affinity.rotate(W, -w, origin=(0, 0))
        e = affinity.rotate(st_e, alpha, origin=tuple(P))
        x = affinity.rotate(st_x, alpha, origin=tuple(P))
        return wheel.intersection(e).area, wheel.intersection(x).area

    phases = []
    # wheel angle w: tooth that locks on entry starts at 120 deg (w = 0)
    for i in range(steps + 1):
        f = i/steps
        phases.append(('entry locked at banking', s*(HALF_LIFT + RUN), 0.0))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('entry unlocking', s*(HALF_LIFT + RUN - f*(LOCK + RUN)), 0.0))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('entry impulse', s*((HALF_LIFT - LOCK) - f*(2*HALF_LIFT - LOCK)), f*IMPULSE_WHEEL))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('drop onto exit', -s*HALF_LIFT, IMPULSE_WHEEL + f*DROP))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('exit locked, run to banking', -s*(HALF_LIFT + f*RUN), 12.0))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('exit unlocking', -s*(HALF_LIFT + RUN - f*(LOCK + RUN)), 12.0))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('exit impulse', -s*((HALF_LIFT - LOCK) - f*(2*HALF_LIFT - LOCK)), 12.0 + f*IMPULSE_WHEEL))
    for i in range(steps + 1):
        f = i/steps
        phases.append(('drop onto entry', s*HALF_LIFT, 12.0 + IMPULSE_WHEEL + f*DROP))
    for name, alpha, w in phases:
        a, b = pose(alpha, w)
        rep[name] = max(rep.get(name, 0), a + b)
    # contact check: at full lock the locking tooth should touch (distance ~ 0) the stone
    wheel0 = W
    e_lock = affinity.rotate(st_e, s*HALF_LIFT, origin=tuple(P))
    x_lock = affinity.rotate(st_x, -s*HALF_LIFT, origin=tuple(P))
    d_entry = Point(tip(120)).distance(e_lock)
    d_exit = Point(tip(60)).distance(affinity.rotate(x_lock, 0, origin=tuple(P)))
    W12 = affinity.rotate(W, -12, origin=(0, 0))
    return rep, d_entry, Point(tip(60)).distance(x_lock)


if __name__ == '__main__':
    for sign in (+1, -1):
        st = design(sign)
        if not st['entry'] or not st['exit']:
            print('sign', sign, ': no valid draw orientation')
            continue
        rep, de, dx = simulate(st, sign)
        print('sign', sign, ' entry stone area %.1f, exit stone area %.1f' % (st['entry'][0].area, st['exit'][0].area))
        for k, v in rep.items():
            print('   %-30s worst penetration %.3f mm2' % (k, v))
        print('   tip-to-stone distance at full lock: entry %.3f mm, exit %.3f mm' % (de, dx))
