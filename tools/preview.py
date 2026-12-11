"""Write a solidcraft-cli script that adds a baked .bin as a mesh feature (as the plugin will)."""
import json, struct, sys
src, dst, name = sys.argv[1], sys.argv[2], sys.argv[3]
d = open(src, 'rb').read(); nv, nt = struct.unpack_from('<II', d, 0)
pos = struct.unpack_from(f'<{nv*3}f', d, 8); tri = struct.unpack_from(f'<{nt*3}I', d, 8 + nv*12)
feat = {"type": "mesh_import", "name": name, "file": name, "meshes": [{"name": name, "positions": [round(p, 2) for p in pos], "triangles": list(tri)}]}
json.dump({"commands": [{"command": "timeline.add", "params": {"feature": feat}}]}, open(dst, 'w'))
