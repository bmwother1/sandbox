"""Weight-driven wall clock with a 1-second pendulum, Graham deadbeat escapement, hour, minute and seconds hands.

Units mm. Assembly frame, seen from the front: centre (minute/hour) arbor at the origin, +y up, +z towards you.
Back plate inner face at z = 0, front plate inner face at z = S. The wall is at z = WALL.
Run:  python3 build.py      -> ../stl/*.stl, ../assembly.glb, ../parts.json
"""
import json, math, os
import numpy as np
import trimesh
import manifold3d as mf
from shapely.geometry import Point, Polygon, LineString, MultiPolygon, box
from shapely.ops import unary_union
from shapely import affinity

import gears
import escapement as esc
import pendulum as pend

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'stl')
os.makedirs(OUT, exist_ok=True)
mf.set_circular_segments(96)

# ---------------------------------------------------------------- fits (check them with the fit test)
BEARING_D, BEARING_H = 6.1, 2.6        # MR63ZZ 3x6x2.5 in a pocket with a little room
ROD_PRESS = 2.95                       # printed part pressed onto the 3 mm rod
ROD_SLIDE = 3.25                       # printed part that must turn or slide on the rod
BEAR_RELIEF = 4.6                      # hole behind each bearing: clear of its inner ring
FACE_D = 3.6                           # ends pressing on a bearing narrow to this, so they touch only the inner ring
ENDSHAKE = 0.4                         # axial play of every arbor between its two bearings
SPACER_R = 3.0                         # spacer tubes on the arbors: 6 mm across, walls 1.4 mm
M3_PILOT, M3_CLEAR = 2.6, 3.4          # screw threads straight into a printed pilot hole
HEAD_D, HEAD_H = 5.7, 1.65             # ISO 7380 M3 button head
CBORE_D, CBORE_H = 6.4, 1.9            # counterbore that hides a button head
M3_NUT_AF, M3_NUT_T = 5.7, 2.6         # nut trap (M3 nut is 5.5 AF x 2.4)
M5_CLEAR, M5_NUT_AF, M5_NUT_T = 5.5, 8.2, 4.3

# ---------------------------------------------------------------- frame
PLATE_T = 6.0
S = 47.0                               # gap between the plates (inner faces)
FZ = S + PLATE_T                       # front plate outer face
STANDOFF = 40.0                        # back plate to wall
WALL = -PLATE_T - STANDOFF
ZP = -20.0                             # plane the pendulum swings in (behind the back plate)

# ---------------------------------------------------------------- layout (front view)
# Train: great wheel G (with the weight drum) -> centre C (1 turn an hour) -> third T -> fourth F (1 turn a minute,
# seconds hand) -> escape wheel E (1 turn in 30 s) -> anchor A, which carries the pendulum.
C = np.array([0.0, 0.0])
G = np.array([-48.0, 0.0])             # great wheel 48 x m1.5 with centre pinion 16 x m1.5: (48 + 16)/2*1.5 = 48
F = np.array([0.0, 50.0])
_y = (45.0**2 - 42.5**2 + 50.0**2)/(2*50.0)
T = np.array([math.sqrt(45.0**2 - _y**2), _y])   # 45 from C (64 + 8)/2*1.25, 42.5 from F (60 + 8)/2*1.25
E = np.array([0.0, 95.0])              # 45 above F: (48 + 24)/2*1.25
A = E + np.array([0.0, esc.D])         # anchor pivot: the pallets embrace 7.5 teeth
M = np.array([37.5*math.cos(math.radians(-60)), 37.5*math.sin(math.radians(-60))])   # minute wheel stud
LAY = dict(C=C, G=G, F=F, T=T, E=E, A=A, M=M)

# ---------------------------------------------------------------- levels (z between the plates)
Z = dict(esc=(2.0, 6.0), ep=(6.0, 11.6), fw=(6.8, 10.8), fp=(10.8, 16.4), tw=(11.6, 15.6), tp=(15.6, 21.2),
         cw=(16.4, 20.4), cp=(20.4, 26.0), gw=(21.2, 25.2), gw_boss=(25.2, 26.0), click=(25.4, 29.6),
         rat=(26.0, 30.0), hexk=(30.0, 33.0), drum=(30.0, S - 0.4))
DRUM_R, DRUM_FL = 22.0, 26.5           # drum core and flange radius
CORD_D = 1.0                           # braided line
DRUM_ZONE = (31.2, 42.0)               # where the line winds: one neat layer of 10 turns, with room to spare
DRUM_CHAMFER = DRUM_FL - DRUM_R - 0.6   # the front flange rises at 45 deg from the end of the zone (prints without support)
# in front of the front plate (motion works, dial, hands)
MZ = dict(collar=(FZ + 0.4, FZ + 2.4), cannon_face=(FZ + 2.4, FZ + 3.0), cannon_t=(FZ + 3.0, FZ + 7.0),
          mw=(FZ + 3.4, FZ + 6.6), mp=(FZ + 6.6, FZ + 11.6), hw=(FZ + 7.6, FZ + 10.8),
          dial=(FZ + 11.6, FZ + 14.0), sec=(FZ + 15.2, FZ + 16.4), hour=(FZ + 17.2, FZ + 18.6),
          minute=(FZ + 19.0, FZ + 21.0), cap=(FZ + 26.0, FZ + 29.6))
MARK_H = 0.6                           # raised numerals and ticks on the dial
SQUARE_AF = 7.0
SQUARE_TOP = MZ['hour'][0] - 1.0       # winding square stops under the hour hand
POST_Z1 = MZ['dial'][0]                # dial posts on the front plate reach the back of the dial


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


def union(ms):
    ms = [m for m in ms if m is not None]
    return mf.Manifold.batch_boolean(ms, mf.OpType.Add) if len(ms) > 1 else ms[0]


def bearing_tube(r_out, r_in, z0, z1, x, y, lo=False, hi=False, foot=0.15):
    """Spacer tube; an end pressing on a bearing narrows to FACE_D so it touches only the inner ring."""
    n = int(lo) + int(hi)
    if not n:
        return cyl(r_out, z0, z1, x, y) - cyl(r_in, z0 - 1, z1 + 1, x, y)
    t = min(r_out - FACE_D/2, ((z1 - z0) - 0.12)/n - foot)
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


def place(g2d, center, angle_deg=0.0):
    g = affinity.rotate(g2d, angle_deg, origin=(0, 0))
    return affinity.translate(g, center[0], center[1])


def polar(r, deg):
    t = math.radians(deg)
    return np.array([r*math.cos(t), r*math.sin(t)])


def hexagon(af):
    return Polygon([tuple(polar(af/math.sqrt(3), 30 + 60*k)) for k in range(6)])


def bore(g, d=ROD_PRESS):
    return g.difference(disk(d/2, res=32))


def largest(g):
    return max(g.geoms, key=lambda q: q.area) if hasattr(g, 'geoms') else g


# ---------------------------------------------------------------- gears
def pair(Nw, Np, m, leaf=0.38):
    W, wi = gears.wheel(Nw, m, Np)
    P_, pi_ = gears.pinion(Np, m, wi['addendum'], thick=leaf)
    return W, wi, P_, pi_


