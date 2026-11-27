# -*- coding: utf-8 -*-
import re
HEX = r"D:/桌面文件路径/3_工作/CheetahTool/烧录校准文件/Piccolo_TMS320F28023_HUD_LED_Controller.hex"
LOG = r"C:/Users/Administrator/Desktop/SPI烧录.log"

mem = {}; base = 0
for line in open(HEX):
    line = line.strip()
    if not line or line[0] != ':': continue
    d = bytes.fromhex(line[1:]); ll=d[0]; a16=(d[1]<<8)|d[2]; typ=d[3]; p=d[4:4+ll]
    if typ == 0x04: base = int.from_bytes(p,'big')<<16
    elif typ == 0x00:
        for i in range(0,len(p),2):
            if i+1<len(p): mem[base+a16+(i>>1)] = int.from_bytes(p[i:i+2],'big')

hex_raw = b''.join(mem[a].to_bytes(2,'big') for a in sorted(mem))

# 提取 log 每条 F6 命令的 MOSI, 按 LEN 字段正确截取未转义 data
def mosi(line):
    toks = re.findall(r'[0-9A-Fa-f]{4}', line)
    out = [int(t[0:2],16) for t in toks]
    for i,v in enumerate(out):
        if v==0xA5: return out[i:]
    return []

# 未转义: 从 wire 字节流恢复 LEN 个字节
def unescape_n(wire, n):
    out=[]; i=0
    while len(out)<n and i < len(wire):
        b=wire[i]
        if b==0x5A and i+1<len(wire):
            if wire[i+1]==0x5A: out.append(0x5A); i+=2
            elif wire[i+1]==0x00: out.append(0xA5); i+=2
            else: out.append(b); i+=1
        else: out.append(b); i+=1
    return bytes(out)

log_headers=[]; log_payload=b''
for line in open(LOG, encoding='utf-8', errors='replace'):
    m = mosi(line)
    if len(m)<4 or m[0]!=0xA5 or m[1]!=0xF6: continue
    LEN = m[2]
    data = unescape_n(m[3:], LEN)   # 取 LEN 个未转义字节
    # 校验和验证
    ck_calc = (m[1] + LEN + sum(data)) & 0xFF
    # 实际 ck: 线上 data 之后 (escaped) 第一个字节
    if data[0] == 0x01:   # header
        addr = int.from_bytes(data[1:5],'little'); cnt=int.from_bytes(data[5:9],'little')
        log_headers.append((addr,cnt))
    elif data[0] == 0x02:  # program data
        log_payload += data[1:]

print("log 程序头:", [(hex(a),c) for a,c in log_headers])
print("hex 原始字节:", len(hex_raw), "  log payload 字节:", len(log_payload))
n = min(len(hex_raw), len(log_payload))
print("前 %d 字节完全一致: %s" % (n, hex_raw[:n]==log_payload[:n]))
if hex_raw[:n]!=log_payload[:n]:
    for i in range(n):
        if hex_raw[i]!=log_payload[i]:
            print("差异@%d hex=%02X log=%02X"%(i,hex_raw[i],log_payload[i])); break
