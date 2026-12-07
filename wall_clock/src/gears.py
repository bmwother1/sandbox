"""Cycloidal clock-style gear profiles (2D, shapely), as used in watch and clock trains.

Wheels get epicycloidal addenda and radial dedenda; pinions get radial flanks with rounded tips.
Generous backlash for FDM printing.
"""
import numpy as np
from shapely.geometry import Polygon, Point
from shapely import affinity


def _epicycloid_flank(R, rg, beta):
    """Right-hand flank of a wheel tooth centred on angle 0, from the pitch point at -beta outward."""
    t = np.linspace(0, 1.2, 600)
    k = (R + rg)/rg
    x = (R + rg)*np.cos(t) - rg*np.cos(k*t)
    y = (R + rg)*np.sin(t) - rg*np.sin(k*t)
    c, s = np.cos(-beta), np.sin(-beta)
    X, Y = c*x - s*y, s*x + c*y
    ang = np.arctan2(Y, X)
    stop = np.argmax(ang >= 0) if np.any(ang >= 0) else len(ang) - 1
    return np.stack([X[:stop+1], Y[:stop+1]], 1)


def wheel(N, m, mate, thick=0.46, trunc=0.9, ded=1.3):
    """Wheel of N teeth, module m, meshing with a pinion/wheel of `mate` teeth."""
    R = N*m/2
    rg = mate*m/4
    beta = (thick*np.pi*m)/(2*R)
    fl = _epicycloid_flank(R, rg, beta)
    r = np.hypot(fl[:, 0], fl[:, 1])
    h = r[-1] - R
    fl = fl[r <= R + trunc*h]
    rt = np.hypot(*fl[-1])
    at = np.arctan2(fl[-1, 1], fl[-1, 0])
    tip = [(rt*np.cos(a), rt*np.sin(a)) for a in np.linspace(at, -at, 7)[1:-1]]
    right = [tuple(p) for p in fl]
    left = [(x, -y) for x, y in reversed(right)]
    Rr = R - ded*m
    tooth = [(Rr*np.cos(-beta), Rr*np.sin(-beta))] + right + tip + left + [(Rr*np.cos(beta), Rr*np.sin(beta))]
    pts = []
    pitch = 2*np.pi/N
    for k in range(N):
        a0 = k*pitch
        c, s = np.cos(a0), np.sin(a0)
        pts += [(c*x - s*y, s*x + c*y) for x, y in tooth]
        for a in np.linspace(a0 + beta, a0 + pitch - beta, 6)[1:-1]:
            pts.append((Rr*np.cos(a), Rr*np.sin(a)))
    return Polygon(pts).buffer(0), dict(R=R, tip=R + trunc*h, root=Rr, addendum=trunc*h)


def pinion(N, m, wheel_addendum, thick=0.38, clearance=0.35):
    """Pinion of N leaves with radial flanks and semicircular tips."""
    R = N*m/2
    beta = (thick*np.pi*m)/(2*R)
    rt = R*np.sin(beta)
    Rr = R - wheel_addendum - clearance*m
    leaf = [(Rr*np.cos(-beta), Rr*np.sin(-beta)), (R*np.cos(beta)*np.cos(-beta) + 0, R*np.cos(beta)*np.sin(-beta))]
    cx = R*np.cos(beta)
    for a in np.linspace(-np.pi/2, np.pi/2, 13):
        leaf.append((cx + rt*np.cos(a), rt*np.sin(a)))
    leaf += [(R*np.cos(beta)*np.cos(beta), R*np.cos(beta)*np.sin(beta)), (Rr*np.cos(beta), Rr*np.sin(beta))]
    pts = []
    pitch = 2*np.pi/N
    for k in range(N):
        a0 = k*pitch
        c, s = np.cos(a0), np.sin(a0)
        pts += [(c*x - s*y, s*x + c*y) for x, y in leaf]
        for a in np.linspace(a0 + beta, a0 + pitch - beta, 6)[1:-1]:
            pts.append((Rr*np.cos(a), Rr*np.sin(a)))
    return Polygon(pts).buffer(0), dict(R=R, tip=cx + rt, root=Rr)


def spokes(poly, hub_r, rim_in, n, width):
    """Cut n spoked windows between a hub and the inside of a rim."""
    win = Point(0, 0).buffer(rim_in, 128).difference(Point(0, 0).buffer(hub_r, 64))
    for k in range(n):
        a = k*2*np.pi/n
        bar = Polygon([(0, -width/2), (rim_in + 1, -width/2), (rim_in + 1, width/2), (0, width/2)])
        win = win.difference(affinity.rotate(bar, a, origin=(0, 0), use_radians=True))
    return poly.difference(win)


def mesh_check(gA, gB, cd, ratio, steps=40):
    """Rotate a meshing pair through one tooth and report the worst overlap area (mm^2)."""
    worst = 0.0
    for i in range(steps):
        a = i/steps*2*np.pi/40
        A = affinity.rotate(gA, a, origin=(0, 0), use_radians=True)
        B = affinity.translate(affinity.rotate(gB, -a*ratio + np.pi, origin=(0, 0), use_radians=True), cd, 0)
        worst = max(worst, A.intersection(B).area)
    return worst
