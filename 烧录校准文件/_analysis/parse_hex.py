import sys

HEX = r"D:/桌面文件路径/3_工作/CheetahTool/烧录校准文件/Piccolo_TMS320F28023_HUD_LED_Controller.hex"

mem = {}          # word address (0x3Fxxxx) -> 16-bit value
records = []      # (type, addr, bytes)

for line in open(HEX):
    line = line.strip()
    if not line or line[0] != ':':
        continue
    data = bytes.fromhex(line[1:])
    ll = data[0]
    addr16 = (data[1] << 8) | data[2]
    typ = data[3]
    payload = data[4:4+ll]
    cksum = data[4+ll]
    records.append((typ, addr16, payload))

base = 0
for typ, addr16, payload in records:
    if typ == 0x04:
        base = int.from_bytes(payload, 'big') << 16
    elif typ == 0x00:
        # byte address -> word address. C2000 word = 2 bytes little-endian
        for i in range(0, len(payload), 2):
            b = payload[i:i+2]
            if len(b) < 2:
                continue
            waddr = base + addr16 + (i >> 1)  # each word = 2 bytes
            val = int.from_bytes(b, 'little')
            mem[waddr] = val
    elif typ == 0x01:
        break

print("=== 总字数:", len(mem), "=== 地址范围: %#06x - %#06x" % (min(mem), max(mem)))

# contiguous blocks
addrs = sorted(mem)
blocks = []
start = prev = addrs[0]
for a in addrs[1:]:
    if a != prev + 1:
        blocks.append((start, prev))
        start = a
    prev = a
blocks.append((start, prev))

print("\n=== 连续数据块 (word address) ===")
for s, e in blocks:
    print("  %#06x - %#06x   %d words (%d bytes)" % (s, e, e-s+1, (e-s+1)*2))

# entry point region
print("\n=== 0x3F5FF0 - 0x3F5FFF 尾部 (word:value) ===")
for a in range(0x3F5FF0, 0x3F6000):
    v = mem.get(a, 0xFFFF)
    print("  %#06x : %04X" % (a, v))

