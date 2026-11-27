# -*- coding: utf-8 -*-
HEX = r"D:/桌面文件路径/3_工作/CheetahTool/烧录校准文件/Piccolo_TMS320F28023_HUD_LED_Controller.hex"

mem = {}
for line in open(HEX):
    line = line.strip()
    if not line or line[0] != ':':
        continue
    d = bytes.fromhex(line[1:])
    ll = d[0]; addr16 = (d[1]<<8)|d[2]; typ = d[3]; payload = d[4:4+ll]
    if typ == 0x04:
        base = int.from_bytes(payload, 'big') << 16
    elif typ == 0x00:
        for i in range(0, len(payload), 2):
            b = payload[i:i+2]
            if len(b) < 2: continue
            mem[base + addr16 + (i>>1)] = int.from_bytes(b, 'big')   # BIG-endian word
    elif typ == 0x01:
        break

def W(a): return mem.get(a, 0xFFFF)

print("=== 代码入口 0x3F2000 前 24 个字 (word:hex) ===")
for i in range(24):
    a = 0x3F2000 + i
    print("  %#08x : %04X" % (a, W(a)))

print("\n=== 候选入口 0x3F5598 前 8 个字 ===")
for i in range(8):
    a = 0x3F5598 + i
    print("  %#08x : %04X" % (a, W(a)))

print("\n=== 0x5AD2 起 48 个字 (表格) ===")
for i in range(48):
    a = 0x3F5AD2 + i
    print("  %#08x : %04X" % (a, W(a)))

# 提取所有形如 0x3Fxxxx 的 32 位指针: 低字在前, 高字在后
print("\n=== 0x5AD2 区域 32 位指针 (word[i]=lo, word[i+1]=hi) ===")
for i in range(0, 48, 1):
    lo = W(0x3F5AD2+i); hi = W(0x3F5AD2+i+1)
    ptr = (hi<<16)|lo
    if 0x3F0000 <= ptr <= 0x3F7FFF:
        print("  %#08x : lo=%04X hi=%04X -> %#08x" % (0x3F5AD2+i, lo, hi, ptr))
