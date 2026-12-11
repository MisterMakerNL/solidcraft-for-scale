"""Crop and/or halve a PNG screenshot (pure Python): shot.py in.png out.png [x0 y0 x1 y1] [--half]"""
import sys, zlib, struct
def read_png(p):
    d = open(p, 'rb').read(); i = 8; idat = b''
    while i < len(d):
        n, t = struct.unpack('>I4s', d[i:i+8]); c = d[i+8:i+8+n]
        if t == b'IHDR': w, h, bd, ct = struct.unpack('>IIBB', c[:10])
        if t == b'IDAT': idat += c
        i += 12 + n
    bpp = {6: 4, 2: 3}[ct]; raw = zlib.decompress(idat); stride = w * bpp; rows = []; prev = bytearray(stride); o = 0
    for y in range(h):
        f = raw[o]; o += 1; line = bytearray(raw[o:o+stride]); o += stride
        if f:
            for x in range(stride):
                a = line[x-bpp] if x >= bpp else 0; b = prev[x]; c = prev[x-bpp] if x >= bpp else 0
                if f == 1: line[x] = (line[x] + a) & 255
                elif f == 2: line[x] = (line[x] + b) & 255
                elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
                elif f == 4:
                    pa, pb, pc = abs(b-c), abs(a-c), abs(a+b-2*c)
                    line[x] = (line[x] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        rows.append(line); prev = line
    return w, h, bpp, rows
args = [a for a in sys.argv[1:] if a != '--half']; half = '--half' in sys.argv
w, h, bpp, rows = read_png(args[0])
x0, y0, x1, y1 = map(int, args[2:6]) if len(args) >= 6 else (0, 0, w, h)
rows = [bytes(r[x0*bpp:x1*bpp]) for r in rows[y0:y1]]; W, H = x1 - x0, y1 - y0
if half:
    out = []
    for y in range(0, H - 1, 2):
        a, b = rows[y], rows[y+1]; line = bytearray()
        for x in range(0, W - 1, 2):
            for k in range(bpp):
                line.append((a[x*bpp+k] + a[(x+1)*bpp+k] + b[x*bpp+k] + b[(x+1)*bpp+k] + 2) // 4)
        out.append(bytes(line))
    rows, W, H = out, W // 2, H // 2
def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
raw = b''.join(b'\0' + r for r in rows)
open(args[1], 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, {4: 6, 3: 2}[bpp], 0, 0, 0))
                          + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))
print(args[1], W, H)
