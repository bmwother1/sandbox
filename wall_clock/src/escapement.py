"""Graham deadbeat escapement for the wall clock (2D, local frame).

Local frame, seen from the front: escape wheel centre at the origin, turning ANTICLOCKWISE (w > 0);
anchor pivot at (0, D) straight above it; the pendulum hangs from the anchor arbor.
Anchor angle alpha > 0 means the anchor (and pendulum) rotated anticlockwise.

The pallets embrace 7.5 teeth (90 deg), so both working points sit where the tangent from the pivot touches the
tip circle: there the tooth pushes along the anchor's radius, and the locking faces (arcs centred on the pivot)
take the tooth's push without turning the anchor. That is what "deadbeat" means: no recoil, the seconds hand
stops dead between ticks.

The right pallet is the ENTRY pallet (teeth arrive moving towards the pivot and lock on its outer face);
the left one is the EXIT pallet (teeth move away from the pivot and lock on its inner face).

One beat, anchor swinging anticlockwise (alpha rising):
  entry locked  ->  alpha = -(HALF_LIFT - LOCK): the entry corner reaches the tooth, impulse starts
  impulse       ->  until alpha = +HALF_LIFT: the tooth slides off the entry pallet
  drop          ->  the wheel turns freely DROP deg and the next tooth lands on the exit locking face,
                    which has already come LOCK deg into the wheel's path (that is the safety margin)
  then the pendulum swings on (supplementary arc) and comes back; the exit pallet does the mirror image.
The wheel turns 6 deg per beat (half a tooth): IMPULSE_WHEEL during impulse, DROP in the drop.

Sizes are several times a precision clock's on purpose: printed parts can come out 0.1-0.15 mm over or under,
and the arbors can sit 0.1-0.15 mm off. check.py runs the escapement with all of those errors.
"""
import numpy as np
from shapely.geometry import Polygon, Point
from shapely import affinity

N = 30
R = 38.0                       # tooth tip radius
ROOT = 30.0                    # tooth root radius: deep gaps give the pallets room to swing up to 9 deg
D = R/np.cos(np.radians(45))   # pivot height above the wheel centre (pallets span 7.5 teeth = 90 deg)
PITCH = 360.0/N
TIP_W = 0.7                    # flat land on each tooth tip (mm), wide enough to print cleanly
HALF_LIFT = 2.6                # anchor angle at the end of each impulse (deg)
LOCK = 2.2                     # how far the receiving pallet is already "in" when the tooth drops onto it (deg)
DROP = 1.5                     # free wheel turn after each impulse before the next tooth lands (deg)
LOCK_ARC = 9.0                 # length of the locking faces (deg about the pivot): covers swings up to ~9.5 deg
FRONT_RAKE = 5.0               # the front (leading) face leans back 5 deg so only the tip corner touches
BACK_SPAN = 6.0                # the back of each tooth reaches the root 6 deg behind the tip
BACK_DROP = 3.0                # ...after first falling straight down this far from the tip
P = np.array([0.0, D])
TAU = np.degrees(TIP_W/R)      # tip land in degrees of the wheel
IMPULSE_WHEEL = PITCH/2 - TAU - DROP   # wheel turn while the leading corner slides down the impulse face (deg)
# Per beat: impulse face (IMPULSE_WHEEL) + the flat tip land sliding past the pallet corner (TAU, no push) + DROP = 6 deg


def rot(p, a_deg, c=(0, 0)):
    a = np.radians(a_deg)
    c = np.asarray(c, float)
    v = np.asarray(p, float) - c
    return c + np.array([np.cos(a)*v[0] - np.sin(a)*v[1], np.sin(a)*v[0] + np.cos(a)*v[1]])


def polar(r, deg):
    t = np.radians(deg)
    return np.array([r*np.cos(t), r*np.sin(t)])


# Tooth k (wheel at w = 0) has its tip centred at 90 + k*PITCH. With the wheel turning anticlockwise,
# the leading tip corner is at +TAU/2 and the trailing one at -TAU/2.
K_ENTRY, K_EXIT = -4, 3          # teeth near 45 deg (right, entry) and 135 deg (left, exit) - 7 teeth apart
W_A = 45.0 - (90 + K_ENTRY*PITCH) - (IMPULSE_WHEEL + TAU)/2   # wheel angle when the entry tooth is locked


