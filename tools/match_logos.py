"""경기 시작 장면(팀 대 팀 위)의 대회 로고 9종을 원본 그림 위에 한글로 다시 그린다. 결과: translation/images/PRETIT*.png
python match_logos.py → 생성. 빌드에서는 logo_textures.apply 가 256색으로 넣는다."""
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from inventory import ROOT
from logo_textures import original, quantize, DIR
S = 6; FONT = str(ROOT / 'NanumSquareNeo-eHv.ttf')


def text(s, box, shear, layers, grad=None, shadow=None, gap=0):
    """box(x0,y0,x1,y1)에 글자 면이 꽉 차게. layers: 바깥쪽부터 (두께px, 색). grad: 면의 위/아래 색."""
    f = ImageFont.truetype(FONT, 400); l, t, r, b = f.getbbox(s)
    m = Image.new('L', (r - l + 40, b - t + 40)); ImageDraw.Draw(m).text((20 - l, 20 - t), s, font=f, fill=255)
    m = m.crop(m.getbbox()); x0, y0, x1, y1 = box; h = round((y1 - y0) * S); sl = shear * h; w = round((x1 - x0) * S - sl)
    m = m.resize((w, h), Image.LANCZOS); big = Image.new('L', (512 * S, 128 * S)); big.paste(m, (round(x0 * S), round(y0 * S)))
    y1s = y1 * S; big = big.transform(big.size, Image.AFFINE, (1, shear, -shear * y1s, 0, 1, 0), Image.BICUBIC)
    a = np.asarray(big).astype(np.float32) / 255; dist = cv2.distanceTransform((a < .5).astype(np.uint8), cv2.DIST_L2, 5) / S
    out = np.zeros((128 * S, 512 * S, 4), np.float32)
    def put(al, c): out[:, :, :3] = np.asarray(c[:3]) * al[..., None] + out[:, :, :3] * (1 - al[..., None]); out[:, :, 3] = al + out[:, :, 3] * (1 - al)
    if shadow: M = np.float32([[1, 0, shadow[0] * S], [0, 1, shadow[1] * S]]); put(cv2.warpAffine(np.clip(shadow[2] + .5 - dist, 0, 1), M, (512 * S, 128 * S)), shadow[3])
    for wd, c in layers:
        al = np.clip((wd - dist) * S + .5, 0, 1) if len(c) == 3 else np.clip(1 - dist / wd, 0, 1) ** .7 * c[3]
        put(al.astype(np.float32), c)
    if grad:
        Y = np.clip((np.arange(128 * S) / S - y0) / (y1 - y0), 0, 1)[:, None, None]
        face = np.asarray(grad[0]) * (1 - Y) + np.asarray(grad[1]) * Y; out[:, :, :3] = face * a[..., None] + out[:, :, :3] * (1 - a[..., None]); out[:, :, 3] = a + out[:, :, 3] * (1 - a)
    return cv2.resize(out, (512, 128), interpolation=cv2.INTER_AREA)        # 미리 곱한 RGBA(0~255, 0~1)


def over(base, *layers):
    p = base.astype(np.float32).copy(); p[:, :, 3] /= 255; p[:, :, :3] *= p[:, :, 3:]
    for l in layers: p = l + p * (1 - l[:, :, 3:])
    return np.clip(np.dstack([p[:, :, :3] / np.maximum(p[:, :, 3:], 1e-4), p[:, :, 3] * 255]), 0, 255)


def inpaint(o, mask, keep=None):
    """가려진 그림(방망이·깃발)을 주변으로 메운다. 원래 그림 밖(keep=False)은 투명."""
    r = o.copy(); m = mask.astype(np.uint8) * 255
    src = o[:, :, :3].copy(); solid = o[:, :, 3] > 200; m[~solid & (keep if keep is not None else False)] = 255
    r[:, :, :3] = cv2.inpaint(src, m | ((~solid).astype(np.uint8) * 255), 4, cv2.INPAINT_TELEA)
    if keep is not None: r[:, :, 3] = np.where(mask, np.where(keep, 255, 0), o[:, :, 3])
    return r


def hull(o, sel):
    c, _ = cv2.findContours(sel.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); return c


W, K = (255, 255, 255), (0, 0, 0)


def interleague():
    o = original('PRETIT_IL.CHK', 'TEX00').copy(); o[:, 165:] = 0
    return over(o, text('양대 리그 교류전', (170, 46, 402, 79), 0.06, [(3.4, (0, 0, 0, .75)), (2.0, K)], ((255, 255, 255), (170, 170, 170))))


def allstar():
    o = original('PRETIT_AS.CHK', 'TEX00').copy(); o[66:] = 0; o[60:, :196] = 0; o[60:, 318:] = 0; B = (78, 124, 208)
    a = text('올스타', (186, 67, 332, 92), 0.3, [(7.2, B), (5.6, K)], (W, (235, 240, 250)))
    b = text('게임', (222, 101, 304, 119), 0.3, [(6.2, B), (4.8, K)], ((60, 205, 215), (40, 190, 180)))
    c = text('올스타', (186, 67, 332, 92), 0.3, [(5.6, K)], (W, (235, 240, 250)))
    return over(o, b, a, text('게임', (222, 101, 304, 119), 0.3, [(4.2, K)], ((60, 205, 215), (40, 190, 180))), c)