GW_W, GW_I, CP_P, CP_I = pair(48, 16, 1.5)     # great wheel -> centre pinion   (x3)
# 8-leaf pinions get thinner leaves (0.30 of the pitch): they still mesh with parts 0.1 mm oversize on arbors 0.2 mm too close
CW_W, CW_I, TP_P, TP_I = pair(64, 8, 1.25, leaf=0.30)     # centre wheel -> third pinion   (x8)
TW_W, TW_I, FP_P, FP_I = pair(60, 8, 1.25, leaf=0.30)     # third wheel -> fourth pinion   (x7.5)
FW_W, FW_I, EP_P, EP_I = pair(48, 24, 1.25)    # fourth wheel -> escape pinion  (x2)
# motion works: the pinions drive here, so both members get rounded (wheel-type) teeth with deep roots
# (thinner teeth, 0.40 of the pitch: the hands carry no load, and the play keeps them free with parts printed oversize)
CN_W, CN_I = gears.wheel(15, 1.25, 45, thick=0.40, ded=2.0)
MW_W, MW_I = gears.wheel(45, 1.25, 15, thick=0.40, ded=2.0)
MP_W, MP_I = gears.wheel(12, 1.25, 48, thick=0.40, ded=2.0)
HW_W, HW_I = gears.wheel(48, 1.25, 12, thick=0.40, ded=2.0)
TRAIN = dict(great_to_centre=48/16, centre_to_third=64/8, third_to_fourth=60/8, fourth_to_escape=48/24,
             cannon_to_minute=45/15, minute_to_hour=48/12)


def spoked(W, info, hub, n=5, rim=3.0, width=3.0):
    return gears.spokes(W, hub, info['root'] - rim, n, width)


def phase(fixed_world, local, centre, n, steps=48):
    """Rotation (deg) of `local` about its own centre, placed at `centre`, that sits it in mesh with `fixed_world`."""
    best = (1e9, 0.0)
    for i in range(steps):
        a = i/steps*360.0/n
        ov = fixed_world.intersection(place(local, centre, a)).area
        if ov < best[0] - 1e-9:
            best = (ov, a)
    return best[1]


# ---------------------------------------------------------------- parts registry
parts = {}


def add(name, mesh, arbor=None, material='PLA', qty=1, note='', flip=False, moving=True, group='movement', colour=None, print_mesh=None):
    """mesh: the part where it sits in the clock. flip: print it upside down. print_mesh: already in print orientation."""
    parts[name] = dict(mesh=mesh, arbor=arbor, material=material, qty=qty, note=note, flip=flip, moving=moving,
                       group=group, colour=colour, print_mesh=print_mesh)


# ---------------------------------------------------------------- escapement (world pose)
ENT, EXT, PINFO = esc.pallets()
EW_LOCAL = esc.carved_wheel()
RIM_IN = min(math.hypot(x, y) for x, y in EW_LOCAL.exterior.coords) - 3.2
ANCHOR_HUB = 8.0


def anchor_local():
    al = PINFO['a_entry'][1]; axx = PINFO['a_exit'][0]
    rm_e = (PINFO['r_entry_inner'] + PINFO['r_entry_lock'])/2
    rm_x = (PINFO['r_exit_lock'] + PINFO['r_exit_outer'])/2
    P_ = esc.P
    pe = P_ + esc.polar(rm_e, al + esc.LOCK_ARC + 6 + 4.5); px = P_ + esc.polar(rm_x, axx - esc.LOCK_ARC - 6 - 4.5)
    be = P_ + esc.polar(rm_e, al + esc.LOCK_ARC + 5.5); bx = P_ + esc.polar(rm_x, axx - esc.LOCK_ARC - 5.5)
    ke = P_ + esc.polar(28, al + esc.LOCK_ARC + 20); kx = P_ + esc.polar(28, axx - esc.LOCK_ARC - 20)
    arms = unary_union([disk(ANCHOR_HUB, *P_), capsule(P_, ke, 8), capsule(ke, pe, 6), capsule(P_, kx, 8), capsule(kx, px, 6),
                        capsule(be, pe, 2.2), capsule(bx, px, 2.2)])
    return unary_union([arms, ENT, EXT]), arms.difference(unary_union([ENT, EXT]))


ANCHOR_L, ARMS_L = anchor_local()
to_world = lambda g: affinity.translate(g, E[0], E[1])          # escapement local frame -> world (wheel centre at E)


def esc_pose():
    """Anchor upright (pendulum hanging straight), wheel resting where the simulation puts it."""
    import esc_sim
    tr = esc_sim.run(EW_LOCAL, [ENT, EXT], esc.P, amp=4.0, cycles=0.5, dalpha=0.1)
    a, w = min(((abs(t[1]), t[2]) for t in tr if t[0] == 0), key=lambda q: q[0])
    return w


W_POSE = esc_pose()
EW_WORLD = to_world(affinity.rotate(EW_LOCAL, W_POSE, origin=(0, 0)))

# ---------------------------------------------------------------- wheel + pinion parts (each one print)
HUB_PAD = 0.6                         # wheel hub reaches this far beyond the pinion tips, so the pinion stands on solid wheel


def gear_part(name, arbor, pieces, note, flip=False, colour=None):
    """pieces: (2D geometry centred at the origin, z0, z1, rotation deg)."""
    c = LAY[arbor]
    ms = [ext(place(bore(pc[0]), c, pc[3]), pc[1], pc[2]) for pc in pieces]
    add(name, union(ms), arbor=arbor, note=note, flip=flip, colour=colour)


# phases so that every pair is drawn in mesh
ph = {}
ph['ep'] = 0.0
ph['fw'] = phase(place(EP_P, E, ph['ep']), FW_W, F, 48)
ph['fp'] = 0.0
ph['tw'] = phase(place(FP_P, F, ph['fp'] + ph['fw']), TW_W, T, 60)
ph['tp'] = 0.0
ph['cw'] = phase(place(TP_P, T, ph['tp'] + ph['tw']), CW_W, C, 64)
ph['cp'] = 0.0
ph['gw'] = phase(place(CP_P, C, ph['cp'] + ph['cw']), GW_W, G, 48)

# escape wheel and its pinion: the carved wheel lies in the escapement frame; the pinion turns with it
# the carved outline has points micrometres apart: thin them to 5 um so the STL's 32-bit floats keep the mesh closed
ew2d = gears.spokes(EW_LOCAL.simplify(0.005), EP_I['tip'] + HUB_PAD + 0.4, RIM_IN, 6, 3.0)
add('escape_wheel', union([ext(bore(to_world(affinity.rotate(ew2d, W_POSE, origin=(0, 0)))), *Z['esc']),
                           ext(place(bore(EP_P), E, ph['ep'] + W_POSE), *Z['ep'])]), arbor='E',
    note='Escape wheel (30 teeth) with its pinion (24). Print wheel-side down.', colour=(200, 160, 80))
add('anchor', ext(bore(to_world(ANCHOR_L)), *Z['esc']), arbor='A',
    note='Anchor (pallets). The two pallet faces must be smooth: clean off any blob or seam.', colour=(150, 156, 166))
gear_part('fourth_wheel', 'F', [(spoked(FW_W, FW_I, FP_I['tip'] + HUB_PAD + 0.8), *Z['fw'], ph['fw']), (FP_P, *Z['fp'], ph['fw'] + ph['fp'])],
          'Fourth wheel (48) with its pinion (8). Turns once a minute and carries the seconds hand. Print wheel-side down.', colour=(200, 160, 80))
gear_part('third_wheel', 'T', [(spoked(TW_W, TW_I, TP_I['tip'] + HUB_PAD + 0.8), *Z['tw'], ph['tw']), (TP_P, *Z['tp'], ph['tw'] + ph['tp'])],
          'Third wheel (60) with its pinion (8). Print wheel-side down.', colour=(200, 160, 80))
gear_part('centre_wheel', 'C', [(spoked(CW_W, CW_I, CP_I['tip'] + HUB_PAD + 1.0, n=6), *Z['cw'], ph['cw']), (CP_P, *Z['cp'], ph['cw'] + ph['cp'])],
          'Centre wheel (64) with its pinion (16). Turns once an hour. Print wheel-side down.', colour=(200, 160, 80))

# ---------------------------------------------------------------- great wheel, click, ratchet, drum
RAT_N, RAT_TIP, RAT_ROOT = 20, 17.0, 14.6
RAT_PITCH = 360.0/RAT_N


