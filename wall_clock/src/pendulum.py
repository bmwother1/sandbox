"""Pendulum: period of the real (compound) pendulum, and where the bob must sit for exactly 1.000 s.

Parts, hanging from the anchor arbor:
  hub      printed, clamps the anchor arbor and holds the top of the rod
  rod      M5 steel threaded rod, 300 mm
  bob      printed disc (80 mm across, 24 mm thick) filled with 4.5 mm steel BBs, sliding on the rod
  nut      printed thumb nut around an M5 nut, under the bob: turn it to raise or lower the bob (regulation)
A full swing (there and back) takes 1 s, so it ticks twice a second.
"""
import math

G = 9.80665                     # standard gravity; your local value moves the bob by a fraction of a millimetre
T_TARGET = 1.000                # s, one full swing

ROD_DENS = 0.124e-3             # kg per mm of M5 steel threaded rod
ROD_TOP = 22.0                  # rod starts this far below the pivot (inside the hub)
ROD_LEN = 300.0
HUB_M, HUB_Y = 0.014, 12.0      # printed hub: mass, centre of mass below the pivot
BOB_D, BOB_T = 80.0, 24.0       # outside diameter and thickness
BOB_WALL = 2.4
BB_BULK = 4.8e-6                # kg/mm^3: 4.5 mm steel BBs poured in (7.85 g/cc steel, ~61 % packing)
SAND_BULK = 1.6e-6
PLA = 1.24e-6
NUT_M, NUT_BELOW = 0.012, 18.0  # thumb nut + M5 nut: mass, centre this far below the bob centre


def bob_masses(fill=BB_BULK):
    ri = BOB_D/2 - BOB_WALL
    ti = BOB_T - 2*BOB_WALL
    cav = math.pi*ri**2*ti - math.pi*4.6**2*ti            # minus the rod tube
    shell = (math.pi*(BOB_D/2)**2*BOB_T - math.pi*ri**2*ti - math.pi*2.75**2*BOB_T)*PLA*0.85
    return shell, cav*fill, ri


def period(h, fill=BB_BULK, rod_len=ROD_LEN):
    """h = bob centre below the pivot (mm). Returns (T seconds, total mass kg, effective length mm)."""
    shell, filling, ri = bob_masses(fill)
    mb = shell + filling
    kb2 = (shell*(BOB_D/2)**2/2*1.15 + filling*ri**2/2)/mb   # disc turning in its own plane: k^2 = r^2/2
    mr = ROD_DENS*rod_len
    yr = ROD_TOP + rod_len/2
    I = HUB_M*HUB_Y**2 + mr*(rod_len**2/12 + yr**2) + mb*(h**2 + kb2) + NUT_M*(h + NUT_BELOW)**2   # kg mm^2
    M = HUB_M + mr + mb + NUT_M
    cm = (HUB_M*HUB_Y + mr*yr + mb*h + NUT_M*(h + NUT_BELOW))/M
    Leq = I/(M*cm)
    T = 2*math.pi*math.sqrt(Leq/1000/G)
    return T, M, Leq, mb


def bob_height(fill=BB_BULK, target=T_TARGET):
    lo, hi = 150.0, 300.0
    for _ in range(60):
        mid = (lo + hi)/2
        if period(mid, fill)[0] < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi)/2


if __name__ == '__main__':
    for name, f in [('steel BBs', BB_BULK), ('sand', SAND_BULK)]:
        h = bob_height(f)
        T, M, L, mb = period(h, f)
        dT = (period(h + 1, f)[0] - T)/T*86400
        print('%-10s bob centre %.1f mm below pivot, bob %.0f g, pendulum %.0f g, equivalent length %.1f mm; 1 mm lower = %.0f s/day slower'
              % (name, h, mb*1000, M*1000, L, dT))
