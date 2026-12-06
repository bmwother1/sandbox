"""Build the page: page/index.html from page/template.html + page_data.json, and page/assembly.json (glTF with embedded
buffers, which the page's 3D view loads) from assembly.glb. Run after page_data.py."""
import json, os
import trimesh

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
d = json.load(open(os.path.join(ROOT, 'page_data.json')))
for k in ('audit', 'deep', 'plates', 'fit'):
    assert k in d, 'page_data.json has no %r: run audit.py, deep_check.py, print_plan.py and page_data.py first' % k
assert d['audit']['failed'] == 0 and not d['deep']['fails'], (d['audit'], d['deep']['fails'])
s = open(os.path.join(ROOT, 'page', 'template.html')).read()
open(os.path.join(ROOT, 'page', 'index.html'), 'w').write(s.replace('__DATA__', json.dumps(d, separators=(',', ':')).replace('</', '<\\/')))
files = trimesh.exchange.gltf.export_gltf(trimesh.load(os.path.join(ROOT, 'assembly.glb')), embed_buffers=True)
key = [k for k in files if k.endswith('.gltf')][0]
open(os.path.join(ROOT, 'page', 'assembly.json'), 'wb').write(files[key])
print('page/index.html and page/assembly.json (%.1f MB) written' % (len(files[key])/1e6))
