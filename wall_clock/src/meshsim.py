"""Gear pair simulator: turn the driver slowly and find where the driven gear sits against it, with print errors."""
import math
from shapely.geometry import Point
from shapely import affinity


def mesh_run(Wd, Pn, cd0, nw, npn, grow=0.0, dcd=0.0, steps=30):
    """Driver Wd at the origin turning anticlockwise drives Pn at (cd, 0) clockwise.
    Returns rows (theta, lag, backlash), angles in degrees of the driven gear, or a failure string."""
    cd = cd0 + dcd
    Wg = Wd.buffer(grow, 8) if grow else Wd
    Pg = Pn.buffer(grow, 8) if grow else Pn
    rw = max(math.hypot(x, y) for x, y in Wg.exterior.coords)
    rp = max(math.hypot(x, y) for x, y in Pg.exterior.coords)
    lens = Point(0, 0).buffer(rw + 0.3, 128).intersection(Point(cd, 0).buffer(rp + 0.3, 128)).buffer(1.0)
    ratio = nw/npn
    pd = 360.0/npn                      # driven pitch

    def drv(th):
        return affinity.rotate(Wg, th, origin=(0, 0)).intersection(lens)

    def hit(Wr, phi):
        P_ = affinity.translate(affinity.rotate(Pg, phi, origin=(0, 0)), cd, 0)
        return Wr.intersection(P_).area > 1e-4

    W0 = drv(0.0)
    n0 = 180
    free0 = [i*pd/n0 for i in range(n0) if not hit(W0, i*pd/n0)]
    if not free0:
        return 'no free position at all'
    runs, cur = [], [free0[0]]
    for a in free0[1:]:
        if a - cur[-1] < pd/n0*1.5:
            cur.append(a)
        else:
            runs.append(cur); cur = [a]
    runs.append(cur)
    if len(runs) > 1 and runs[0][0] < 1e-9 and abs(runs[-1][-1] - (pd - pd/n0)) < 1e-6:
        runs[0] = [a - pd for a in runs[-1]] + runs[0]; runs.pop()
    best = max(runs, key=len)
    ph = (best[0] + best[-1])/2
    out = []
    step = pd/360
    for k in range(steps + 1):
        th = k*1.5*(360.0/nw)/steps
        Wr = drv(th)
        nominal = ph - th*ratio
        free = nominal
        if hit(Wr, nominal):
            free = None
            for j in range(1, 90):
                for s in (1, -1):
                    if not hit(Wr, nominal + s*j*step):
                        free = nominal + s*j*step
                        break
                if free is not None:
                    break
            if free is None:
                return 'jammed at %.1f deg' % th
        hi = free
        while not hit(Wr, hi + step):
            hi += step
            if hi - free > pd:
                return 'driven wheel lost all contact at %.1f deg' % th
        a_, b_ = hi, hi + step
        for _ in range(10):
            m_ = (a_ + b_)/2
            a_, b_ = (a_, m_) if hit(Wr, m_) else (m_, b_)
        drive = a_
        lo = free
        while not hit(Wr, lo - step):
            lo -= step
            if free - lo > pd:
                return 'no back contact at %.1f deg' % th
        a_, b_ = lo - step, lo
        for _ in range(10):
            m_ = (a_ + b_)/2
            a_, b_ = (m_, b_) if hit(Wr, m_) else (a_, m_)
        out.append((th, drive - nominal, drive - b_))
    return out
