"""이슈 #2: 타이틀 로고와 모드 선택 화면(프로야구/WBC)의 로고를 제보받은 한글 이미지로 바꾼다.

make  : 제보 이미지를 원본 텍스처 크기·256색으로 줄여 translation/images/*.png 로 저장(한 번만).
apply : 저장된 256색 이미지를 텍스처와 팔레트 청크에 넣는다. 청크 크기·헤더는 그대로다.
"""
import sys, json
import numpy as np
from PIL import Image
from inventory import ISO, WORK, ROOT
from analyze import chunks
from menu_textures import encode_indices

DIR = ROOT / 'translation' / 'images'
ITEMS = [('TITLE.CHK', 'TEX04', 'PAL04', 'title_logo.png'), ('TITLE.CHK', 'TEX05', 'PAL05', 'title_logomask.png'),
         ('NPBWBC.CHK', 'TEX01', 'PAL01', 'mode_select.png'), ('NPBWBC.CHK', 'TEX00', 'PAL00', 'NPBWBC_TEX00.png')]
ITEMS += [(n + '.CHK', 'TEX00', 'PAL00', n + '.png') for n in          # 경기 시작 장면 대회 로고(match_logos.py)
          ('PRETIT_IL', 'PRETIT_AS', 'PRETITCEN', 'PRETITPAC', 'PRETIT_KC', 'PRETITCC1', 'PRETITCC2', 'PRETITCP1', 'PRETITCP2')]


def quantize(rgba, k=256):
    """PS2 알파(0~128) 기준 256색 k-평균. 완전 투명은 한 색으로 모은다."""
    from scipy.spatial import cKDTree
    h, w = rgba.shape[:2]; v = rgba.reshape(-1, 4).astype(np.float64).copy()
    v[:, 3] = np.round(v[:, 3] / 255 * 128); v[v[:, 3] == 0] = 0
    f = np.column_stack([v[:, :3] * v[:, 3:4] / 128, v[:, 3] * 2])
    u, inv, n = np.unique(np.round(f), axis=0, return_inverse=True, return_counts=True); inv = inv.reshape(-1)
    rng = np.random.default_rng(6); p = n ** 0.5
    c = u[rng.choice(len(u), min(k, len(u)) - 1, replace=False, p=p / p.sum())]
    c = np.vstack([np.zeros(4), c])
    for _ in range(40):
        l = cKDTree(c).query(u)[1]; s = np.zeros((len(c), 4)); m = np.zeros(len(c))
        np.add.at(s, l, u * p[:, None]); np.add.at(m, l, p); ok = m > 0; ok[0] = False; c[ok] = s[ok] / m[ok][:, None]
    c = np.round(c); l = cKDTree(c).query(u)[1][inv]
    a = np.clip(np.round(c[:, 3] / 2), 0, 128); rgb = np.where(a[:, None] > 0, c[:, :3] * 128 / np.maximum(a, 1)[:, None], 0)
    pal = np.column_stack([np.clip(np.round(rgb), 0, 255), a]).astype(np.uint8)
    return pal[l].reshape(h, w, 4)       # 알파는 PS2 값(0~128) 그대로


def letters(big):
    """한글 글자 면만: 검은 테두리로 바깥 흰 띠와 떨어진 밝은 덩어리(오른쪽 6과 ®는 제외)."""
    from scipy import ndimage
    r, g, b, al = [big[:, :, i].astype(int) for i in range(4)]
    warm = (al > 200) & (r > 150) & (b < r + 25) & (r + g + b > 170)
    lab, n = ndimage.label(warm); out = np.zeros(warm.shape, bool); H, W = warm.shape
    for i, s in enumerate(ndimage.find_objects(lab), 1):
        m = lab[s] == i; x1 = s[1].stop; w = x1 - s[1].start
        if m.sum() < 3000 or x1 > W * 0.803 or w > W * 0.3 or s[0].stop > H * 0.56: continue   # 6, ®, 영문 제외
        out[s] |= m
    return out


def original(f, t):
    return np.asarray(Image.open(WORK / 'texall' / 'orig' / f / (t + '.png')).convert('RGBA'))


