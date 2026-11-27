# -*- coding: utf-8 -*-
"""验证: 从 hex 重建 SPI 烧录帧, 与官方 log 逐字节对比"""
import re

HEX = r"D:/桌面文件路径/3_工作/CheetahTool/烧录校准文件/Piccolo_TMS320F28023_HUD_LED_Controller.hex"
LOG = r"C:/Users/Administrator/Desktop/SPI烧录.log"

# 1. 解析 hex -> {word addr: 16bit word} (大端字)
mem = {}
base = 0
for line in open(HEX):
    line = line.strip()
    if not line or line[0] != ':':
        continue
    d = bytes.fromhex(line[1:])
    ll = d[0]; a16 = (d[1]<<8)|d[2]; typ = d[3]; p = d[4:4+ll]
    if typ == 0x04:
        base = int.from_bytes(p, 'big') << 16
    elif typ == 0x00:
        for i in range(0, len(p), 2):
            if i+1 < len(p):
                mem[base + a16 + (i>>1)] = int.from_bytes(p[i:i+2], 'big')

# 连续块
addrs = sorted(mem)
blocks = []
s = e = addrs[0]
for a in addrs[1:]:
    if a == e+1: e = a
    else: blocks.append((s,e)); s=e=a
blocks.append((s,e))
print("hex 数据块:", [(hex(s), hex(e), e-s+1) for s,e in blocks])

# 2. 转义 + 组帧函数
def esc(data):
    out = []
    for b in data:
        if b == 0x5A: out += [0x5A, 0x5A]
        elif b == 0xA5: out += [0x5A, 0x00]
        else: out.append(b)
    return out

def frame(cmd, data):
    ln = len(data)
    ck = (cmd + ln + sum(data)) & 0xFF
    wire = [0xA5, cmd, ln] + esc(list(data) + [ck])
    return wire

# 3. 重建程序数据帧 (opcode 02, 每块 254 字节)
chunks = []
for s,e in blocks:
    words = [mem[a] for a in range(s, e+1)]
    raw = b''.join(w.to_bytes(2,'big') for w in words)  # 大端
    chunks.append(('HEADER', s, len(words)))
    for i in range(0, len(raw), 254):
        chunks.append(('DATA', raw[i:i+254]))

# 4. 对比 log
log_toks = []
for line in open(LOG, encoding='utf-8', errors='replace'):
    toks = re.findall(r'[0-9A-Fa-f]{4}', line)
    mos = [int(t[0:2],16) for t in toks]
    for i,v in enumerate(mos):
        if v == 0xA5:
            log_toks.append(mos[i:]); break

# 提取 log 里的 F6 程序数据 (opcode 02)
log_data_stream = []
for mos in log_toks:
    if len(mos) >= 4 and mos[0]==0xA5 and mos[1]==0xF6:
        # 找 opcode 02 的行
        # 未转义还原: 解析 data, 处理 5A 5A / 5A 00
        pass

# 更简单: 直接把 log 中所有 opcode=02 的 payload 拼起来, 未转义后和 hex 对比
def unescape(mos):
    out = []
    i = 3
    while i < len(mos):
        b = mos[i]
        if b == 0x5A and i+1 < len(mos):
            if mos[i+1] == 0x5A: out.append(0x5A)
            elif mos[i+1] == 0x00: out.append(0xA5)
            else: out.append(b)
            i += 2
        else:
            out.append(b); i += 1
    return out

log_headers = []
log_payload = b''
for mos in log_toks:
    if len(mos) >= 5 and mos[0]==0xA5 and mos[1]==0xF6:
        unesc = unescape(mos)
        if len(unesc) >= 2 and unesc[0] == 0x01:  # header
            addr = int.from_bytes(bytes(unesc[1:5]), 'little')
            cnt = int.from_bytes(bytes(unesc[5:9]), 'little')
            log_headers.append((addr, cnt))
        elif len(unesc) >= 2 and unesc[0] == 0x02:  # data
            log_payload += bytes(unesc[1:])

print("\nlog 程序头:", [(hex(a), c) for a,c in log_headers])
print("log 程序数据字节数:", len(log_payload))

# 对比: hex 前 N 字节 vs log payload
hex_raw = b''.join(mem[a].to_bytes(2,'big') for a in sorted(mem))
n = min(len(hex_raw), len(log_payload))
match = hex_raw[:n] == log_payload[:n]
print("hex 原始字节数:", len(hex_raw))
print("前 %d 字节 与 log 完全一致: %s" % (n, match))
if not match:
    for i in range(n):
        if hex_raw[i] != log_payload[i]:
            print("首个差异 @ %d: hex=%02X log=%02X" % (i, hex_raw[i], log_payload[i])); break