def lead(k, w):
    return polar(R, 90 + k*PITCH + w + TAU/2)


def trail(k, w):
    return polar(R, 90 + k*PITCH + w - TAU/2)


def to_anchor(p, alpha):
    """World point -> anchor frame (anchor drawn at alpha = 0)."""
    return rot(p, -alpha, P)


def ang(p):
    v = np.asarray(p) - P
    return np.degrees(np.arctan2(v[1], v[0]))


def rad(p):
    return float(np.linalg.norm(np.asarray(p) - P))


def corners():
    E, L = HALF_LIFT, LOCK
    c = {}
    c['entry_lock'] = to_anchor(lead(K_ENTRY, W_A), -(E - L))
    c['entry_inner'] = to_anchor(lead(K_ENTRY, W_A + IMPULSE_WHEEL), E)
    c['exit_lock'] = to_anchor(lead(K_EXIT, W_A + PITCH/2), E - L)
    c['exit_outer'] = to_anchor(lead(K_EXIT, W_A + PITCH/2 + IMPULSE_WHEEL), -E)
    return c


def arc(r, a0, a1, n=48):
    return [tuple(P + polar(r, a)) for a in np.linspace(a0, a1, n)]


def pallets(extra=6.0):
    """Entry and exit pallets in the anchor frame. Each is the working nib (impulse face + locking arc) plus a
    band running on, clear of the wheel, where the arm joins it."""
    c = corners()
    rl, ri = rad(c['entry_lock']), rad(c['entry_inner'])
    al, ai = ang(c['entry_lock']), ang(c['entry_inner'])
    entry = Polygon([tuple(c['entry_inner'])] + [tuple(c['entry_lock'])] + arc(rl, al, al + LOCK_ARC + extra)
                    + arc(ri, al + LOCK_ARC + extra, ai)[:-1]).buffer(0)
    rx, ro = rad(c['exit_lock']), rad(c['exit_outer'])
    ax, ao = ang(c['exit_lock']), ang(c['exit_outer'])
    exit_ = Polygon([tuple(c['exit_lock']), tuple(c['exit_outer'])] + arc(ro, ao, ax - LOCK_ARC - extra)
                    + arc(rx, ax - LOCK_ARC - extra, ax)[:-1]).buffer(0)
    return entry, exit_, dict(r_entry_lock=rl, r_entry_inner=ri, r_exit_lock=rx, r_exit_outer=ro,
                              a_entry=(ai, al), a_exit=(ax, ao))


def wheel_poly(tip_r=0.0):
    """30 teeth: flat tip land, front face raked back FRONT_RAKE deg from radial, back face sweeping down to the
    root of the next gap so the pallet nib has room after each drop."""
    rake = np.degrees(np.arctan((R - ROOT)*np.tan(np.radians(FRONT_RAKE))/ROOT))
    pts = []
    for k in range(N):                      # walk anticlockwise: back root, back face, tip, front face, gap floor
        th = 90 + k*PITCH
        tl = th + TAU/2                     # leading tip corner (angle)
        tt = th - TAU/2                     # trailing tip corner
        f_root = tl - rake                  # front face: the root sits behind the tip, so the tip leads
        b_root = tt - BACK_SPAN
        # back: straight down (nearly radial) for BACK_DROP mm so a pallet swinging back in after the drop finds
        # room behind the tooth that just left it, then out to the root BACK_SPAN deg behind the tip
        pts += [tuple(polar(ROOT, b_root)), tuple(polar(ROOT + 1.2, b_root + 0.35*BACK_SPAN)),
                tuple(polar(R - BACK_DROP, tt - 0.3)), tuple(polar(R, tt)), tuple(polar(R, tl)), tuple(polar(ROOT, f_root))]
        nxt = th + PITCH - TAU/2 - BACK_SPAN
        for a in np.linspace(f_root, nxt, 6)[1:-1]:
            pts.append(tuple(polar(ROOT, a)))
    p = Polygon(pts).buffer(0)
    if tip_r:
        p = p.buffer(-tip_r, 16).buffer(tip_r, 16)
    return p