def ratchet_2d():
    """Running, the drum drives the ratchet anticlockwise (seen from the front). Each tooth's steep face is its
    anticlockwise side (at 90 deg + k*18) and pushes the click's nose. Winding turns it clockwise: the sloping backs
    lift the click over."""
    pts = []
    for k in range(RAT_N):
        a0 = 90.0 + k*RAT_PITCH                       # steep face
        pts += [tuple(polar(RAT_ROOT, a0 - RAT_PITCH + 0.8))]
        pts += [tuple(polar(RAT_ROOT + (RAT_TIP - RAT_ROOT)*f, a0 - RAT_PITCH + 0.8 + f*(RAT_PITCH - 1.0))) for f in np.linspace(0.1, 1, 8)]
        pts += [tuple(polar(RAT_ROOT, a0))]
    return Polygon(pts).buffer(0)


RAT2D = ratchet_2d()
# Click, in the great-wheel frame (G at the origin, wheel at rotation 0). The nose drops into the gap just
# anticlockwise of the steep face at 90 deg. The pivot sits clockwise of the nose and a little inside the line the
# tooth pushes along, so the push pulls the nose deeper into the gap (it cannot be knocked out under load).
PIN_R = 1.75
PIVOT = polar(22.5, 30.0)
CLICK_K = np.array([-1.6, 19.4])
SPRING_END = np.array([13.5, 19.75])   # 2 mm clear of the click's arm: lifted for winding, the arm stays 2 mm from the post
SPRING_W = 1.1
SPRING_POST_R = 1.6
SPRING_PRELOAD = 0.6
SPRING_POST = SPRING_END + np.array([0.0, SPRING_W/2 + SPRING_POST_R - SPRING_PRELOAD])


def click_2d(spring_free=True):
    gap = Polygon([tuple(polar(r, a)) for r, a in [(RAT_ROOT + 0.3, 90.15), (RAT_TIP + 3.2, 90.15), (RAT_TIP + 3.2, 98.0), (RAT_ROOT + 0.3, 98.0)]])
    nose = gap.difference(RAT2D.buffer(0.2))
    rigid = unary_union([disk(3.8, *PIVOT), capsule(PIVOT, CLICK_K, 5.0), disk(2.6, *CLICK_K)]).difference(disk(RAT_TIP + 0.5))
    end = SPRING_END if spring_free else SPRING_END
    spring = LineString([(-3.0, 21.6), (6.0, 24.0), tuple(end)]).buffer(SPRING_W/2, 16)
    c = unary_union([nose, rigid, spring]).difference(disk(PIN_R + 0.2, *PIVOT))
    return largest(c)


CLICK2D = click_2d()
# solid web under the click's pin and the spring post (they would otherwise stand over a spoke window)
GW_PAD = unary_union([disk(PIN_R + 2.4, *PIVOT), disk(SPRING_POST_R + 2.2, *SPRING_POST), capsule(PIVOT, SPRING_POST, 5.0),
                      capsule(polar(8.0, 30.0), PIVOT, 5.0)])
add('great_wheel', union([ext(place(spoked(GW_W, GW_I, 9.0, n=6).union(GW_PAD).difference(disk(ROD_SLIDE/2)), G, ph['gw']), *Z['gw']),
                          ext(place(disk(6.0).difference(disk(ROD_SLIDE/2)), G), Z['gw'][1] - 0.01, Z['gw_boss'][1]),
                          cyl(PIN_R, Z['gw'][1] - 0.01, Z['click'][1], *(G + esc.rot(PIVOT, ph['gw']))),
                          cyl(SPRING_POST_R, Z['gw'][1] - 0.01, Z['click'][1], *(G + esc.rot(SPRING_POST, ph['gw'])))]), arbor='G',
    note='Great wheel (48). Turns freely on the steel rod (only while you wind). The click pivots on its pin. '
         'Print with the plain face down, pins up.', colour=(200, 160, 80))
add('click', ext(place(CLICK2D, G, ph['gw']), Z['click'][0], Z['click'][1] - 0.2), arbor='G', material='PETG',
    note='Click with its own spring arm. Drops onto the pin on the great wheel; the arm rests against the second pin. '
         'PETG is best (PLA works).', colour=(90, 95, 105))
add('ratchet', union([ext(place(bore(RAT2D), G, ph['gw']), *Z['rat']), ext(place(bore(hexagon(8.0)), G), Z['rat'][1] - 0.01, Z['hexk'][1])]),
    arbor='G', note='Ratchet (20). Its hex locks into the back of the drum. Print teeth-side down.', colour=(150, 156, 166))

# drum: back flange, core, chamfered front flange, then the tube through the front plate and the winding square
DZ = Z['drum']
drum = union([cyl(DRUM_FL, DZ[0], DRUM_ZONE[0], *G), cyl(DRUM_R, DRUM_ZONE[0] - 0.01, DRUM_ZONE[1], *G),
              cone(DRUM_R + 0.6, DRUM_FL, DRUM_ZONE[1] - 0.001, DRUM_ZONE[1] + DRUM_CHAMFER, *G),
              cyl(DRUM_FL, DRUM_ZONE[1] + DRUM_CHAMFER - 0.001, DZ[1] - 0.4, *G), cyl(7.5, DZ[1] - 0.41, DZ[1], *G),
              cyl(5.0, DZ[1] - 0.01, FZ + 0.6, *G),
              ext(place(Polygon([(-SQUARE_AF/2, -SQUARE_AF/2), (SQUARE_AF/2, -SQUARE_AF/2), (SQUARE_AF/2, SQUARE_AF/2), (-SQUARE_AF/2, SQUARE_AF/2)]), G),
                  FZ + 0.6 - 0.01, SQUARE_TOP)])
drum = drum - ext(place(hexagon(8.0).buffer(0.1, join_style=2), G), DZ[0] - 1, Z['hexk'][1] + 0.2) - cyl(ROD_PRESS/2, DZ[0] - 1, SQUARE_TOP + 1, *G)
# line anchor: a 2 mm hole straight across the core, off-centre so it misses the rod
CORD_HOLE_Z = DRUM_ZONE[0] + 1.6
hole = mf.Manifold.cylinder(2*DRUM_R + 4, 1.1, 1.1).rotate([0, 90, 0]).translate([G[0] - DRUM_R - 2, G[1] + 12.0, CORD_HOLE_Z])
drum = drum - hole
add('drum', drum, arbor='G', note='Drum with its winding square, one piece. The line threads through the hole across the core '
    'and is knotted. Print back flange down.', colour=(214, 180, 98))

# ---------------------------------------------------------------- motion works and hands (front)
CANNON_R, CANNON_BORE = 3.8, 3.25
D_R, D_FLAT = 3.2, 2.5                        # D-shaped end of the cannon pipe that keys the minute hand
HOUR_BORE, HOUR_PIPE_R = 2*CANNON_R + 0.4, CANNON_R + 0.2 + 1.4


def d_shape(r, flat, grow=0.0):
    return disk(r + grow).intersection(box(-r - 1, -r - 1, flat + grow, r + 1))


ph['mw'] = phase(place(CN_W, C, 0.0), MW_W, M, 45)
ph['hw'] = phase(place(MP_W, M, ph['mw']), HW_W, C, 48)
add('drive_collar', cyl(4.0, *MZ['collar']) - cyl(ROD_PRESS/2, MZ['collar'][0] - 1, MZ['collar'][1] + 1), arbor='C',
    note='Pressed onto the centre rod just in front of the front plate. The cannon pinion is pressed against it by the '
         'spring: that friction drives the hands, and lets you set them.', group='motion works')
