"""사용자가 준 화면 해상도 로고 PNG 를 타이틀 BG3 층에 1:1 로 넣어 덧그림을 만든다.

python tools/fit_title_logo_png.py 로고.png X0 Y0
로고 PNG 는 236x126 같은 화면 픽셀 크기이고, 배경은 검정(반투명 가능)과 초록 격자다.
로고 밖은 게임 원래 배경(격자·가로 띠)을 쓰고, 지금 로고 자리 중 새 로고 밖은 배경으로 되돌린다.
고리 안 검정은 원본이 투명(0)인 자리면 0 으로 둬서 BG2 가 비치게 한다.
"""
import sys, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, 'tools')
import title_logo_graphics as T

src, X0, Y0 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
rom = open('Battle Network Rockman EXE 2 (Japan) (Rev 1).gba', 'rb').read()
orig, layer = T.compose(rom)
o = np.array([list(r) for r in orig], dtype=np.int32)[:, :240]
L = np.array([list(r) for r in layer], dtype=np.int32)[:, :240]
f = lambda v: (v << 3) | (v >> 2)
pal = np.array([(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in
                (struct.unpack_from('<H', rom, 0x7F7870 + 2 * i)[0] if i < 240 else 0 for i in range(256))], int)
used = sorted({int(v) for v in o.flatten()} - {0})
E8 = np.ones((3, 3), bool)

u = np.asarray(Image.open(src).convert('RGBA')).astype(float)
rgb = (u[..., :3] * u[..., 3:] / 255).round().astype(int)          # 검정 위에 합성
h, w = rgb.shape[:2]
r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
passable = (rgb.max(2) < 60) | ((g > r + 40) & (g > b + 40) & (r < 120) & (b < 120))
seeds = np.zeros((h, w), bool); seeds[0] = seeds[-1] = seeds[:, 0] = seeds[:, -1] = True
bgflood = ndi.binary_propagation(seeds & passable, mask=passable)
m = ndi.binary_fill_holes(~bgflood)
lab, n = ndi.label(m, structure=E8); sz = ndi.sum(m, lab, range(1, n + 1))
m = np.isin(lab, [i + 1 for i, s in enumerate(sz) if s >= 8])
# 가로 띠가 그림 가장자리까지 닿는 행: 위아래 행의 좌우 범위 안쪽만 로고
edge_rows = np.nonzero(m[:, 0] | m[:, -1])[0]
if len(edge_rows):
    b0, b1 = edge_rows.min(), edge_rows.max()
    xa, xb = np.nonzero(m[b0 - 1])[0], np.nonzero(m[b1 + 1])[0]
    for y in range(b0, b1 + 1):
        t = (y - b0 + 1) / (b1 - b0 + 2)
        lo = round(xa.min() * (1 - t) + xb.min() * t); hi = round(xa.max() * (1 - t) + xb.max() * t)
        m[y, :lo] = False; m[y, hi + 1:] = False
tree = cKDTree(pal[used])
q = np.array(used)[tree.query(rgb.reshape(-1, 3))[1]].reshape(h, w)

tile = o[144:156, 0:12]
grid = np.array([[tile[y % 12, x % 12] for x in range(240)] for y in range(160)])
B0, B1 = 54, 73
d = (L != grid) & (L != 0); d[B0:B1 + 1] = False
lab, n = ndi.label(d, structure=E8); sz = ndi.sum(d, lab, range(1, n + 1))
oldm = np.isin(lab, [i + 1 for i, s in enumerate(sz) if s >= 8])
ga, gb = np.nonzero(oldm[B0 - 1])[0], np.nonzero(oldm[B1 + 1])[0]
for y in range(B0, B1 + 1):
    t = (y - B0 + 1) / (B1 - B0 + 2)
    oldm[y, round(ga.min() * (1 - t) + gb.min() * t):round(ga.max() * (1 - t) + gb.max() * t) + 1] = True
oldm = ndi.binary_fill_holes(oldm)

newm = np.zeros((160, 240), bool)
out = L.copy()
ys, xs = np.nonzero(m)
gy, gx = ys + Y0, xs + X0
ok = (gy >= 0) & (gy < 160) & (gx >= 0) & (gx < 240)
out[gy[ok], gx[ok]] = q[ys[ok], xs[ok]]; newm[gy[ok], gx[ok]] = True
for y, x in np.argwhere(oldm & ~newm):
    if B0 <= y <= B1:
        free = np.nonzero(~oldm[y] & ~newm[y])[0]
        out[y, x] = L[y, free[np.argmin(np.abs(free - x))]]
    else:
        out[y, x] = grid[y, x]
# 그림의 가로 띠가 원래 굵은 띠를 대신한다: 옛 띠 행(로고 밖)은 격자로, 그림 띠는 화면 양 끝까지 잇는다
if '--keep-old-streak' not in sys.argv:
    for y in range(B0, B1 + 1):
        row = ~newm[y] & (L[y] != 0)
        out[y, row] = grid[y, row]
    # 얇은 띠 행: 그림 왼쪽 끝 몇 칸(x 4~6)이 모두 밝은 행. 양 끝의 흐려지는 부분은 띠 색으로 바꿔 화면 끝까지 잇는다
    line_rows = [y for y in range(h) if (rgb[y, 4:7].max(1) > 30).all()]
    runs = []
    for y in line_rows:
        if runs and y == runs[-1][-1] + 1: runs[-1].append(y)
        else: runs.append([y])
    line_rows = max(runs, key=len) if runs else []          # 가장 긴 연속 행 묶음만 띠
    for y in line_rows:
        lit = np.nonzero(rgb[y].max(1) > 30)[0]
        lx, rx = lit.min() + 3, lit.max() - 3
        for gxx in range(240):
            if gxx <= lx + X0 or gxx >= rx + X0:
                out[y + Y0, gxx] = q[y, lx] if gxx <= lx + X0 else q[y, rx]
                newm[y + Y0, gxx] = True
    print('line rows', [y + Y0 for y in line_rows])
dark = pal[out].sum(2) < 60
out[newm & dark & (o == 0)] = 0
out[~newm & (L == 0)] = 0

ov = np.where(out != o, out, 255).astype(np.uint8)
im = Image.new('P', (240, 160)); im.putpalette(Image.open(T.OVERLAY).getpalette()); im.putdata(ov.flatten().tolist())
im.save(T.OVERLAY, optimize=True)
prev = Image.new('P', (240, 160)); prev.putpalette([v for c in pal for v in c]); prev.putdata(out.astype(np.uint8).flatten().tolist())
prev.save(sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith('--') else 'title_logo_preview.png')
print('logo px', int(newm.sum()), 'restored', int((oldm & ~newm).sum()))
