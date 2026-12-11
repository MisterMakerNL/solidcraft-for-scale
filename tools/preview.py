"""Write a solidcraft-cli script that adds a baked .bin (FS2) as the plugin does, colours included.
usage: preview.py model.bin script.json NAME"""
import json, struct, sys
src, dst, name = sys.argv[1], sys.argv[2], sys.argv[3]
d = open(src, 'rb').read()
assert d[:4] == b'FS2\0', 'not a baked FS2 model'
count = struct.unpack_from('<I', d, 4)[0]; at = 8; meshes, colours = [], []
for _ in range(count):
    r, g, b, _pad, n = struct.unpack_from('<4BI', d, at); at += 8
    label = d[at:at+n].decode(); at += n
    nv, nt = struct.unpack_from('<II', d, at); at += 8
    pos = struct.unpack_from(f'<{nv*3}f', d, at); at += nv * 12
    tri = struct.unpack_from(f'<{nt*3}I', d, at); at += nt * 12
    body = f'{name} ({label})' if count > 1 else name
    meshes.append({"name": body, "positions": [round(p, 2) for p in pos], "triangles": list(tri)})
    colours.append((body, f'#{r:02X}{g:02X}{b:02X}'))
cmds = [{"command": "timeline.add", "params": {"feature": {"type": "mesh_import", "name": name, "file": name, "meshes": meshes}}}]
cmds += [{"command": "appearance.assign", "params": {"bodies": [b], "color": c}} for b, c in colours]
json.dump({"commands": cmds}, open(dst, 'w'))