def make():
    from scipy import ndimage
    big = Image.open(DIR / 'issue2_title_logo.png').convert('RGBA')
    pre = np.asarray(big).astype(np.float32); pre[:, :, :3] *= pre[:, :, 3:] / 255
    sm = np.dstack([np.asarray(Image.fromarray(pre[:, :, i]).resize((512, 256), Image.LANCZOS)) for i in range(4)])
    sm = np.clip(sm, 0, 255); al = np.clip(sm[:, :, 3:] * 255 / pre[:, :, 3].max(), 0, 255)
    logo = np.dstack([np.clip(sm[:, :, :3] * 255 / np.maximum(sm[:, :, 3:], 1), 0, 255), al]); logo[al[:, :, 0] < 3] = 0
    q = quantize(np.round(logo)); Image.fromarray(q, 'RGBA').save(DIR / 'title_logo.png')
    # 빛 효과 윤곽: 원본 TEX05는 TEX04와 배율이 다르다. 원본끼리 맞는 배율·위치를 구해 한글에도 똑같이 쓴다.
    from scipy.optimize import minimize
    o4 = original('TITLE.CHK', 'TEX04').astype(int); o5 = original('TITLE.CHK', 'TEX05')[:, :, 3]
    warm = (o4[:, :, 3] > 200) & (o4[:, :, 0] > 150) & (o4[:, :, 2] < o4[:, :, 0] + 25); warm[:, 412:] = False; warm[148:] = False
    dist = np.minimum(ndimage.distance_transform_edt(~(warm & ~ndimage.binary_erosion(warm))), 8)
    ys, xs = np.where(o5 > 150)
    def cost(v): return ndimage.map_coordinates(dist, [ys * v[1] + v[3], xs * v[0] + v[2]], order=1, mode='nearest').mean()
    r = min((minimize(cost, [sx, sy, 52 - 24 * sx, 71 - 23 * sy], method='Nelder-Mead', options=dict(maxiter=2000, xatol=1e-4, fatol=1e-5))
             for sx in (0.86, 0.88, 0.9) for sy in (0.82, 0.86, 0.9, 1.0)), key=lambda r: r.fun)
    sx, sy, dx, dy = r.x; print('TEX05→TEX04 배율 %.4f %.4f 이동 %.2f %.2f 평균 오차 %.2fpx' % (*r.x, r.fun))
    L = letters(np.asarray(big)); edge = ndimage.binary_dilation(L, iterations=4) & ~ndimage.binary_erosion(L, iterations=3)
    k = 6; Y, X = np.mgrid[0:128 * k, 0:512 * k]; H, W = L.shape
    e = ndimage.map_coordinates(edge.astype(np.float32), [(((Y + .5) / k - .5) * sy + dy + .5) * H / 256 - .5, (((X + .5) / k - .5) * sx + dx + .5) * W / 512 - .5], order=1)
    m = np.clip(e.reshape(128, k, 512, k).mean((1, 3)) * 255, 0, 255)
    out = np.zeros((128, 512, 4)); out[:, :, 3] = m
    Image.fromarray(quantize(out), 'RGBA').save(DIR / 'title_logomask.png')
    b = np.asarray(Image.open(DIR / 'issue2_mode_select.png').convert('RGBA')).astype(int).copy()
    b[:, :, 3] = np.minimum(b[:, :, 3] * 2, 255); o = original('NPBWBC.CHK', 'TEX01')
    b[o[:, :, 3] == 0] = 0                    # 둥근 모서리·아래 빈 칸은 원본과 같게
    Image.fromarray(quantize(b), 'RGBA').save(DIR / 'mode_select.png')


def apply(replacement):
    entries = {e['name']: e for e in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['fbd']}
    for f, t, p, png in ITEMS:
        data = replacement.get(f)
        if data is None:
            with ISO.open('rb') as src: src.seek(entries[f]['offset']); data = src.read(entries[f]['size'])
        d = {n: (o, b) for n, o, b in chunks(data)}; (to, tex), (po, pal) = d[t], d[p]
        im = np.asarray(Image.open(DIR / png)); u, idx = np.unique(im.reshape(-1, 4), axis=0, return_inverse=True)
        assert len(u) <= 256 and u[:, 3].max() <= 128 and len(pal) == 1184, (png, len(u))
        table = np.zeros((256, 4), np.uint8); table[:len(u)] = u
        ids = np.arange(256); ids = (ids & ~24) | ((ids & 8) << 1) | ((ids & 16) >> 1)      # CSM1 순서(자기 역변환)
        new = encode_indices(tex, idx.reshape(im.shape[:2]).astype(np.uint8)); npal = pal[:160] + table[ids].tobytes()
        assert len(new) == len(tex) and len(npal) == len(pal)
        out = bytearray(data); out[to:to + len(tex)] = new; out[po:po + len(pal)] = npal
        replacement[f] = bytes(out)
    return len(ITEMS)


def verify(iso):
    """완성 ISO에서 로고 텍스처를 다시 꺼내 저장된 그림과 픽셀 단위로 비교한다."""
    from menu_textures import indices
    entries = {e['name']: e for e in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['fbd']}; bad = []
    with open(iso, 'rb') as fh:
        for f, t, p, png in ITEMS:
            fh.seek(entries[f]['offset']); d = {n: b for n, _, b in chunks(fh.read(entries[f]['size']))}
            ids = np.arange(256); ids = (ids & ~24) | ((ids & 8) << 1) | ((ids & 16) >> 1)
            pal = np.frombuffer(d[p][160:], np.uint8).reshape(-1, 4)[ids]
            if not np.array_equal(pal[indices(d[t])], np.asarray(Image.open(DIR / png))): bad.append((f, t))
    print('로고', len(ITEMS), '불일치', bad); assert not bad


if __name__ == '__main__':
    if sys.argv[1:2] == ['verify']: verify(ROOT / 'Pro Yakyuu Spirits 6 (Japan) (Korean DEV).iso'); sys.exit()
    if sys.argv[1:] == ['make']: make()
    R = {}; print(apply(R))
    from textures import decode
    for f, t, p, png in ITEMS:
        d = {n: b for n, _, b in chunks(R[f])}; decode(d[t], d[p]).save(ROOT / 'build' / f'preview_{f}_{t}.png')
