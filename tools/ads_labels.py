"""구장 광고판·전광판 일본어(work/ads/found.tsv, 전수조사 결과)를 한글로 덮는다.
대략 위치(비율) 안에서 바탕 최빈색과 글자 잉크를 직접 재어 정확한 상자로 좁히고,
바탕색으로 채운 뒤 원본 잉크 크기에 맞춰 한글을 그린다. 같은 구장의 낮·밤·WBC 판에 함께 적용한다."""
import re, json, os
import numpy as np
from PIL import Image
from inventory import ROOT, WORK

STAD = re.compile(r'^(W?[DN])(MIYAGI|KOSHIEN|HIROSHIMA|FUKUOKA|YOKOHAMA|SAPPORO|SEIBU|CHIBA|CHIHO|NAGOYA|OSAKA|TOKYO|BOCCYAN|KOBE|MAJOR|JINGU|MUSCAT|SHIMIN)$')
SKIP = set()


def refine_alpha(a, fr):
    """팬스 광고: 투명 바탕 위 글자(알파 마스크). 잉크=불투명 픽셀, 바탕=투명 픽셀."""
    H, W = a.shape[:2]
    X0 = max(0, int(fr[0] * W) - 3); Y0 = max(0, int(fr[1] * H) - 3); X1 = min(W, int(fr[2] * W + 0.999) + 3); Y1 = min(H, int(fr[3] * H + 0.999) + 3)
    c = a[Y0:Y1, X0:X1]
    ink = c[:, :, 3] > 100
    if ink.sum() < 6 or (~ink).sum() == 0: return None
    iy, ix = np.where(ink)
    r = (X0 + max(0, ix.min() - 1), Y0 + max(0, iy.min() - 1), X0 + min(X1 - X0, ix.max() + 2), Y0 + min(Y1 - Y0, iy.max() + 2))
    by, bx = [int(v[0]) for v in np.where(~ink)]
    col = c[ink][:, :3].mean(0)
    return r, (X0 + bx, Y0 + by), bool(0.3 * col[0] + 0.59 * col[1] + 0.11 * col[2] > 128)