# the teeth start right at the friction face, so the pinion prints flat on its teeth with nothing overhanging
cannon = union([ext(place(CN_W, C), MZ['cannon_face'][0], MZ['cannon_t'][1]),
                cyl(CANNON_R, MZ['cannon_t'][1] - 0.01, MZ['minute'][0]),
                ext(d_shape(D_R, D_FLAT), MZ['minute'][0] - 0.01, MZ['minute'][1])]) - cyl(CANNON_BORE/2, MZ['collar'][0], MZ['cap'][1])
add('cannon_pinion', cannon, arbor='C', note='Cannon pinion (15) with the pipe that carries the minute hand. Turns on the rod. '
    'Print teeth down.', group='motion works', colour=(150, 156, 166))
STUD_R = 2.6
add('minute_wheel', union([ext(place(MW_W.difference(disk(STUD_R + 0.25)), M, ph['mw']), *MZ['mw']),
                           ext(place(MP_W.difference(disk(STUD_R + 0.25)), M, ph['mw']), MZ['mw'][1] - 0.01, MZ['mp'][1])]),
    arbor='M', note='Minute wheel (45) with its pinion (12). Turns on the stud on the front plate. Print wheel down.',
    group='motion works', colour=(150, 156, 166))
add('hour_wheel', union([ext(place(spoked(HW_W, HW_I, HOUR_PIPE_R + 1.5, n=5).difference(disk(HOUR_BORE/2)), C, ph['hw']), *MZ['hw']),
                         cyl(HOUR_PIPE_R, MZ['hw'][1] - 0.01, MZ['hour'][1]) - cyl(HOUR_BORE/2, MZ['hw'][0], MZ['hour'][1] + 1)]),
    arbor='C', note='Hour wheel (48) with the pipe that carries the hour hand. Turns on the cannon pipe. Print wheel down.',
    group='motion works', colour=(150, 156, 166))
add('stud_washer', cyl(5.0, MZ['mp'][1] + 0.2, MZ['mp'][1] + 1.0, *M) - cyl(M3_CLEAR/2, MZ['mp'][1], MZ['mp'][1] + 2, *M),
    note='Washer under the screw that keeps the minute wheel on its stud.', moving=False, group='motion works')

# hands
HAND_COL = (30, 30, 34)


def hand_minute():
    blade = Polygon([(-2.0, 4.0), (2.0, 4.0), (0.6, 92.0), (0.0, 95.0), (-0.6, 92.0)])
    loz = Polygon([(0, 62), (2.4, 70), (0, 80), (-2.4, 70)]).difference(Polygon([(0, 65.5), (1.1, 70), (0, 76), (-1.1, 70)]))
    tail = unary_union([capsule((0, 0), (0, -16), 3.2), disk(4.2, 0, -18)])
    return unary_union([blade, loz, tail, disk(5.0)])


def hand_hour():
    blade = Polygon([(-2.4, 4.0), (2.4, 4.0), (1.2, 44.0), (-1.2, 44.0)])
    spade = unary_union([Point(0, 54).buffer(7.0, 48), Polygon([(-1.5, 44), (1.5, 44), (0, 69)]),
                         Polygon([(-3.2, 58), (3.2, 58), (0, 69)])])
    spade = spade.difference(Point(0, 53.5).buffer(3.6, 32)).difference(Polygon([(0, 46.4), (1.2, 49), (0, 50.5), (-1.2, 49)]))
    tail = unary_union([capsule((0, 0), (0, -12), 3.6), disk(4.6, 0, -14)])
    return unary_union([blade, spade, tail, disk(HOUR_PIPE_R + 2.2)])


def hand_seconds():
    return unary_union([Polygon([(-1.0, 0), (1.0, 0), (0.5, 21.0), (-0.5, 21.0)]), capsule((0, 0), (0, -7), 1.6), disk(2.2, 0, -7.5), disk(3.4)])


HAND_ANGLES = dict(hour=-(10 + 10/60)*30, minute=-10*6, seconds=-30*6)     # drawn at 10:10:30
mh = hand_minute().difference(d_shape(D_R, D_FLAT, 0.12))
add('minute_hand', union([ext(place(mh, C, HAND_ANGLES['minute']), MZ['minute'][0] + 0.6, MZ['minute'][1]),
                          ext(place(disk(4.8).difference(d_shape(D_R, D_FLAT, 0.12)), C, HAND_ANGLES['minute']), MZ['minute'][0], MZ['minute'][0] + 0.61)]),
    arbor='C', note='Minute hand. Its D-shaped hole fits the end of the cannon pipe. Print flat, boss up.', group='hands',
    colour=HAND_COL, flip=True)
hh = hand_hour().difference(disk(HOUR_PIPE_R - 0.05, res=64))
add('hour_hand', ext(place(hh, C, HAND_ANGLES['hour']), *MZ['hour']), arbor='C', note='Hour hand. Press it onto the hour pipe. Print flat.',
    group='hands', colour=HAND_COL)
add('seconds_hand', ext(place(hand_seconds().difference(disk(ROD_PRESS/2, res=32)), F, HAND_ANGLES['seconds']), *MZ['sec']), arbor='F',
    note='Seconds hand. Press it onto the end of the fourth-wheel rod. Print flat.', group='hands', colour=HAND_COL)
add('end_cap', union([cyl(3.6, MZ['cap'][0], MZ['cap'][1] - 1.0), cone(3.6, 2.2, MZ['cap'][1] - 1.01, MZ['cap'][1])]) -
    cyl(ROD_PRESS/2, MZ['cap'][0] - 1, MZ['cap'][1] - 0.8), arbor='C',
    note='Cap pressed onto the end of the centre rod. It holds the spring that presses the minute hand and cannon pinion back.',
    group='hands', colour=HAND_COL)

# ---------------------------------------------------------------- dial
DIAL_IN, DIAL_OUT = 76.0, 100.0
SUB_IN, SUB_OUT = 18.5, 26.0
POSTS_DIAL = [polar(88.0, a) for a in (45, 135, 225, 315)]


def roman(n):
    return {1: 'I', 2: 'II', 3: 'III', 4: 'IIII', 5: 'V', 6: 'VI', 7: 'VII', 8: 'VIII', 9: 'IX', 10: 'X', 11: 'XI', 12: 'XII'}[n]


THICK, THIN, SERIF = 2.0, 1.0, 0.9
GH = 12.0           # glyph height


def glyph(ch):
    """Classic Roman capital from strokes: thick downstrokes, thin upstrokes, bar serifs. Local box: x from 0, y 0..GH."""
    h = GH
    if ch == 'I':
        w = 4.0
        g = unary_union([box(w/2 - THICK/2, 0, w/2 + THICK/2, h), box(0, 0, w, SERIF), box(0, h - SERIF, w, h)])
    elif ch == 'V':
        w = 8.4
        g = unary_union([capsule((1.2, h - 0.4), (w/2, 0.5), THICK), capsule((w - 1.2, h - 0.4), (w/2, 0.5), THIN),
                         box(0, h - SERIF, 3.2, h), box(w - 2.6, h - SERIF, w, h)])
    else:  # X
        w = 8.4
        g = unary_union([capsule((1.3, h - 0.4), (w - 1.3, 0.4), THICK), capsule((w - 1.3, h - 0.4), (1.3, 0.4), THIN),
                         box(0, h - SERIF, 3.0, h), box(w - 3.0, h - SERIF, w, h), box(0, 0, 3.0, SERIF), box(w - 3.0, 0, w, SERIF)])
    g = g.intersection(box(0, 0, w, h))
    return g, w


def numeral(n):
    gs, x = [], 0.0
    for ch in roman(n):
        g, w = glyph(ch)
        gs.append(affinity.translate(g, x, 0))
        x += w + 0.7
    tot = x - 0.7
    return affinity.translate(unary_union(gs), -tot/2, 0), tot