def climax(f, pac, n):
    o = original(f, 'TEX00').copy(); Y, X = np.mgrid[:128, :512]; r, g, b, al = [o[:, :, i].astype(int) for i in range(4)]
    if n == 2: k = original(f.replace('2.', '1.'), 'TEX00'); o[84:, :180] = k[84:, :180]      # 방망이 손잡이가 덜 가려진 1스테이지 그림
    stage = ((Y >= 90) & (X >= 178)) | ((Y >= 109) & (X < 178)); o[stage] = 0
    fx = 328 if pac else 323; o[(X >= fx) & (Y < 92)] = 0; o[(X >= 290) & (Y >= 45) & (Y < 90)] = 0
    fl = (X >= fx - 12) & (X < fx - 1) & (Y >= 34) & (Y < 44); q = o[30:42, fx - 25:fx - 2].reshape(-1, 4); u, c = np.unique(q, axis=0, return_counts=True); o[fl] = u[c.argmax()]
    oval = ((X - 206) / 70.0) ** 2 + ((Y - 57) / 33.0) ** 2 <= 1.0
    band = (Y >= 45) & (Y <= 75) & (X >= 143) & (X <= 318); dark = (o[:, :, :3].sum(2) < 120)
    near = cv2.dilate(dark.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    m = band & near; bats = np.zeros_like(m)
    o = inpaint(o, m, oval | (al > 250) & (X < 262)); o[band & (X > 268) & ~oval] = 0
    edge = (28, 70, 160) if pac else (0, 110, 70); face = ((0, 160, 233), (0, 160, 233)) if pac else ((0, 176, 132), (0, 176, 132)); glow = (0, 130, 215) if pac else (20, 150, 105)
    ttl = text('클라이맥스', (149, 50, 305, 71), 0.28, [(3.0, edge), (1.8, (250, 250, 250))], ((22, 8, 8), (22, 8, 8)))
    lg = text('퍼' if pac else '센', (316, 40, 370, 83), 0.16, [(4.6, (245, 245, 245)), (3.4, edge), (2.0, (245, 245, 245))], face)
    st = text(f'제{n} 스테이지', (177, 95, 342, 116), 0.28, [(6.0, glow + (1.,)), (3.2, K)], (W, W))
    return over(o, lg, ttl, st)


def flag(f, s, x0, x1):
    o = original(f, 'TEX00').copy(); Y, X = np.mgrid[:128, :512]; a = o[:, :, 3]; rows = (Y >= 38) & (Y <= 67)
    # 깃발 좌우 경계: 글자 띠 위·아래 행의 경계를 이어 만든다.
    def ext(y): q = np.where(a[y] > 200)[0]; return q.min(), q.max()
    (l0, r0), (l1, r1) = ext(36), ext(70); t = (Y - 36) / 34; keep = (X >= l0 + (l1 - l0) * t) & (X <= r0 + (r1 - r0) * t)
    c = o[:, :, :3].astype(int); sat = c.max(2) - c.min(2)
    m = rows & ((cv2.dilate(((sat < 45) & (a > 40)).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) | ~keep)
    return over(inpaint(o, m, keep), text(s, (x0, 44, x1, 68), 0.28, [(1.6, (40, 40, 40))], (W, (225, 225, 225)), (1.6, 2.0, 1.2, (20, 20, 20))))


def asia():
    o = original('PRETIT_KC.CHK', 'TEX00').copy(); Y, X = np.mgrid[:128, :512]; B = (0, 104, 183)
    o[(X >= 163) & (X < 312) & (Y < 70)] = 0
    m = (X >= 312) & (X < 374) & (Y < 70) & (o[:, :, 3] > 0); k = (m & (o[:, :, 3] > 128)).astype(np.uint8); e = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)); k = cv2.morphologyEx(cv2.morphologyEx(k, cv2.MORPH_CLOSE, e), cv2.MORPH_OPEN, e); o[m] = 0; o[k > 0] = B + (255,)
    return over(o, text('아시아 시리즈', (168, 26, 368, 57), 0.12, [(3.0, W)], (B, B)))


def modeask():
    """모드 선택 화면 안내문: 원본처럼 진회색 글자에 옅은 흰 테두리."""
    o = original('NPBWBC.CHK', 'TEX00').copy(); o[:30] = 0
    t = text('플레이할 모드를 선택하세요', (52, 4, 276, 21), 0, [(1.2, (235, 235, 235))], ((52, 52, 52), (52, 52, 52)))
    return over(o, np.vstack([t, np.zeros_like(t)]))


ART = {'NPBWBC_TEX00': modeask, 'PRETIT_IL': interleague, 'PRETIT_AS': allstar, 'PRETITCEN': lambda: flag('PRETITCEN.CHK', '센트럴 리그 공식전', 118, 392),
       'PRETITPAC': lambda: flag('PRETITPAC.CHK', '퍼시픽 리그 공식전', 112, 396), 'PRETIT_KC': asia}
for _l, _p in (('C', False), ('P', True)):
    for _n in (1, 2): ART[f'PRETITC{_l}{_n}'] = lambda p=_p, n=_n, l=_l: climax(f'PRETITC{l}{n}.CHK', p, n)

if __name__ == '__main__':
    sh = Image.new('RGB', (1560, 1950), (90, 90, 90))
    for i, (n, fn) in enumerate(ART.items()):
        q = quantize(np.round(fn())); Image.fromarray(q, 'RGBA').save(DIR / (n + '.png'))
        v = q.copy(); v[:, :, 3] = np.minimum(v[:, :, 3].astype(int) * 2, 255); im = Image.fromarray(v, 'RGBA').crop((90, 0, 425, 128) if n[0] == 'P' else (40, 0, 375, 128)).resize((780, 298), Image.BICUBIC)
        sh.paste(im, ((i % 2) * 780, i // 2 * 320), im)
    sh.save(ROOT / 'work/issue2/pre_k.png')
