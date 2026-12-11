"""Bake a .glb into the plugin's mesh format: millimetres, Z up, centred on X/Y, standing on
Z = 0, scaled so one dimension matches real life, with one part per colour.

usage: python -I bake.py in.glb out.bin --target-mm N [--measure height|length] [--yaw DEG]
         [--pose ANIMATION [--pose-time S]] [--part NAME=LABEL]... [--color LABEL=#rrggbb]...

--pose bakes a skinned model in that animation's pose at --pose-time seconds (default 0)
instead of its rest pose (often a T-pose). Without it, the rest pose is used.
--part names the part a file material goes into; materials with one label become one part.
A textured material is split by the texture's colours: each triangle takes the texel under the
middle of its texture coordinates, and its NAME is that colour as #rrggbb.
--nearest #rrggbb=LABEL (repeatable) sorts a painted texture's many shades instead: each textured
triangle goes to the part of the listed colour nearest its texel.
--color sets a part's colour instead of the file's.

out.bin (little endian): b"FS2\\0", u32 part count, then per part: u8 r, g, b, 0; u32 label
length and the UTF-8 label; u32 vertex count, u32 triangle count, f32 xyz per vertex, u32 abc
per triangle (indices into this part's vertices).
"""
import argparse, json, math, struct, zlib

IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]

def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

def apply(m, v):
    return [m[r][0] * v[0] + m[r][1] * v[1] + m[r][2] * v[2] + m[r][3] for r in range(3)]

def trs(t, r, s):
    x, y, z, w = r
    R = [[1 - 2*(y*y + z*z), 2*(x*y - z*w), 2*(x*z + y*w)],
         [2*(x*y + z*w), 1 - 2*(x*x + z*z), 2*(y*z - x*w)],
         [2*(x*z - y*w), 2*(y*z + x*w), 1 - 2*(x*x + y*y)]]
    return [[R[i][0]*s[0], R[i][1]*s[1], R[i][2]*s[2], t[i]] for i in range(3)] + [[0, 0, 0, 1]]

def node_matrix(n, pose=None):
    """A node's local matrix; `pose` overrides its translation, rotation or scale."""
    pose = pose or {}
    if 'matrix' in n and not pose:
        m = n['matrix']  # column-major
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    return trs(pose.get('translation', n.get('translation', [0, 0, 0])),
               pose.get('rotation', n.get('rotation', [0, 0, 0, 1])),
               pose.get('scale', n.get('scale', [1, 1, 1])))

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
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
NORM = {5121: 255.0, 5123: 65535.0}

def accessor(doc, binc, i):
    a = doc['accessors'][i]; bv = doc['bufferViews'][a['bufferView']]
    f, size = FMT[a['componentType']]; n = NCOMP[a['type']]
    stride = bv.get('byteStride') or size * n
    base = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    out = [struct.unpack_from('<' + f * n, binc, base + k * stride) for k in range(a['count'])]
    if a.get('normalized') and a['componentType'] in NORM:
        out = [tuple(x / NORM[a['componentType']] for x in v) for v in out]
    return out

def sample(doc, binc, anim_name, t):
    """{node: {path: value}} of an animation at time t (linear; cubic splines use their values)."""
    anim = next((a for a in doc.get('animations', []) if a.get('name') == anim_name), None)
    if anim is None:
        names = [a.get('name') for a in doc.get('animations', [])]
        raise SystemExit(f'no animation {anim_name!r}; the file has {names}')
    pose = {}
    for ch in anim['channels']:
        tgt = ch['target']
        if 'node' not in tgt or tgt['path'] not in ('translation', 'rotation', 'scale'):
            continue
        smp = anim['samplers'][ch['sampler']]
        times = [x[0] for x in accessor(doc, binc, smp['input'])]
        vals = accessor(doc, binc, smp['output'])
        if smp.get('interpolation') == 'CUBICSPLINE':
            vals = vals[1::3]
        k = max([i for i, x in enumerate(times) if x <= t] or [0])
        v = list(vals[k])
        if k + 1 < len(times) and smp.get('interpolation', 'LINEAR') == 'LINEAR' and times[k+1] > times[k]:
            f = max(0.0, min(1.0, (t - times[k]) / (times[k+1] - times[k])))
            v = [a + (b - a) * f for a, b in zip(vals[k], vals[k+1])]
            if tgt['path'] == 'rotation':
                l = math.sqrt(sum(x * x for x in v)) or 1.0
                v = [x / l for x in v]
        pose.setdefault(tgt['node'], {})[tgt['path']] = v
    return pose