def dial_2d():
    ring = disk(DIAL_OUT, res=256).difference(disk(DIAL_IN, res=256))
    sub = disk(SUB_OUT, *F, res=128).difference(disk(SUB_IN, *F, res=128))
    bridge = box(-6.0, F[1] + SUB_OUT - 2.0, 6.0, DIAL_IN + 2.0)
    base = unary_union([ring, sub, bridge])
    for p in POSTS_DIAL:
        base = base.difference(disk(M3_CLEAR/2, *p, res=32))
    marks = []
    R_NUM = 80.5                                     # numerals stand on this radius (their feet towards the centre)
    for n in range(1, 13):
        g, w = numeral(n)
        ang = 90 - n*30
        marks.append(place(affinity.translate(g, 0, R_NUM), (0, 0), ang - 90))
    # minute track: two rings and 60 ticks
    marks += [disk(98.8, res=256).difference(disk(98.0, res=256)), disk(95.6, res=256).difference(disk(94.8, res=256))]
    for k in range(60):
        a = 90 - k*6
        r0 = 94.8 if k % 5 else 93.6
        marks.append(place(box(-0.45 if k % 5 else -0.8, r0, 0.45 if k % 5 else 0.8, 98.8), (0, 0), a - 90))
    # seconds ring: 60 ticks, longer every 5 s
    for k in range(60):
        a = 90 - k*6
        r0 = SUB_OUT - (3.2 if k % 5 == 0 else 1.8)
        marks.append(place(box(-0.4 if k % 5 else -0.6, r0, 0.4 if k % 5 else 0.6, SUB_OUT - 0.6), F, a - 90))
    marks.append(disk(SUB_OUT - 0.6, *F, res=128).difference(disk(SUB_OUT - 1.4, *F, res=128)))
    marks = unary_union(marks).intersection(base).difference(unary_union([disk(3.6, *p) for p in POSTS_DIAL]))
    return base, marks


DIAL_BASE, DIAL_MARKS = dial_2d()
add('dial', union([ext(DIAL_BASE, *MZ['dial']), ext(DIAL_MARKS, MZ['dial'][1] - 0.01, MZ['dial'][1] + MARK_H)]),
    moving=False, note='Chapter ring with Roman numerals (IIII at four, as on most clocks) and the seconds ring, one piece. '
    'Print face up; for dark numerals, add a filament change at the layer where they start (%.1f mm).' % (MZ['dial'][1] - MZ['dial'][0]),
    group='dial', colour=(236, 232, 222))
# dark numerals for the pictures only (in the print they are the top 0.6 mm of the dial, after a filament change)
parts['dial_marks'] = dict(mesh=ext(DIAL_MARKS, MZ['dial'][1] + 0.005, MZ['dial'][1] + MARK_H + 0.02), arbor=None, material='PLA', qty=0,
                           note='', flip=False, moving=False, group='dial', colour=(30, 30, 34), copy=True, visual=True)

# ---------------------------------------------------------------- clearance map for pillars
moving = []          # (2D region swept by a moving part, z0, z1)


def mv(region, z):
    moving.append((region, z[0], z[1]))


mv(disk(esc.R + 0.3, *E), Z['esc'])
mv(unary_union([to_world(affinity.rotate(ANCHOR_L, a, origin=tuple(esc.P))) for a in np.arange(-10, 10.1, 1.0)]), Z['esc'])
for c, info, z in [(E, EP_I, Z['ep']), (F, FW_I, Z['fw']), (F, FP_I, Z['fp']), (T, TW_I, Z['tw']), (T, TP_I, Z['tp']),
                   (C, CW_I, Z['cw']), (C, CP_I, Z['cp']), (G, GW_I, Z['gw'])]:
    mv(disk(info['tip'] + 0.3, *c), z)
CLICK_REACH = max(math.hypot(x, y) for x, y in CLICK2D.exterior.coords)
mv(disk(CLICK_REACH + 0.5, *G), Z['click'])
mv(disk(RAT_TIP + 0.3, *G), Z['rat'])
mv(disk(DRUM_FL + 0.3, *G), Z['drum'])
CORD_X = G[0] - DRUM_R - CORD_D/2
mv(box(CORD_X - 4, -400, CORD_X + 4, G[1]), DRUM_ZONE)            # the line hanging from the drum
for k in 'AEFTCG':
    mv(disk(SPACER_R + 0.3, *LAY[k]), (0, S))
PILLAR_R = 5.0


def free_at(p, r):
    q = Point(*p).buffer(r)
    return all(not q.intersects(reg) for reg, z0, z1 in moving if z1 > 0 and z0 < S)


def pick_pillar(target, avoid, r=PILLAR_R + 1.5):
    best = None
    for dx in np.arange(-30, 30.1, 1.0):
        for dy in np.arange(-30, 30.1, 1.0):
            p = np.asarray(target) + [dx, dy]
            if not free_at(p, r) or any(np.linalg.norm(p - q) < 2*PILLAR_R + 4 for q in avoid):
                continue
            d = math.hypot(dx, dy)
            if best is None or d < best[0]:
                best = (d, p)
    assert best is not None, target
    return best[1]


PILLARS = []
for tgt in [(-38, 72), (44, 78), (-30, -32), (44, -14)]:
    PILLARS.append(pick_pillar(tgt, PILLARS))

# ---------------------------------------------------------------- plates
BAR = 12.0
STANDOFFS_TOP = [np.array([-40.0, 166.0]), np.array([40.0, 166.0])]
PADS = [np.array([-46.0, -20.0]), np.array([46.0, -20.0])]


def skeleton(nodes, links, node_r=10.0, bar=BAR):
    return unary_union([disk(node_r, *n) for n in nodes] + [capsule(a, b, bar) for a, b in links])


def nearest(p, cands):
    return min(cands, key=lambda q: np.linalg.norm(np.asarray(q) - p))


arb = [A, E, F, T, C, G]
back_links = [(A, E), (E, F), (F, C), (C, G), (C, T), (T, F), (A, STANDOFFS_TOP[0]), (A, STANDOFFS_TOP[1]),
              (STANDOFFS_TOP[0], STANDOFFS_TOP[1]), (G, PADS[0]), (C, PADS[1]), (T, PADS[1]), (G, PADS[0])]
back_links += [(p, nearest(p, [q for q in arb + PADS if np.linalg.norm(q - p) > 1])) for p in PILLARS]
back_links += [(PILLARS[0], E), (PILLARS[1], E), (PILLARS[2], C), (PILLARS[3], C)]
back2d = skeleton(arb + PILLARS + STANDOFFS_TOP + PADS, back_links)
back2d = unary_union([back2d] + [disk(9.0, *p) for p in STANDOFFS_TOP] + [disk(8.0, *p) for p in PADS])
front_links = [(A, E), (E, F), (F, C), (C, G), (C, T), (T, F), (C, M)] + [(p, nearest(p, arb + [M])) for p in POSTS_DIAL] + \
              [(POSTS_DIAL[0], T), (POSTS_DIAL[1], F), (POSTS_DIAL[2], G), (POSTS_DIAL[3], M)]
front_links += [(p, nearest(p, [q for q in arb + [M] + POSTS_DIAL if np.linalg.norm(q - p) > 1])) for p in PILLARS]
front_links += [(PILLARS[0], E), (PILLARS[1], E), (PILLARS[2], G), (PILLARS[3], C)]
front2d = skeleton(arb + [M] + PILLARS + POSTS_DIAL, front_links)

# back plate: bearings in its inner face, the standoffs to the wall on its outer face
bp = ext(back2d, -PLATE_T, 0)
for k in 'AEFTCG':
    bp = bp - cyl(BEARING_D/2, -BEARING_H, 1, *LAY[k]) - cyl(BEAR_RELIEF/2, -PLATE_T - 1, 1, *LAY[k])
for p in PILLARS:
    bp = bp - cyl(M3_CLEAR/2, -PLATE_T - 1, 1, *p) - cyl(CBORE_D/2, -PLATE_T - 1, -PLATE_T + CBORE_H, *p)
