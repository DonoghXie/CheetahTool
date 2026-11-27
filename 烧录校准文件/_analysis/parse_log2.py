# -*- coding: utf-8 -*-
import re
LOG = r"C:/Users/Administrator/Desktop/SPI烧录.log"

def mosi(line):
    toks = re.findall(r'[0-9A-Fa-f]{4}', line)
    out = [int(t[0:2],16) for t in toks]
    # 找第一个 A5 起始
    for i,v in enumerate(out):
        if v == 0xA5:
            return out[i:]
    return []

lines = {}
for n, raw in enumerate(open(LOG, encoding='utf-8', errors='replace'), 1):
    m = mosi(raw)
    if len(m) >= 4 and m[0] == 0xA5 and m[1] == 0xF6:
        lines[n] = m

print("行号 | 总MOSI字节 | 末尾pad | CKSUM | data字节数 | data前6字节")
for n in [6,7,8,126,127,128,137]:
    m = lines[n]
    L = len(m)
    pad = 0
    i = L-1
    while i >= 0 and m[i] == 0x00:
        pad += 1; i -= 1
    ck_idx = L - pad - 1
    ck = m[ck_idx]
    data = m[3:ck_idx]
    print("L%03d: 总长=%d pad=%d ck=%02X data=%d  head=%s" % (n, L, pad, ck, len(data), ' '.join('%02X'%b for b in data[:6])))

# 校验和验证: ck == (F6 + LEN + sum(data)) & 0xFF ?
print("\n=== 校验和验证 (F6 + LEN字节 + data 求和) ===")
for n in [6,7,8,126,127,128,137]:
    m = lines[n]
    L = len(m)
    pad = 0
    i = L-1
    while i >= 0 and m[i] == 0x00:
        pad += 1; i -= 1
    ck = m[L-pad-1]
    data = m[3:L-pad-1]
    LENbyte = m[2]
    calc = (m[1] + LENbyte + sum(data)) & 0xFF
    print("L%03d: LEN字节=%02X data=%d 实ck=%02X 算ck=%02X %s" % (n, LENbyte, len(data), ck, calc, 'OK' if ck==calc else 'MISMATCH'))
