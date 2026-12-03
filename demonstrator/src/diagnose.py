"""Find floating pieces: parts that split into several bodies, and fixings with nothing under them."""
import contextlib, io, os, runpy
import numpy as np
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(HERE, 'build.py'))
parts = g['parts']

print('1. Parts that are not one solid piece')
for n, p in parts.items():
    if p.get('hardware'):
        continue
    bodies = p['mesh'].decompose()
    if len(bodies) > 1:
        vols = sorted([round(b.volume(), 2) for b in bodies], reverse=True)
        print('   %-18s %d bodies, volumes %s' % (n, len(bodies), vols[:6]))

print('2. Screws and pivots: is there bridge material under each one?')
bb_shape = g['bridges']['barrel_bridge'][0]
for label, pt in [('click pivot', g['Q']), ('click spring screw', g['spring_anchor'])]:
    print('   %-20s inside barrel bridge outline: %s (distance to edge %.1f mm)' % (label, bb_shape.contains(Point(*pt)), bb_shape.exterior.distance(Point(*pt))))

print('3. Does the click spring touch the click?')
print('   gap %.2f mm' % parts['click_spring']['mesh'].min_gap(parts['click']['mesh'], 10.0))
print('4. Does the click reach the ratchet teeth?')
print('   gap %.2f mm' % parts['click']['mesh'].min_gap(parts['ratchet_wheel']['mesh'], 10.0))
print('5. Winding collar against the bridge (it should press a bearing, not the bridge)')
print('   gap to barrel bridge %.2f mm' % parts['winding_collar']['mesh'].min_gap(parts['barrel_bridge']['mesh'], 5.0))