stand = []
for p in STANDOFFS_TOP:      # screwed to the wall through the standoff; the screwdriver reaches in from the front
    s_ = cyl(9.0, WALL, -PLATE_T + 0.01, *p) - cyl(4.6, WALL + 6.0, 1, *p) - cyl(2.4, WALL - 1, 1, *p)
    stand.append(s_)
for p in PADS:
    stand.append(cyl(7.0, WALL, -PLATE_T + 0.01, *p))
bp = union([bp - union([cyl(4.6, WALL + 6.0, 1, *p) for p in STANDOFFS_TOP])] + stand)
add('back_plate', bp, moving=False, note='Back plate with its three wall standoffs. The bearings press into the pockets in its '
    'inner face. Print inner face down (the standoffs point up).', flip=True, group='frame', colour=(226, 229, 233))

fp = ext(front2d, S, FZ)
for k in 'AEFTC':
    fp = fp - cyl(BEARING_D/2, S - 1, S + BEARING_H, *LAY[k]) - cyl(BEAR_RELIEF/2, S - 1, FZ + 1, *LAY[k])
fp = fp - cyl(5.3, S - 1, FZ + 1, *G)
for p in PILLARS:
    fp = fp - cyl(M3_CLEAR/2, S - 1, FZ + 1, *p) - cyl(CBORE_D/2, FZ - CBORE_H, FZ + 1, *p)
posts = [cyl(4.5, FZ - 0.01, POST_Z1, *p) - cyl(M3_PILOT/2, POST_Z1 - 10, POST_Z1 + 1, *p) for p in POSTS_DIAL]
stud = cyl(STUD_R, FZ - 0.01, MZ['mp'][1] + 0.2, *M) - cyl(M3_PILOT/2, MZ['mp'][1] - 8, MZ['mp'][1] + 1, *M)
fp = union([fp] + posts + [stud])
add('front_plate', fp, moving=False, note='Front plate with the dial posts and the minute-wheel stud. Bearings press into the '
    'pockets in its inner face. Print inner face down.', group='frame', colour=(226, 229, 233))
add('pillar', cyl(PILLAR_R, 0.0, S) - cyl(M3_PILOT/2, -1, 12) - cyl(M3_PILOT/2, S - 12, S + 1), qty=4, moving=False,
    note='Pillar between the plates (4 of these). M3 screw into each end.', group='frame', colour=(226, 229, 233))
for i, p in enumerate(PILLARS[1:], 1):     # assembly copies (exported once, qty 4)
    parts['pillar_%d' % i] = dict(mesh=cyl(PILLAR_R, 0.0, S, *p), arbor=None, material='PLA', qty=0, note='', flip=False,
                                  moving=False, group='frame', colour=(226, 229, 233), copy=True)
parts['pillar']['mesh'] = parts['pillar']['mesh'].translate([PILLARS[0][0], PILLARS[0][1], 0])

# ---------------------------------------------------------------- spacers between the plates
arbor_items = {}
for nm, p in parts.items():
    if p['arbor'] and p['arbor'] in 'AEFTCG' and p['moving']:
        bb = p['mesh'].bounding_box()
        if bb[2] < S and bb[5] > 0:
            z0 = Z['gw'][0] if nm == 'click' else bb[2]
            arbor_items.setdefault(p['arbor'], []).append((z0, min(bb[5], S), nm))
SPACERS = []
for a, items in sorted(arbor_items.items()):
    items = sorted(items)
    z = ENDSHAKE/2
    for z0, z1, nm in items:
        if z0 - z > 0.6:
            SPACERS.append((a, z, z0))
        z = max(z, z1)
    if S - ENDSHAKE/2 - z > 0.6:
        SPACERS.append((a, z, S - ENDSHAKE/2))
NAMES = dict(A='anchor', E='escape', F='fourth', T='third', C='centre', G='great')
for i, (a, z0, z1) in enumerate(SPACERS):
    lo = z0 < ENDSHAKE/2 + 0.01
    hi = z1 > S - ENDSHAKE/2 - 0.01
    m = bearing_tube(SPACER_R, ROD_SLIDE/2, z0, z1, *LAY[a], lo=lo, hi=hi)
    add('spacer_%s_%s' % (NAMES[a], 'back' if lo else 'front'), m, arbor=a, flip=lo,
        note='Spacer %.1f mm long on the %s arbor. Its narrow end goes against the %s bearing.' % (z1 - z0, NAMES[a], 'back' if lo else 'front'),
        colour=(150, 156, 166))

# ---------------------------------------------------------------- pendulum (behind the back plate)
H_BOB = pend.bob_height()
BOB_C = A + np.array([0.0, -H_BOB])
HUB = dict(x=8.0, top=9.0, bot=34.0, z=(ZP - 10.0, ZP + 10.0))


def hub_mesh():
    z0, z1 = HUB['z']
    body2d = box(-HUB['x'], -HUB['bot'], HUB['x'], HUB['top']).buffer(-2, join_style=1).buffer(2, join_style=1)
    m = ext(place(body2d, A), z0, z1)
    m = m - cyl(ROD_PRESS/2 + 0.05, z0 - 1, z1 + 1, *A)
    m = m - ext(place(box(-0.6, 0, 0.6, HUB['top'] + 1), A), z0 - 1, z1 + 1)                      # clamp slot
    scr = mf.Manifold.cylinder(2*HUB['x'] + 2, M3_CLEAR/2, M3_CLEAR/2).rotate([0, 90, 0]).translate([A[0] - HUB['x'] - 1, A[1] + 5.0, ZP])
    nut = ext(place(hexagon(M3_NUT_AF), (0, 0)), 0, M3_NUT_T + 1).rotate([0, 90, 0]).translate([A[0] + HUB['x'] - M3_NUT_T, A[1] + 5.0, ZP])
    m = m - scr - nut
    rod = mf.Manifold.cylinder(HUB['bot'] - pend.ROD_TOP + 1, M5_CLEAR/2, M5_CLEAR/2).rotate([90, 0, 0]).translate([A[0], A[1] - pend.ROD_TOP + 0.01, ZP])
    m = m - rod
    # M5 nut trap, open to the right so the nut slides in from the side
    ny = A[1] - pend.ROD_TOP - 6.0
    trap = ext(place(hexagon(M5_NUT_AF).union(box(0, -M5_NUT_AF/2, HUB['x'] + 2, M5_NUT_AF/2)), (0, 0)), -M5_NUT_T/2, M5_NUT_T/2)
    trap = trap.rotate([90, 0, 0]).translate([A[0], ny, ZP])
    return m - trap, ny


hub, HUB_NUT_Y = hub_mesh()
add('pendulum_hub', hub, arbor='A', note='Pendulum hub: clamps onto the anchor rod behind the back plate (M3 screw and nut) and '
    'holds the top of the M5 pendulum rod (M5 nut in the side slot). Loosen the clamp to put the clock in beat. Print lying on its '
    'side, front face down.', group='pendulum', colour=(150, 156, 166), flip=True)
ROD_Y0 = A[1] - pend.ROD_TOP
ROD_Y1 = ROD_Y0 - pend.ROD_LEN
parts['m5_rod'] = dict(mesh=mf.Manifold.cylinder(pend.ROD_LEN, 2.5, 2.5).rotate([90, 0, 0]).translate([A[0], ROD_Y0, ZP]), arbor='A',
                       material='steel', qty=1, moving=True, flip=False, note='M5 threaded rod, %d mm' % pend.ROD_LEN, hardware=True,
                       group='pendulum', colour=(120, 120, 125))
BOB_R, BOB_T, BOB_WALL = pend.BOB_D/2, pend.BOB_T, pend.BOB_WALL
BOB_SCREWS = [np.array([sx*24.0, sy*20.0]) for sx in (-1, 1) for sy in (-1, 1)]
FILL_X = 13.0