if __name__ == '__main__':
    c = corners()
    e, x, info = pallets()
    print('D %.2f  drop %.2f deg  tip land %.2f deg' % (D, DROP, TAU))
    for k, v in info.items():
        print('  ', k, np.round(v, 3))
    print('  entry pallet area %.1f, exit %.1f' % (e.area, x.area))
    W = wheel_poly()
    print('  wheel valid', W.is_valid, 'area %.0f' % W.area)


CARVE_AMP = 9.0          # the teeth are cut to clear the pallets for anchor swings up to this (deg)
CARVE_CLEAR = 0.45       # mm of clearance between every non-working surface and the pallets' swept paths
CARVE_LAG = (-0.7, -0.35, 0.0)   # also carve as if the wheel ran up to 0.7 deg behind its designed path: an oversize
                                 # print locks a little early, and the pallet then swings in closer behind each tooth
_CACHE = {}


def carved_wheel():
    """Strongest teeth that still clear the pallets: start from a solid disc, cut away everything the pallets sweep
    through (with CARVE_CLEAR to spare) over full swings of +-CARVE_AMP, then put back the exact working part of
    each tooth (tip land and front face), which the pallets are meant to touch."""
    import json, os, hashlib
    import esc_sim
    from shapely.ops import unary_union
    from shapely.geometry import shape, mapping
    key = hashlib.md5(repr((N, R, ROOT, TIP_W, HALF_LIFT, LOCK, DROP, LOCK_ARC, FRONT_RAKE, BACK_SPAN, BACK_DROP,
                             CARVE_AMP, CARVE_CLEAR, CARVE_LAG)).encode()).hexdigest()[:12]
    if key in _CACHE:
        return _CACHE[key]
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wheel_cache.json')
    if os.path.exists(fn):
        d = json.load(open(fn))
        if d.get('key') == key:
            _CACHE[key] = shape(d['wheel'])
            return _CACHE[key]
    needle = wheel_poly()
    ent, ext_, _ = pallets()
    tr = esc_sim.run(needle, [ent, ext_], P, amp=CARVE_AMP, cycles=1.5, dalpha=0.05)
    assert tr, 'needle wheel jams at the carve amplitude'
    sw = []
    for h, a, w, *_ in tr:
        for p in (ent, ext_):
            pa = affinity.rotate(p, a, origin=tuple(P))
            for lag in CARVE_LAG:
                sw.append(affinity.rotate(pa, -(w + lag), origin=(0, 0)))
    swept = unary_union([p.buffer(0.01, 4) for p in sw]).buffer(0)
    swept = unary_union([affinity.rotate(swept, k*PITCH, origin=(0, 0)).buffer(0) for k in range(N)]).buffer(0)
    disc = Point(0, 0).buffer(R, 720)
    rake = np.degrees(np.arctan(3.5*np.tan(np.radians(FRONT_RAKE))/(R - 3.5)))
    keep = []
    for k in range(N):
        th = 90 + k*PITCH
        tl, tt = th + TAU/2, th - TAU/2
        keep.append(Polygon([tuple(polar(R, tt)), tuple(polar(R, tl)), tuple(polar(R - 3.5, tl - rake)),
                             tuple(polar(R - 3.5, tt - 0.3))]))
    cut = swept.buffer(CARVE_CLEAR, 16)
    keep = unary_union(keep)
    body = disc.difference(cut).buffer(-0.3, 16).buffer(0.3, 16)          # no slivers thinner than 0.6 mm
    wheel = unary_union([body, keep]).buffer(0.6, 16).buffer(-0.6, 16)     # fill the notches where the two meet...
    wheel = unary_union([wheel.difference(cut), keep]).intersection(disc)  # ...without re-entering the pallets' paths
    wheel = max(getattr(wheel, 'geoms', [wheel]), key=lambda g: g.area)
    json.dump(dict(key=key, wheel=mapping(wheel)), open(fn, 'w'))
    _CACHE[key] = wheel
    return wheel
