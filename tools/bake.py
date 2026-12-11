"""Bake a .glb into the plugin's mesh format: one mesh, millimetres, Z up,
centred on X/Y, standing on Z = 0, scaled so one dimension matches real life.

usage: python -I bake.py in.glb out.bin --target-mm N [--measure height|length] [--yaw DEG] [--no-skin-root]
out.bin: u32 vertex count, u32 triangle count, f32 xyz per vertex, u32 abc per triangle (little endian).
"""
import json, math, struct, sys, argparse

def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

def node_matrix(n):
    if 'matrix' in n:
        m = n['matrix']  # column-major
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = n.get('translation', [0, 0, 0]); r = n.get('rotation', [0, 0, 0, 1]); s = n.get('scale', [1, 1, 1])
    x, y, z, w = r
    R = [[1 - 2*(y*y + z*z), 2*(x*y - z*w), 2*(x*z + y*w)],
         [2*(x*y + z*w), 1 - 2*(x*x + z*z), 2*(y*z - x*w)],
         [2*(x*z - y*w), 2*(y*z + x*w), 1 - 2*(x*x + y*y)]]
    return [[R[i][0]*s[0], R[i][1]*s[1], R[i][2]*s[2], t[i]] for i in range(3)] + [[0, 0, 0, 1]]

def read_glb(path):
    data = open(path, 'rb').read()
    magic, _, length = struct.unpack_from('<4sII', data, 0)
    if magic != b'glTF':
        raise SystemExit(f'{path}: not a .glb')
    off, doc, binc = 12, None, b''
    while off < length:
        clen, ctype = struct.unpack_from('<II', data, off)
        chunk = data[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A: doc = json.loads(chunk)
        elif ctype == 0x004E4942: binc = chunk
        off += 8 + clen
    return doc, binc

FMT = {5126: ('f', 4), 5125: ('I', 4), 5123: ('H', 2), 5121: ('B', 1)}
NCOMP = {'SCALAR': 1, 'VEC3': 3}

def accessor(doc, binc, i):
    a = doc['accessors'][i]; bv = doc['bufferViews'][a['bufferView']]
    f, size = FMT[a['componentType']]; n = NCOMP[a['type']]
    stride = bv.get('byteStride') or size * n
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return [struct.unpack_from('<' + f * n, binc, base + k * stride) for k in range(a['count'])]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--target-mm', type=float, required=True)
    ap.add_argument('--measure', choices=['height', 'length'], default='height')
    ap.add_argument('--yaw', type=float, default=0.0)
    ap.add_argument('--no-skin-root', action='store_true', help='skinned meshes: ignore node transforms')
    o = ap.parse_args()
    doc, binc = read_glb(o.src)
    pos, tris = [], []
    def walk(ni, parent):
        n = doc['nodes'][ni]
        m = mat_mul(parent, node_matrix(n))
        if 'mesh' in n:
            use = [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]] if (o.no_skin_root and 'skin' in n) else m
            for p in doc['meshes'][n['mesh']]['primitives']:
                if p.get('mode', 4) != 4: continue
                v = accessor(doc, binc, p['attributes']['POSITION'])
                start = len(pos)
                for x, y, z in v:
                    pos.append([use[r][0]*x + use[r][1]*y + use[r][2]*z + use[r][3] for r in range(3)])
                idx = [i[0] for i in accessor(doc, binc, p['indices'])] if 'indices' in p else list(range(len(v)))
                tris.extend((start + idx[k], start + idx[k+1], start + idx[k+2]) for k in range(0, len(idx) - 2, 3))
        for c in n.get('children', []): walk(c, m)
    eye = [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
    for ni in doc['scenes'][doc.get('scene', 0)]['nodes']: walk(ni, eye)
    # glTF is Y up: (x, y, z) -> (x, -z, y), then yaw about Z.
    c, s = math.cos(math.radians(o.yaw)), math.sin(math.radians(o.yaw))
    pos = [[c*x - s*(-z), s*x + c*(-z), y] for x, y, z in pos]
    lo = [min(p[k] for p in pos) for k in range(3)]; hi = [max(p[k] for p in pos) for k in range(3)]
    ext = [hi[k] - lo[k] for k in range(3)]
    ref = ext[2] if o.measure == 'height' else max(ext[0], ext[1])
    f = o.target_mm / ref
    mid = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2]
    pos = [[(x - mid[0]) * f, (y - mid[1]) * f, (z - lo[2]) * f] for x, y, z in pos]
    with open(o.dst, 'wb') as out:
        out.write(struct.pack('<II', len(pos), len(tris)))
        for p in pos: out.write(struct.pack('<3f', *p))
        for t in tris: out.write(struct.pack('<3I', *t))
    print(f'{o.src}: {len(pos)} vertices, {len(tris)} triangles, size mm',
          [round(e * f, 1) for e in ext])

main()
