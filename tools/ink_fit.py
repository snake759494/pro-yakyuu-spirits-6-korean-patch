"""원본 일본어 글자의 실제 잉크 범위·색·외곽선을 측정해 한글을 같은 크기로 다시 그린다.
measure(crop, bg) -> 측정값, render(text, m, size) -> RGBA 이미지"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from inventory import ROOT
FONT = str(ROOT / 'NanumSquareNeo-cBd.ttf')


def ink_mask(crop, bg):
    a = np.asarray(crop).astype(int)
    if bg is None or bg[3] == 0: return a[:, :, 3] > 48
    d = np.abs(a - np.array(bg)).sum(2)
    return d > 60


def _strip_frame(m):
    """테두리에 닿는 긴 연결요소(칸 테두리·선)를 지운다."""
    from scipy import ndimage
    lab, n = ndimage.label(m); H, W = m.shape
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl; h = ys.stop - ys.start; w = xs.stop - xs.start
        touch = ys.start == 0 or xs.start == 0 or ys.stop == H or xs.stop == W
        dens = (lab[sl] == i).sum() / float(w * h)
        if touch and dens < 0.3 and (w > 0.8 * W or h > 0.9 * H and w < 0.15 * W): m[lab == i] = False
    return m


def measure(crop, bg, mask=None):
    """잉크 경계 상자, 줄 범위, 채움색, 외곽선색과 두께."""
    a0 = np.asarray(crop)
    if mask is not None:
        m = mask
    elif bg is None or bg[3] == 0:
        b = np.concatenate([a0[0], a0[-1], a0[:, 0], a0[:, -1]])
        if (b[:, 3] > 128).mean() > 0.6:
            u, n = np.unique(b // 8 * 8, axis=0, return_counts=True); bg = tuple(int(v) for v in u[n.argmax()])
    if mask is None: m = ink_mask(crop, bg)
    if mask is None and m.mean() > 0.6 and (a0[:, :, 3] > 128).mean() > 0.5:      # 버튼 칠 위 글자: 내부 최빈색을 배경으로
        op = a0[a0[:, :, 3] > 128]; u, n = np.unique(op // 24 * 24, axis=0, return_counts=True)
        c = u[n.argmax()] + 12; bgi = tuple(int(v) for v in c[:3]) + (255,)
        d = np.abs(a0[:, :, :3].astype(int) - np.array(bgi[:3])).sum(2)
        m = (d > 110) & (a0[:, :, 3] > 128)
    if mask is None: m = _strip_frame(m)
    if m.sum() < 4 or m.mean() > 0.6: return None
    ys, xs = np.where(m); W, H = crop.size
    if sum([xs.min() <= 0, ys.min() <= 0, xs.max() >= W - 1, ys.max() >= H - 1]) >= 4: return None

    ys, xs = np.where(m)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    a = np.asarray(crop)
    core = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
    edge = m & ~core
    def mode(sel, amin=200):
        sel = sel & (a[:, :, 3] >= amin)
        if sel.sum() == 0: return None
        c = a[sel] // 16 * 16 + 8; c[:, 3] = 255; u, n = np.unique(c, axis=0, return_counts=True); return tuple(int(v) for v in u[n.argmax()])
    fill = mode(core) or mode(m) or mode(m, 100); out = mode(edge, 160)
    lum = lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    stroke = 0
    if out is not None and fill is not None and abs(lum(out) - lum(fill)) > 70:
        stroke = 1 if box[3] - box[1] < 30 else 2
    else: out = None
    # 흰(밝은) 글자 + 검은 외곽선: 굵은 외곽선이 침식 후 중심에 남아 채움색을 검정으로 잘못 고르는 경우를 바로잡는다.
    sel = m & (a[:, :, 3] >= 160)
    if sel.sum() >= 8:
        px = a[sel][:, :3].astype(int); L = 0.3 * px[:, 0] + 0.59 * px[:, 1] + 0.11 * px[:, 2]
        light, dark = L > 150, L < 70
        if light.mean() >= 0.12 and dark.mean() >= 0.12 and (fill is None or lum(fill) < 150):
            def md(q):
                c = q // 16 * 16 + 8; u, n = np.unique(c, axis=0, return_counts=True); return tuple(int(v) for v in u[n.argmax()]) + (255,)
            fill = md(px[light]); out = md(px[dark])
            stroke = 2 if box[3] - box[1] >= 20 else 1
        elif dark.mean() >= 0.12 and out is None and fill is not None and lum(fill) > 110:
            c = px[dark] // 16 * 16 + 8; u, n = np.unique(c, axis=0, return_counts=True); out = tuple(int(v) for v in u[n.argmax()]) + (255,)
            stroke = 2 if box[3] - box[1] >= 24 else 1
    rows = m.any(1); lines = []; y = 0
    while y < len(rows):
        if rows[y]:
            s = y
            while y < len(rows) and rows[y]: y += 1
            lines.append((s, y))
        else: y += 1
    return dict(box=box, fill=fill, out=out, stroke=stroke, lines=lines, size=crop.size)


def _draw(text, size, m, sx=1.0):
    f = ImageFont.truetype(FONT, size)
    st = m['stroke']
    im = Image.new('RGBA', (size * (len(text) + 2) + 20, int(size * 1.6 * (text.count('\n') + 1)) + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).multiline_text((10, 10), text, font=f, fill=m['fill'], stroke_width=st,
                                      stroke_fill=m['out'] or (0, 0, 0, 0), spacing=max(1, size // 5), align='center')
    im = im.crop(im.getbbox())
    if sx != 1.0: im = im.resize((max(1, round(im.width * sx)), im.height), Image.LANCZOS)
    return im


def render(text, m, maxw):
    """원본 잉크 높이에 맞춘 글자 그림. 폭이 maxw를 넘으면 가로만 줄이고(최소 0.7배) 그래도 넘으면 크기를 줄인다."""
    bx = m['box']; H = bx[3] - bx[1]
    size = max(6, H)
    for _ in range(80):
        g = _draw(text, size, m)
        if g.height <= H or size <= 6: break
        size -= 1
    while size < 200:                                  # 너무 작으면 키운다
        g2 = _draw(text, size + 1, m)
        if g2.height > H: break
        size += 1; g = g2
    sx = 1.0
    if g.width > maxw:
        sx = maxw / g.width
        while sx < 0.5 and size > 6:
            size -= 1; g = _draw(text, size, m); sx = min(1.0, maxw / g.width)
        g = _draw(text, size, m, sx)
    return g, size, sx


def place(g, m, rect_w, rect_h):
    """원본 잉크의 정렬(왼쪽·가운데·오른쪽)과 세로 중심을 따른다."""
    bx = m['box']; left = bx[0]; right = rect_w - bx[2]
    if abs(left - right) <= 3 or g.width > bx[2] - bx[0] + 4: cx = (bx[0] + bx[2]) / 2 - g.width / 2
    elif left < right: cx = bx[0]
    else: cx = bx[2] - g.width
    cx = min(max(0, cx), rect_w - g.width)
    cy = (bx[1] + bx[3]) / 2 - g.height / 2
    cy = min(max(0, cy), rect_h - g.height)
    return int(round(cx)), int(round(cy))