def bob_half(front):
    """front half: z from ZP to ZP + BOB_T/2; back half: mirror. Each is a cup; the two cups meet in the swing plane."""
    t = BOB_T/2
    za, zb = (ZP, ZP + t) if front else (ZP - t, ZP)
    face = (zb - BOB_WALL, zb) if front else (za, za + BOB_WALL)
    cav = (za - 1, zb - BOB_WALL) if front else (za + BOB_WALL, zb + 1)
    c = BOB_C
    m = ext(place(disk(BOB_R, res=128), c), za, zb)
    m = m - ext(place(disk(BOB_R - BOB_WALL, res=128), c), *cav)
    ridge = box(-4.8, -BOB_R, 4.8, BOB_R).intersection(disk(BOB_R - 0.5))
    m = m + ext(place(ridge, c), za, zb)
    for s_ in BOB_SCREWS:
        m = m + cyl(4.2, za, zb, *(c + s_))
    # rod channel along y in the split plane
    ch = mf.Manifold.cylinder(BOB_R*4, 2.9, 2.9).rotate([90, 0, 0]).translate([c[0], c[1] + BOB_R*2, ZP])
    m = m - ch
    for sx in (-1, 1):          # fill holes on the top edge (one for each side of the ridge)
        y_in = math.sqrt((BOB_R - BOB_WALL)**2 - FILL_X**2) - 1.0
        fh = mf.Manifold.cylinder(BOB_R - y_in + 1, 3.6, 3.6).rotate([-90, 0, 0]).translate([c[0] + sx*FILL_X, c[1] + y_in, ZP])
        m = m - fh
    for s_ in BOB_SCREWS:
        p = c + s_
        m = m - cyl(M3_CLEAR/2, za - 1, zb + 1, *p)
        if front:            # deep counterbore: an M3x20 then reaches right through the nut in the back half
            m = m - cyl(CBORE_D/2, zb - (BOB_T - 20.0 + 0.2), zb + 1, *p)
        else:
            m = m - ext(place(hexagon(M3_NUT_AF), p), za - 1, za + M3_NUT_T)
    return m


add('bob_front', bob_half(True), arbor='A', note='Front half of the bob. Print outer face down.', group='pendulum', colour=(214, 180, 98), flip=True)
add('bob_back', bob_half(False), arbor='A', note='Back half of the bob (nut traps). Print outer face down.', group='pendulum', colour=(214, 180, 98))
plug = union([cyl(3.45, 0, BOB_WALL + 0.6), cyl(4.6, BOB_WALL + 0.6 - 0.01, BOB_WALL + 1.8)])   # shank down into the hole, head on top
add('fill_plug', plug.translate([0, 0, -(BOB_WALL + 0.6)]).rotate([-90, 0, 0]).translate([BOB_C[0] + FILL_X, BOB_C[1] + math.sqrt(BOB_R**2 - FILL_X**2), ZP]), arbor='A', qty=2,
    note='Plug for a fill hole in the bob (2). Press in after filling; a drop of glue keeps it.', group='pendulum', colour=(214, 180, 98),
    print_mesh=plug.rotate([180, 0, 0]))


NUT_R = 12.0                           # knurled nuts on the pendulum rod, 24 mm across


def thumb_nut(index):
    grip = Polygon([tuple(polar(NUT_R - 0.6*(k % 2), k*360/48)) for k in range(48)])
    m = ext(grip, 0, 8.0) - cyl(M5_CLEAR/2, -1, 9) - ext(hexagon(M5_NUT_AF), 4.0, 9)
    if index:
        for k in range(10):
            m = m - ext(place(box(-0.5, NUT_R - 3.5, 0.5, NUT_R + 0.5), (0, 0), k*36), 7.4, 9)
        m = m - ext(place(Polygon([(-1.6, NUT_R - 3.0), (1.6, NUT_R - 3.0), (0, NUT_R)]), (0, 0), 0), 7.4, 9)
    return m


NUT_LO_Y = BOB_C[1] - BOB_R - 0.2
up_y = lambda m: m.rotate([-90, 0, 0])            # local +z -> world +y
nut_lo, nut_hi = thumb_nut(True), thumb_nut(False)
add('regulating_nut', up_y(nut_lo).translate([BOB_C[0], NUT_LO_Y - 8.0, ZP]), arbor='A', print_mesh=nut_lo,
    note='Regulating nut under the bob (M5 nut inside). One full turn moves the bob 0.8 mm: about %d s a day. The 10 marks are '
         'tenths of a turn.' % round(abs(pend.period(H_BOB + 0.8)[0] - pend.period(H_BOB)[0])/pend.T_TARGET*86400),
    group='pendulum', colour=(30, 30, 34))
add('lock_nut', up_y(nut_hi).translate([BOB_C[0], BOB_C[1] + BOB_R + 0.2, ZP]), arbor='A', print_mesh=nut_hi,
    note='Lock nut above the bob (M5 nut inside): clamps the bob square to the wall.', group='pendulum', colour=(30, 30, 34))

# ---------------------------------------------------------------- weight, key, fit test
CAN_R, CAN_H, CAN_WALL = 27.0, 190.0, 2.0
CAN_Z = (DRUM_ZONE[0] + DRUM_ZONE[1])/2
CAN_TOP_Y = -150.0                     # drawn part-way down
can = cyl(CAN_R, 0, CAN_H) - cyl(CAN_R - CAN_WALL, 2.4, CAN_H + 1)
for k in range(3):
    p = polar(CAN_R, 90 + k*120)
    can = can - mf.Manifold.cylinder(6, M3_CLEAR/2, M3_CLEAR/2).rotate([0, 90, 0]).translate([CAN_R - 4, 0, CAN_H - 5]).rotate([0, 0, 90 + k*120])
lid = union([cyl(CAN_R - CAN_WALL - 0.15, 0, 10.0), cyl(CAN_R, 10.0 - 0.01, 12.4),
             ext(Polygon([(-7, 0), (7, 0), (7, 8), (4, 14), (-4, 14), (-7, 8)]), 0, 5).rotate([90, 0, 0]).translate([0, 2.5, 12.39])])
lid = lid - mf.Manifold.cylinder(8, 2.2, 2.2).rotate([90, 0, 0]).translate([0, 4, 12.4 + 8.0])
for k in range(3):
    lid = lid - mf.Manifold.cylinder(10, M3_PILOT/2, M3_PILOT/2).rotate([0, 90, 0]).translate([CAN_R - 12, 0, 5.0]).rotate([0, 0, 90 + k*120])
WEIGHT_X = CORD_X
add('weight_can', up_y(can).translate([WEIGHT_X, CAN_TOP_Y - CAN_H, CAN_Z]), moving=False, print_mesh=can,
    note='Weight canister: fill with steel BBs (about 1.5 kg). Print standing up, open end up.', group='weight', colour=(120, 124, 132))
add('weight_lid', up_y(lid).translate([WEIGHT_X, CAN_TOP_Y - 10.0, CAN_Z]), moving=False, print_mesh=lid,
    note='Lid with the eye for the line; three M3 screws through the canister wall hold it. Print spigot down.', group='weight',
    colour=(120, 124, 132))
key = union([cyl(7.0, 0, 24.0), ext(Polygon([(-26, -6), (26, -6), (26, 6), (-26, 6)]).buffer(2, join_style=1), 0, 8.0)])
key = key - ext(Polygon([(-(SQUARE_AF + 0.4)/2, -(SQUARE_AF + 0.4)/2), ((SQUARE_AF + 0.4)/2, -(SQUARE_AF + 0.4)/2),
                         ((SQUARE_AF + 0.4)/2, (SQUARE_AF + 0.4)/2), (-(SQUARE_AF + 0.4)/2, (SQUARE_AF + 0.4)/2)]), 10.0, 25.0)
