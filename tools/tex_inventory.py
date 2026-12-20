"""원본·패치 ISO의 모든 CHK 텍스처를 풀어 work/texall/{orig,ko}/<CHK>/<TEX>.png 로 저장하고,
work/texall/index.json 에 크기·변경 여부를 기록한다. python tools/tex_inventory.py"""
import sys, json, hashlib
sys.path.insert(0, __import__('os').path.dirname(__file__))
from inventory import WORK, ROOT
from analyze import chunks
from textures import decode
from palette_links import resolve
from multiprocessing import Pool
ISOS = {'orig': ROOT / 'Pro Yakyuu Spirits 6 (Japan).iso', 'ko': ROOT / 'Pro Yakyuu Spirits 6 (Japan) (Korean DEV).iso'}
OUT = WORK / 'texall'


def one(e):
    res = {}
    for k, iso in ISOS.items():
        with open(iso, 'rb') as f:
            f.seek(e['offset']); d = list(chunks(f.read(e['size'])))
        allc = {a: b for a, _, b in d}
        for t, _, v in d:
            if not (v.startswith(b'PS2TEX') and v[32:36] == b'tex_'): continue
            try: im = decode(v, resolve(allc, t))
            except Exception: continue
            p = OUT / k / e['name'] / (t + '.png'); p.parent.mkdir(parents=True, exist_ok=True); im.save(p)
            r = res.setdefault(t, {'size': im.size})
            r[k] = hashlib.md5(im.tobytes()).hexdigest()
    return e['name'], res


if __name__ == '__main__':
    inv = json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))
    E = [e for e in inv['fbd'] if e['name'].endswith('.CHK')]
    with Pool(16) as p: R = dict(p.imap_unordered(one, E, 8))
    idx = {n: {t: {'size': v['size'], 'changed': v.get('orig') != v.get('ko')} for t, v in r.items()} for n, r in R.items() if r}
    (OUT / 'index.json').write_text(json.dumps(idx, indent=0), encoding='utf-8')
    n = sum(len(r) for r in idx.values()); c = sum(v['changed'] for r in idx.values() for v in r.values())
    print('CHK', len(idx), 'textures', n, 'changed', c)
