"""Resolve PS2TEX palettes, including legacy CP4/CP8 resource names."""
import re
from functools import lru_cache

@lru_cache(None)
def external_palette(filename,palname):
    import json
    from inventory import WORK,ISO
    from analyze import chunks
    e=next(e for e in json.loads((WORK/'inventory.json').read_text(encoding='utf-8'))['fbd'] if e['name']==filename)
    with ISO.open('rb') as f:
        f.seek(e['offset']);d={n:b for n,_,b in chunks(f.read(e['size']))}
    return d[palname]

def resolve(d,texture):
    tex=d[texture];key=tex[36:112].split(b'\0')[0]
    pals={n:b for n,b in d.items() if b.startswith(b'PS2TEX') and b[32:36]==b'pal_'}
    matches=[b for b in pals.values() if b[36:112].split(b'\0')[0]==key]
    if matches:
        assert all(b==matches[0] for b in matches),(texture,key)
        return matches[0]
    # These chunk names explicitly pair legacy texture and palette resources.
    names=[]
    if texture.startswith('TEX'):names.append('PAL'+texture[3:])
    if texture.endswith('T'):names.append(texture[:-1]+'P')
    if texture.endswith('B'):names.extend([texture[:-1]+'C',texture[:-1]+'C0'])
    for n in names:
        if n in pals:
            b=pals[n];assert len(b)-160 in ([64,1024] if tex[116]==20 else [1024]),(texture,n)
            return b
    normalized=lambda b:re.sub(rb'_cp[48](?=\.bin$)',b'',re.sub(rb'_CP[48]_',b'_',b),flags=re.I)
    matches=[b for b in pals.values() if normalized(b[36:112].split(b'\0')[0])==normalized(key)]
    if len(matches)==1:return matches[0]
    if key.startswith(b'GAME_COMte_situtelop_') and len(pals)==1:
        return next(iter(pals.values()))      # 중계 자막 팀명: 파일 하나의 PAL00을 6장이 함께 쓴다
    if key.startswith(b'GAME_GMsitutelop_'):
        return external_palette('GTLPTA00.CHK','PAL00')
    if b'_GMmvp_deban_turn_' in key and 'PAL02' in pals:
        return pals['PAL02']
    if key.startswith(b'PRETEM_GMplayball_kaisen_'):
        return external_palette('PREKAIPA.CHK','PAL00')
    if key.startswith(b'AURORA_') and list(pals)==['0000P']:
        return pals['0000P']
    if key.startswith(b'ENDING_sr_') and 'SR002P' in pals:
        return pals['SR002P']
    # 구장 광고판 묶음(spo00~08, labkan00~04 등)은 번호만 다른 첫 판의 팔레트를 함께 쓴다.
    fam=lambda b:re.sub(rb'\d+',b'#',normalized(b))
    num=lambda b:int((re.findall(rb'(\d+)',normalized(b)) or [b'0'])[-1])
    cands=[b for b in pals.values() if fam(b[36:112].split(b'\0')[0])==fam(key)]
    if cands:
        lo=[b for b in cands if num(b[36:112].split(b'\0')[0])<=num(key)] or cands
        return max(lo,key=lambda b:num(b[36:112].split(b'\0')[0]))
    if key.startswith(b'GROUND_') and tex[116]==20:
        # 이름으로 짝이 안 맞는 구장 4비트 간판은 같은 구장의 16색 팔레트 중 가장 가까운 것을 쓴다.
        p4=[(n,b) for n,b in pals.items() if len(b)-160==64 and b[36:112].split(bytes(1))[0].startswith(key[:9])]
        if p4:
            tn=int(texture) if texture.isdigit() else 10**6
            lo=[x for x in p4 if x[0].isdigit() and int(x[0])<=tn] or p4
            return max(lo,key=lambda x:int(x[0]) if x[0].isdigit() else -1)[1]
    raise ValueError(('Unresolved palette',texture,key,list(pals)))
