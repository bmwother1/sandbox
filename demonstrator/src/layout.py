"""Find arbor positions for the demonstrator movement (mm, plate centre at origin, seen from the bridge side).

Each meshing pair gets its own level, as in a real calibre:
  L1  Z  1.0- 5.4  third wheel + fourth pinion
  L2  Z  5.6-10.4  barrel + centre pinion
  L3  Z 11.1-15.0  centre wheel + third pinion
  L4  Z 15.6-19.5  fourth wheel + escape pinion
  L5  Z 20.5-25.6  escape wheel, pallet fork, impulse roller
  L5c Z 26.2-28.6  pallet cock
  L6  Z 29.5-36.5  balance and hairspring
"""
import json
import numpy as np

PLATE_R = 120.0
R_ESC = 24.0
CD = dict(bar_cen=56.25, cen_thi=41.25, thi_fou=37.5, fou_esc=37.5,
          esc_pal=R_ESC/np.cos(np.radians(30)), pal_bal=35.0)
GAP = 1.5
# arbor: (radius of rod + spacer, highest level it passes)
ARBORS = {'Bz': (2.4, 'L6'), 'C': (2.4, 'L6'), 'T': (2.4, 'L6'), 'F': (2.4, 'L6'), 'E': (2.4, 'L6'),
          'PV': (2.0, 'L5'), 'B': (2.4, 'L6')}
ORDER = ['L1', 'L2', 'L3', 'L4', 'L5', 'L5c', 'L6']
CIRCLES = [('T', 31.6, 'L1', 'third wheel'), ('F', 9.2, 'L1', 'fourth pinion'),
           ('Bz', 47.4, 'L2', 'barrel'), ('C', 12.9, 'L2', 'centre pinion'),
           ('C', 35.4, 'L3', 'centre wheel'), ('T', 9.2, 'L3', 'third pinion'),
           ('F', 31.4, 'L4', 'fourth wheel'), ('E', 8.7, 'L4', 'escape pinion'),
           ('E', 24.4, 'L5', 'escape wheel'), ('PV', 16.0, 'L5', 'pallet fork'), ('B', 9.0, 'L5', 'roller'),
           ('PV', 8.5, 'L5c', 'pallet cock'),
           ('B', 43.0, 'L6', 'balance')]
MESH = {frozenset(x) for x in [('barrel', 'centre pinion'), ('centre wheel', 'third pinion'), ('third wheel', 'fourth pinion'),
                                ('fourth wheel', 'escape pinion'), ('escape wheel', 'pallet fork'), ('pallet fork', 'roller')]}


def positions(a):
    dv = lambda t: np.stack([np.cos(t), np.sin(t)], -1)
    P = {'C': np.zeros((len(a), 2)), 'Bz': CD['bar_cen']*dv(a[:, 0]), 'T': CD['cen_thi']*dv(a[:, 1])}
    P['F'] = P['T'] + CD['thi_fou']*dv(a[:, 2])
    P['E'] = P['F'] + CD['fou_esc']*dv(a[:, 3])
    P['PV'] = P['E'] + CD['esc_pal']*dv(a[:, 4])
    P['B'] = P['PV'] + CD['pal_bal']*dv(a[:, 4])
    return P


def constraints(P):
    d = lambda p, q: np.linalg.norm(P[p] - P[q], axis=1)
    cons, names = [], []
    for ar, r, lv, nm in CIRCLES:
        cons.append(PLATE_R - 5 - (np.linalg.norm(P[ar], axis=1) + r)); names.append('plate/' + nm)
    for i, (a1, r1, l1, n1) in enumerate(CIRCLES):
        for a2, r2, l2, n2 in CIRCLES[i+1:]:
            if l1 == l2 and a1 != a2 and frozenset((n1, n2)) not in MESH:
                cons.append(d(a1, a2) - r1 - r2 - GAP); names.append(n1 + ' / ' + n2)
    for ar, (rr, top) in ARBORS.items():
        for a2, r2, l2, n2 in CIRCLES:
            if a2 != ar and ORDER.index(l2) <= ORDER.index(top):
                cons.append(d(ar, a2) - r2 - rr - GAP); names.append('arbor ' + ar + ' / ' + n2)
    return np.stack(cons, 1), names


def solve(n=800000, seed=5):
    rng = np.random.default_rng(seed)
    a = rng.uniform(0, 2*np.pi, (n, 5))
    S, names = constraints(positions(a))
    score = S.min(1)
    best = a[np.argsort(score)[-200:]]
    # local refinement around the best candidates
    for step in [0.05, 0.02, 0.008, 0.003]:
        cand = np.repeat(best, 400, 0) + rng.normal(0, step, (len(best)*400, 5))
        cand = np.vstack([best, cand])
        S, _ = constraints(positions(cand))
        sc = S.min(1)
        best = cand[np.argsort(sc)[-200:]]
    S, names = constraints(positions(best[-1:]))
    s = S[0]
    print('minimum clearance beyond the required gap: %.2f mm' % s.min())
    print('tightest:', [(names[k], round(float(s[k]), 2)) for k in np.argsort(s)[:5]])
    P = positions(best[-1:])
    out = {k: [round(float(v[0, 0]), 3), round(float(v[0, 1]), 3)] for k, v in P.items()}
    for k, v in out.items():
        print(f'{k:3s} {v[0]:8.2f} {v[1]:8.2f}  r={np.hypot(*v):6.1f}')
    return out


if __name__ == '__main__':
    json.dump(solve(), open('layout.json', 'w'), indent=1)
