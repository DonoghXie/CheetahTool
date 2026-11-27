# -*- coding: utf-8 -*-
import re, sys

LOG = r"C:/Users/Administrator/Desktop/SPI烧录.log"

def parse_mosi_miso(line):
    # 去掉时间戳, 每 4 hex = [MOSI 2hex][MISO 2hex]
    toks = re.findall(r'[0-9A-Fa-f]{4}', line)
    mosi, miso = [], []
    for t in toks:
        mosi.append(int(t[0:2], 16))
        miso.append(int(t[2:4], 16))
    return mosi, miso

packets = []  # (line_no, cmd, len, data, cksum, status, mosi_len)
for lineno, raw in enumerate(open(LOG, encoding='utf-8', errors='replace'), 1):
    mosi, miso = parse_mosi_miso(raw)
    if not mosi:
        continue
    # 找 0xA5 起始
    i = 0
    while i < len(mosi):
        if mosi[i] == 0xA5 and i+2 < len(mosi):
            cmd = mosi[i+1]
            ln  = mosi[i+2]
            if i+3+ln < len(mosi):
                data = mosi[i+3:i+3+ln]
                ck = mosi[i+3+ln]
                calc = (cmd + ln + sum(data)) & 0xFF
                # 状态字节: 数据+校验和之后若干 padding 0x00, MISO 对应位置非 FF
                # 找 MISO 里第一个非 FF 且 MOSI 为 0x00 的位置作为 status
                status = None
                for j in range(i+3+ln, len(mosi)):
                    if miso[j] != 0xFF and mosi[j] == 0x00:
                        status = miso[j]; break
                packets.append((lineno, cmd, ln, data, ck, calc, status, len(mosi)))
                i = i + 3 + ln + 1
                continue
        i += 1

# 汇总: 按 CMD 统计
from collections import Counter
cnt = Counter(p[1] for p in packets)
print("=== 命令码分布 (CMD : 次数) ===")
for c, n in sorted(cnt.items()):
    print("  0x%02X : %d" % (c, n))

print("\n=== 逐条命令 (行号 | CMD | LEN | 校验和[算/实] | 状态) ===")
for lineno, cmd, ln, data, ck, calc, status, _ in packets:
    ok = "OK" if ck == calc else "MISMATCH"
    print("  L%03d CMD=%02X LEN=%02X ck=%02X(算%02X %s) status=%s data_head=%s"
          % (lineno, cmd, ln, ck, calc, ok, hex(status) if status is not None else '?',
             ' '.join('%02X'%b for b in data[:8])))
