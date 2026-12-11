"""Bake a .glb into the plugin's mesh format: millimetres, Z up, centred on X/Y, standing on
Z = 0, scaled so one dimension matches real life, with one part per colour.

usage: python -I bake.py in.glb out.bin --target-mm N [--measure height|length] [--yaw DEG]
         [--part MATERIAL=LABEL]... [--color LABEL=#rrggbb]...
--part names the part a file material goes into (materials with one label become one part;
unnamed materials keep their own name). --color sets a part's colour instead of the file's.

out.bin (little endian): b"FS2\0", u32 part count, then per part: u8 r, g, b, 0; u32 label
length and the UTF-8 label; u32 vertex count, u32 triangle count, f32 xyz per vertex, u32 abc
per triangle (indices into this part's vertices).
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
    ap.add_argument('--part', action='append', default=[])
    ap.add_argument('--color', action='append', default=[])
    o = ap.parse_args()
    labels = dict(a.split('=', 1) for a in o.part)
    colors = dict(a.split('=', 1) for a in o.color)
    doc, binc = read_glb(o.src)
    pos, tris, tri_label, base = [], [], [], {}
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
                mat = doc.get('materials', [{}])[p['material']] if 'material' in p else {}
                label = labels.get(mat.get('name', ''), mat.get('name') or 'body')
                new = [(start + idx[k], start + idx[k+1], start + idx[k+2]) for k in range(0, len(idx) - 2, 3)]
                tris.extend(new); tri_label.extend([label] * len(new))
                rgba = mat.get('pbrMetallicRoughness', {}).get('baseColorFactor', [0.6, 0.6, 0.6, 1])
                base.setdefault(label, []).append((len(new), rgba))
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
    def srgb(c):  # glTF colours are linear
        c = max(0.0, min(1.0, c))
        return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))
    parts = []
    for label in dict.fromkeys(tri_label):
        if label in colors:
            h = colors[label].lstrip('#'); rgb = [int(h[i:i+2], 16) for i in (0, 2, 4)]
        else:  # the colour of the biggest material in the part
            rgb = [srgb(c) for c in max(base[label], key=lambda b: b[0])[1][:3]]
        mine = [t for t, l in zip(tris, tri_label) if l == label]
        remap = {}
        for t in mine:
            for v in t: remap.setdefault(v, len(remap))
        parts.append((label, rgb, [pos[v] for v in remap], [tuple(remap[v] for v in t) for t in mine]))
    with open(o.dst, 'wb') as out:
        out.write(b'FS2\0' + struct.pack('<I', len(parts)))
        for label, rgb, ppos, ptris in parts:
            name = label.encode()
            out.write(struct.pack('<4BI', *rgb, 0, len(name)) + name + struct.pack('<II', len(ppos), len(ptris)))
            for p in ppos: out.write(struct.pack('<3f', *p))
            for t in ptris: out.write(struct.pack('<3I', *t))
    print(f'{o.src}: {len(pos)} vertices, {len(tris)} triangles, size mm',
          [round(e * f, 1) for e in ext])
    for label, rgb, ppos, ptris in parts:
        print(f'    {label}: #{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}, {len(ptris)} triangles')

main()