parts['key'] = dict(mesh=key, arbor=None, material='PLA', qty=1, moving=False, flip=False, group='tools', colour=None,
                    note='Winding key. Turn clockwise to wind (about 9 turns a day). Print handle down.', loose=True)

FIT_POCKETS = [BEARING_D - 0.1, BEARING_D, BEARING_D + 0.1, BEARING_D + 0.2]
FIT_HOLES = [ROD_PRESS - 0.1, ROD_PRESS, ROD_PRESS + 0.1, ROD_SLIDE, M3_PILOT]
fx = lambda i: 8 + i*13.0
ft = ext(Polygon([(0, 0), (66, 0), (66, 17), (0, 17)]), 0, 5)
for i, d in enumerate(FIT_POCKETS):
    ft = ft - cyl(d/2, 5 - BEARING_H, 6, fx(i), 5)
for i, d in enumerate(FIT_HOLES):
    ft = ft - cyl(d/2, -1, 6, fx(i), 12.5)
for x, y, s_ in [(fx(FIT_POCKETS.index(BEARING_D)), 0, 1), (fx(FIT_HOLES.index(ROD_PRESS)), 17, -1)]:
    ft = ft - ext(Polygon([(x - 1.2, y - s_*0.01), (x + 1.2, y - s_*0.01), (x, y + s_*1.3)]), -1, 6)
parts['fit_test'] = dict(mesh=ft, arbor=None, material='PLA', qty=1, moving=False, flip=False, group='tools', colour=None, loose=True,
                         note='Print first. Top row: bearing pockets %s mm. Bottom row: holes %s mm (press, press, press, turning fit, '
                              'screw pilot). The notches mark the sizes the parts use.' % (
                             ', '.join('%.2f' % d for d in FIT_POCKETS), ', '.join('%.2f' % d for d in FIT_HOLES)))

# ---------------------------------------------------------------- hardware (modelled so the checks see it)
ROD_SPAN = dict(A=(HUB['z'][0], S + BEARING_H - 0.1), E=(-BEARING_H + 0.1, S + BEARING_H - 0.1), T=(-BEARING_H + 0.1, S + BEARING_H - 0.1),
                F=(-BEARING_H + 0.1, MZ['sec'][1]), C=(-BEARING_H + 0.1, MZ['cap'][1] - 0.8), G=(-BEARING_H + 0.1, SQUARE_TOP - 4.0))
for a, (z0, z1) in ROD_SPAN.items():
    parts['rod_' + a] = dict(mesh=cyl(1.5, z0, z1, *LAY[a]), arbor=a, material='steel', qty=1, moving=True, flip=False, hardware=True,
                             note='3 mm steel rod, %.0f mm' % math.ceil(z1 - z0), length=math.ceil(z1 - z0), group='hardware', colour=(120, 120, 125))
for k in 'AEFTCG':
    parts['bearing_back_' + k] = dict(mesh=cyl(3.0, -2.5, 0, *LAY[k]) - cyl(1.5, -3, 1, *LAY[k]), arbor=None, material='steel', qty=1,
                                      moving=False, flip=False, hardware=True, note='MR63ZZ', group='hardware', colour=(120, 120, 125))
for k in 'AEFTC':
    parts['bearing_front_' + k] = dict(mesh=cyl(3.0, S, S + 2.5, *LAY[k]) - cyl(1.5, S - 1, S + 3, *LAY[k]), arbor=None, material='steel', qty=1,
                                       moving=False, flip=False, hardware=True, note='MR63ZZ', group='hardware', colour=(120, 120, 125))


def screw(name, xy, z_seat, length, up=True):
    s_ = 1 if up else -1
    m = (cyl(HEAD_D/2, z_seat, z_seat + HEAD_H, *xy) if up else cyl(HEAD_D/2, z_seat - HEAD_H, z_seat, *xy))
    m = m + (cyl(1.25, z_seat - length, z_seat + 0.01, *xy) if up else cyl(1.25, z_seat - 0.01, z_seat + length, *xy))
    parts['screw_' + name] = dict(mesh=m, arbor=None, material='steel', qty=1, moving=False, flip=False, hardware=True,
                                  note='M3x%d button head' % length, length=length, group='hardware', colour=(40, 40, 44))


for i, p in enumerate(PILLARS):
    screw('pillar_front_%d' % i, p, FZ - CBORE_H, 10, up=True)
    screw('pillar_back_%d' % i, p, -PLATE_T + CBORE_H, 10, up=False)
for i, p in enumerate(POSTS_DIAL):
    screw('dial_%d' % i, p, MZ['dial'][1], 8, up=True)
screw('minute_stud', M, MZ['mp'][1] + 1.0, 8, up=True)

# ---------------------------------------------------------------- report and export
if __name__ == '__main__':
    print('Layout: T %s, A %s, bob centre %.1f mm below the pivot (y %.1f)' % (np.round(T, 2), np.round(A, 2), H_BOB, BOB_C[1]))
    print('Pillars:', [tuple(np.round(p, 1)) for p in PILLARS])
    print('Spacers:', [(NAMES[a], round(z0, 1), round(z1, 1)) for a, z0, z1 in SPACERS])
    COLORS_DEFAULT = (200, 160, 80)
    scene = trimesh.Scene()
    manifest = []
    for n, p in parts.items():
        mg = p['mesh'].to_mesh()
        tm = trimesh.Trimesh(vertices=np.asarray(mg.vert_properties)[:, :3], faces=np.asarray(mg.tri_verts), process=True)
        if not p.get('loose'):
            col = p.get('colour') or COLORS_DEFAULT
            t2 = tm.copy(); t2.visual.face_colors = list(col) + [255]
            scene.add_geometry(t2, node_name=n)
        if p.get('hardware') or p.get('copy'):
            continue
        if p.get('print_mesh') is not None:
            mg2 = p['print_mesh'].to_mesh()
            pm = trimesh.Trimesh(vertices=np.asarray(mg2.vert_properties)[:, :3], faces=np.asarray(mg2.tri_verts), process=True)
        else:
            pm = tm.copy()
        if p['flip']:
            pm.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
        b0 = pm.bounds
        pm.apply_translation([-(b0[0][0] + b0[1][0])/2, -(b0[0][1] + b0[1][1])/2, -b0[0][2]])
        pm.export(os.path.join(OUT, n + '.stl'))
        ext_ = pm.bounds[1] - pm.bounds[0]
        manifest.append(dict(name=n, material=p['material'], qty=p['qty'], size_mm=[round(float(x), 1) for x in ext_],
                             fits_bed=bool(max(ext_) <= 256), note=p['note'], group=p['group'],
                             volume_cm3=round(float(p['mesh'].volume())/1000, 1)))
    scene.export(os.path.join(HERE, '..', 'assembly.glb'))
    rods = {a: parts['rod_' + a]['length'] for a in ROD_SPAN}
    json.dump(dict(parts=manifest, rods=rods, spacers=[(NAMES[a], round(z1 - z0, 1)) for a, z0, z1 in SPACERS],
                   layout={k: [round(float(x), 2) for x in v] for k, v in LAY.items()}, pillars=[[round(float(x), 2) for x in p] for p in PILLARS],
                   bob_centre_below_pivot=round(H_BOB, 1), train=TRAIN,
                   fit=dict(pockets=FIT_POCKETS, holes=FIT_HOLES, pocket=BEARING_D, press=ROD_PRESS, slide=ROD_SLIDE)),
              open(os.path.join(HERE, '..', 'parts.json'), 'w'), indent=1)
    print('Exported %d printable parts' % len(manifest))
    for m in manifest:
        print('  %-26s %-5s x%d %s%s' % (m['name'], m['material'], m['qty'], m['size_mm'], '' if m['fits_bed'] else '  TOO BIG'))
