"""패치 ISO의 실행 파일 CRC(PCSX2 방식: 32비트 워드 XOR)와 와이드 패치 대상 명령 4곳을 원본과 비교한다."""
import struct, sys
from inventory import ROOT, WORK
from build import iso_entries

ADDRS = [0x0014CB88, 0x0014CBC0, 0x0014CBCC, 0x0014CD68]


def crc(d):
    c = 0
    for (w,) in struct.iter_unpack('<I', d[:len(d) // 4 * 4]): c ^= w
    return c


def words(d):
    phoff, = struct.unpack_from('<I', d, 28); n, = struct.unpack_from('<H', d, 44)
    out = []
    for a in ADDRS:
        for i in range(n):
            t, off, va, pa, fs = struct.unpack_from('<IIIII', d, phoff + i * 32)
            if t == 1 and va <= a < va + fs:
                out.append(struct.unpack_from('<I', d, off + a - va)[0]); break
        else: out.append(None)
    return out


def main(iso):
    e = next(x for x in iso_entries() if x['name'] == 'SLPM_551.58')
    with open(iso, 'rb') as f: f.seek(e['offset']); d = f.read(e['size'])
    o = (WORK / 'SLPM_551.58').read_bytes()
    print('CRC %08X' % crc(d))
    print('targets', ['%08X' % w for w in words(d)], 'same_as_original', words(d) == words(o))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / 'Pro Yakyuu Spirits 6 (Japan) (Korean DEV).iso'))