def refine(a, fr, alpha=False):
    if alpha:
        r = refine(a, fr)
        return r or refine_alpha(a, fr)
    H, W = a.shape[:2]
    x0, y0, x1, y1 = fr
    X0 = max(0, int(x0 * W) - 2); Y0 = max(0, int(y0 * H) - 2); X1 = min(W, int(x1 * W + 0.999) + 2); Y1 = min(H, int(y1 * H + 0.999) + 2)
    if X1 - X0 < 4 or Y1 - Y0 < 4: return None
    c = a[Y0:Y1, X0:X1].astype(int)
    op = c[:, :, 3] > 128
    if op.mean() < 0.5: return None
    q = c[op][:, :3] // 24 * 24
    u, n = np.unique(q, axis=0, return_counts=True); bgq = u[n.argmax()]
    near = (np.abs(c[:, :, :3] // 24 * 24 - bgq).sum(2) == 0) & op
    ys, xs = np.where(near)
    bx, by = int(xs[0]), int(ys[0])
    bg = c[by, bx, :3]
    ink = (np.abs(c[:, :, :3] - bg).sum(2) > 110) & op
    if ink.sum() < 6: return None
    # 상자 밖으로 이어진 글자까지: 상자를 키운 창에서 같은 바탕 위 잉크를 이어 붙인다.
    from scipy import ndimage
    bw, bh = X1 - X0, Y1 - Y0
    vert = bh > 1.5 * bw
    mx = max(2, min((bh if vert else bw) // 4, 8)) if not vert else max(1, min(bw // 6, 3))
    my = max(2, min(bh // 4, 8)) if vert else max(1, min(bh // 6, 3))
    WX0 = max(0, X0 - mx); WY0 = max(0, Y0 - my); WX1 = min(W, X1 + mx); WY1 = min(H, Y1 + my)
    cw = a[WY0:WY1, WX0:WX1].astype(int)
    inkw = (np.abs(cw[:, :, :3] - bg).sum(2) > 110) & (cw[:, :, 3] > 128)
    bgw = (np.abs(cw[:, :, :3] - bg).sum(2) <= 60) & (cw[:, :, 3] > 128)
    if bh > 1.5 * bw: st = np.ones((2 * max(2, bw // 4) + 1, 3))      # 세로쓰기
    else: st = np.ones((3, 2 * max(2, bh // 4) + 1))
    blob = ndimage.binary_dilation(inkw, structure=st)
    lab, _ = ndimage.label(blob)
    hit = set(np.unique(lab[Y0 - WY0:Y1 - WY0, X0 - WX0:X1 - WX0][ink])) - {0}
    sel = np.isin(lab, list(hit)) & inkw
    iy, ix = np.where(sel)
    if len(iy) < 6: return None
    r = (WX0 + max(0, ix.min() - 1), WY0 + max(0, iy.min() - 1), WX0 + min(WX1 - WX0, ix.max() + 2), WY0 + min(WY1 - WY0, iy.max() + 2))
    ink = sel; c = cw
    inkc = c[ink][:, :3].mean(0)
    lum = lambda v: 0.3 * v[0] + 0.59 * v[1] + 0.11 * v[2]
    white = bool(lum(inkc) > lum(bg))
    return r, (X0 + bx, Y0 + by), white


def texture_keys():
    """구장 CHK별 {텍스처 번호: 내부 이름}. 원본에서 한 번 뽑아 work/ads/texkeys.json에 둔다."""
    p = WORK / 'ads' / 'texkeys.json'
    if not p.exists():
        from inventory import ISO
        from analyze import chunks
        K = {}
        with ISO.open('rb') as f:
            for e in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['fbd']:
                if not STAD.match(e['name'][:-4]): continue
                f.seek(e['offset']); K[e['name']] = {t: v[36:112].split(bytes(1))[0].decode('latin1') for t, _, v in chunks(f.read(e['size'])) if v.startswith(b'PS2TEX') and v[32:36] == b'tex_'}
        p.write_text(json.dumps(K), encoding='utf-8')
    return json.loads(p.read_text(encoding='utf-8'))


def labels():
    ps = [WORK / 'ads' / n for n in ('fine.tsv', 'fine2.tsv', 'fine3.tsv') if (WORK / 'ads' / n).exists()]   # 정밀조사 1·2차
    idx = json.loads((WORK / 'texall' / 'index.json').read_text(encoding='utf-8'))
    keys = texture_keys()
    out = []; done = set()
    for p, line in ((p, l) for p in ps for l in p.read_text(encoding='utf-8').splitlines()):
        f = line.split('\t')
        if len(f) < 8: continue
        chk, tex, ja, ko = f[0], f[1], f[6], f[7]
        try: px = [int(float(v)) for v in f[2:6]]
        except ValueError: continue
        if ja in SKIP or not ko.strip(): continue
        m = STAD.match(chk)
        if not m: continue
        png = WORK / 'texall' / 'orig' / (chk + '.CHK') / (tex + '.png')
        if not png.exists(): continue
        a = np.asarray(Image.open(png).convert('RGBA'))
        H, W = a.shape[:2]
        r = refine(a, (px[0] / W, px[1] / H, px[2] / W, px[3] / H), alpha=p.name == "fine3.tsv")
        if not r: continue
        rect, bgp, white = r
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        text = '\n'.join(ko.replace(' ', '')) if h > 2.2 * w and len(ko) > 1 else ko
        for c, v in idx.items():
            mm = STAD.match(c[:-4])
            if not mm or mm.group(2) != m.group(2): continue
            # 낮·밤 판은 같은 광고라도 텍스처 번호가 다르다. 내부 이름으로 짝을 찾는다.
            for u in [u for u, k in keys[c].items() if k == keys[chk + '.CHK'][tex]]:
                if u not in v or tuple(v[u]['size']) != (a.shape[1], a.shape[0]): continue
                key = (c, u, rect)
                if key in done: continue
                done.add(key)
                out.append((c, u, [(rect, text, max(8, h), white, bgp)]))
    return _dedupe(out)


def _dedupe(out):
    """같은 텍스처에서 이미 그린 상자와 25% 넘게 겹치는 작은 상자는 버린다(조사 중복·확장 충돌)."""
    by = {}
    for c, t, ls in out: by.setdefault((c, t), []).append(ls[0])
    res = []
    for (c, t), ls in by.items():
        ls.sort(key=lambda it: -(it[0][2] - it[0][0]) * (it[0][3] - it[0][1])); keep = []
        for it in ls:
            r = it[0]; ar = (r[2] - r[0]) * (r[3] - r[1])
            if any(max(0, min(r[2], k[0][2]) - max(r[0], k[0][0])) * max(0, min(r[3], k[0][3]) - max(r[1], k[0][1])) > 0.25 * ar for k in keep): continue
            keep.append(it)
        res += [(c, t, [it]) for it in keep]
    return res