def png_rgb(data):
    """Width, height and rows of RGB pixels of an 8-bit truecolour or palette PNG."""
    i, idat, pal = 8, b'', None
    while i < len(data):
        n, t = struct.unpack('>I4s', data[i:i+8]); c = data[i+8:i+8+n]
        if t == b'IHDR': w, h, bd, ct = struct.unpack('>IIBB', c[:10])
        if t == b'PLTE': pal = [tuple(c[k:k+3]) for k in range(0, len(c), 3)]
        if t == b'IDAT': idat += c
        i += 12 + n
    if bd != 8 or ct not in (2, 3, 6):
        raise SystemExit(f'texture PNG kind not handled (bit depth {bd}, colour type {ct})')
    bpp = {2: 3, 3: 1, 6: 4}[ct]; raw = zlib.decompress(idat); stride = w * bpp
    rows, prev, o = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[o]; o += 1; line = bytearray(raw[o:o+stride]); o += stride
        for x in range(stride):
            a = line[x-bpp] if x >= bpp else 0; b = prev[x]; c = prev[x-bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b-c), abs(a-c), abs(a+b-2*c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        rows.append([pal[line[x]] if ct == 3 else tuple(line[x*bpp:x*bpp+3]) for x in range(w)])
        prev = line
    return w, h, rows

def texture(doc, binc, mat):
    info = mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')
    if not info:
        return None
    img = doc['images'][doc['textures'][info['index']]['source']]
    bv = doc['bufferViews'][img['bufferView']]
    data = binc[bv.get('byteOffset', 0): bv.get('byteOffset', 0) + bv['byteLength']]
    if img.get('mimeType') != 'image/png':
        raise SystemExit(f'texture {img.get("mimeType")} not handled: only PNG')
    return png_rgb(data)

def srgb(c):  # glTF colour factors are linear
    c = max(0.0, min(1.0, c))
    return round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst')
    ap.add_argument('--target-mm', type=float, required=True)
    ap.add_argument('--measure', choices=['height', 'length'], default='height')
    ap.add_argument('--yaw', type=float, default=0.0)
    ap.add_argument('--pose'); ap.add_argument('--pose-time', type=float, default=0.0)
    ap.add_argument('--part', action='append', default=[])
    ap.add_argument('--color', action='append', default=[])
    ap.add_argument('--nearest', action='append', default=[])
    o = ap.parse_args()
    nearest = [(tuple(int(h.lstrip('#')[i:i+2], 16) for i in (0, 2, 4)), l) for h, l in (a.split('=', 1) for a in o.nearest)]
    labels = dict(a.split('=', 1) for a in o.part)
    colors = dict(a.split('=', 1) for a in o.color)
    doc, binc = read_glb(o.src)
    pose = sample(doc, binc, o.pose, o.pose_time) if o.pose else {}

    # Every node's world matrix, in the pose.
    world = {}
    def place(ni, parent):
        world[ni] = mat_mul(parent, node_matrix(doc['nodes'][ni], pose.get(ni)))
        for c in doc['nodes'][ni].get('children', []): place(c, world[ni])
    for ni in doc['scenes'][doc.get('scene', 0)]['nodes']: place(ni, IDENTITY)

    pos, tris, tri_label, tri_rgb = [], [], [], []
    for ni in world:
        n = doc['nodes'][ni]
        if 'mesh' not in n: continue
        skin = doc['skins'][n['skin']] if (o.pose and 'skin' in n) else None
        if skin:
            ibm = [[[m[c * 4 + r] for c in range(4)] for r in range(4)] for m in accessor(doc, binc, skin['inverseBindMatrices'])]
            joints = [mat_mul(world[j], ibm[k]) for k, j in enumerate(skin['joints'])]
        for p in doc['meshes'][n['mesh']]['primitives']:
            if p.get('mode', 4) != 4: continue
            at = p['attributes']
            v = accessor(doc, binc, at['POSITION'])
            start = len(pos)
            if skin:
                js, ws = accessor(doc, binc, at['JOINTS_0']), accessor(doc, binc, at['WEIGHTS_0'])
                for q, j, w in zip(v, js, ws):
                    acc = [0.0, 0.0, 0.0]
                    for jj, ww in zip(j, w):
                        if ww:
                            r = apply(joints[int(jj)], q)
                            acc = [acc[k] + ww * r[k] for k in range(3)]
                    pos.append(acc)
            else:
                pos.extend(apply(world[ni], q) for q in v)
            idx = [i[0] for i in accessor(doc, binc, p['indices'])] if 'indices' in p else list(range(len(v)))
            new = [(start + idx[k], start + idx[k+1], start + idx[k+2]) for k in range(0, len(idx) - 2, 3)]
            mat = doc.get('materials', [{}])[p['material']] if 'material' in p else {}
            tex = texture(doc, binc, mat)
            if tex and 'TEXCOORD_0' in at:
                w, h, rows = tex; uv = accessor(doc, binc, at['TEXCOORD_0'])
                for a, b, c in new:
                    u = (uv[a-start][0] + uv[b-start][0] + uv[c-start][0]) / 3
                    t = (uv[a-start][1] + uv[b-start][1] + uv[c-start][1]) / 3
                    rgb = rows[min(h - 1, max(0, int((t % 1.0) * h)))][min(w - 1, max(0, int((u % 1.0) * w)))]
                    hexc = '#%02x%02x%02x' % rgb
                    if nearest:
                        label = min(nearest, key=lambda e: sum((a - b) ** 2 for a, b in zip(e[0], rgb)))[1]
                    else:
                        label = labels.get(hexc, hexc)
                    tri_label.append(label); tri_rgb.append(list(rgb))
            else:
                label = labels.get(mat.get('name', ''), mat.get('name') or 'body')
                rgb = [srgb(c) for c in mat.get('pbrMetallicRoughness', {}).get('baseColorFactor', [0.6, 0.6, 0.6, 1])[:3]]
                tri_label.extend([label] * len(new)); tri_rgb.extend([rgb] * len(new))
            tris.extend(new)

    # glTF is Y up: (x, y, z) -> (x, -z, y), then yaw about Z.
    c, s = math.cos(math.radians(o.yaw)), math.sin(math.radians(o.yaw))
    pos = [[c*x - s*(-z), s*x + c*(-z), y] for x, y, z in pos]
    lo = [min(p[k] for p in pos) for k in range(3)]; hi = [max(p[k] for p in pos) for k in range(3)]
    ext = [hi[k] - lo[k] for k in range(3)]
    ref = ext[2] if o.measure == 'height' else max(ext[0], ext[1])
    f = o.target_mm / ref
    mid = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2]
    pos = [[(x - mid[0]) * f, (y - mid[1]) * f, (z - lo[2]) * f] for x, y, z in pos]

    parts = []
    for label in dict.fromkeys(tri_label):
        mine = [k for k, l in enumerate(tri_label) if l == label]
        if label in colors:
            hx = colors[label].lstrip('#'); rgb = [int(hx[i:i+2], 16) for i in (0, 2, 4)]
        else:  # the colour most of its triangles have
            counts = {}
            for k in mine: counts[tuple(tri_rgb[k])] = counts.get(tuple(tri_rgb[k]), 0) + 1
            rgb = list(max(counts, key=counts.get))
        remap = {}
        for k in mine:
            for v in tris[k]: remap.setdefault(v, len(remap))
        parts.append((label, rgb, [pos[v] for v in remap], [tuple(remap[v] for v in tris[k]) for k in mine]))
    with open(o.dst, 'wb') as out:
        out.write(b'FS2\0' + struct.pack('<I', len(parts)))
        for label, rgb, ppos, ptris in parts:
            name = label.encode()
            out.write(struct.pack('<4BI', *rgb, 0, len(name)) + name + struct.pack('<II', len(ppos), len(ptris)))
            for p in ppos: out.write(struct.pack('<3f', *p))
            for t in ptris: out.write(struct.pack('<3I', *t))
    print(f'{o.src}: {len(pos)} vertices, {len(tris)} triangles, size mm', [round(e * f, 1) for e in ext])
    for label, rgb, ppos, ptris in parts:
        print(f'    {label}: #{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}, {len(ptris)} triangles')

main()
