import sys, struct
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, 'tools')
import title_logo_graphics as T
rom = open('Battle Network Rockman EXE 2 (Japan) (Rev 1).gba', 'rb').read()
orig, layer = T.compose(rom)
f = lambda v: (v << 3) | (v >> 2)
pal = np.array([(f(c & 31), f(c >> 5 & 31), f(c >> 10 & 31)) for c in
                (struct.unpack_from('<H', rom, 0x7F7870 + 2 * i)[0] if i < 240 else 0 for i in range(256))], np.uint8)
lum = pal.astype(int).sum(1)
o = np.array([list(r) for r in orig], dtype=np.int32)[:, :240]
tile = o[144:156, 0:12]
grid = np.array([[tile[y % 12, x % 12] for x in range(240)] for y in range(160)])
S0, S1 = 54, 73   # 양 끝 열에서 잰 가로 띠 행
E8 = np.ones((3, 3), bool)
def export(rows, name):
    a = np.array([list(r) for r in rows], dtype=np.int32)[:, :240]
    band = np.zeros(a.shape, bool); band[S0:S1 + 1] = True
    diff = (a != grid) & (a != 0) & ~band
    lab, n = ndi.label(diff, structure=E8)
    sizes = ndi.sum(diff, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= 40])
    # 띠 행: 위아래 경계 행의 좌우 범위를 이어 채운 뒤, 범위 밖과 위아래 빈 곳에서
    # 그 행의 띠 색(화면 양 끝에서 잰 값, 외곽 검정·흰 테두리 색 제외)만 흘려 지운다
    xa, xb = np.nonzero(keep[S0 - 1])[0], np.nonzero(keep[S1 + 1])[0]
    ext = np.zeros(a.shape, bool)
    for y in range(S0, S1 + 1):
        t_ = (y - S0 + 1) / (S1 - S0 + 2)
        ext[y, round(xa.min() * (1 - t_) + xb.min() * t_):round(xa.max() * (1 - t_) + xb.max() * t_) + 1] = True
    streak = np.zeros(a.shape, bool)
    for y in range(S0, S1 + 1):
        vals = (set(o[y, :8]) | set(o[y, 238:])) - {216, 222}
        streak[y] = np.isin(a[y], list(vals))
    seeds = band & ~ext
    seeds[S0] |= ext[S0] & ~keep[S0 - 1] & streak[S0]
    seeds[S1] |= ext[S1] & ~keep[S1 + 1] & streak[S1]
    flood = ndi.binary_propagation(seeds, mask=seeds | (band & streak))
    keep |= ext & ~flood
    lab, n = ndi.label(keep, structure=E8)
    sizes = ndi.sum(keep, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= 40])
    mask = ndi.binary_fill_holes(keep)
    rgba = np.zeros((160, 240, 4), np.uint8)
    rgba[..., :3] = pal[a]; rgba[..., 3] = 255
    hole = mask & ~keep & ((a == 0) | (a == grid) | band)
    rgba[mask & (a == 0), :3] = (8, 8, 8)
    rgba[hole, :3] = (8, 8, 8)
    rgba[~mask, 3] = 0
    ys, xs = np.nonzero(mask)
    im = Image.fromarray(rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1], 'RGBA')
    im.save(f'analysis/title_logo_export/{name}.png')
    bigim = im.resize((im.width * 4, im.height * 4), Image.NEAREST); bigim.save(f'analysis/title_logo_export/{name}_x4.png')
    chk = Image.new('RGBA', bigim.size, (120, 120, 140, 255)); chk.alpha_composite(bigim); chk.convert('RGB').save(f'analysis/title_logo_export/{name}_x4_check.png')
    print(name, im.size, 'flooded', int(flood.sum()))
export(layer, 'exe2_title_logo_ko')
export(orig, 'exe2_title_logo_jp')
