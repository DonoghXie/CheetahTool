# -*- coding: utf-8 -*-
"""重新进入 bootloader, 然后以多组时序试擦除, 找出能拿到 ACK 的参数。"""
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_INFO, CMD_FLASH, OP_ERASE, SECTOR_MASK

TOGGLE = build_frame(0xF5, [0x00, 0x00, 0xFF, 0x00, 0xFF])
PAT = [0x45, 0x36, 0x27, 0x18]

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


def xfer(wire, pad=8, ib=1000000, ss_len=None, pad_byte=0xFF):
    out = list(wire) + [pad_byte] * pad
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
        for i, b in enumerate(out):
            ch.ch_spi_queue_byte(h, 1, b)
            if ib and i < len(out) - 1:
                ch.ch_spi_queue_delay_ns(h, ib)
        ch.ch_spi_queue_ss(h, 0)
    else:
        for k in range(0, len(out), ss_len):
            ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
            for i, b in enumerate(out[k:k + ss_len]):
                ch.ch_spi_queue_byte(h, 1, b)
                if ib:
                    ch.ch_spi_queue_delay_ns(h, ib)
            ch.ch_spi_queue_ss(h, 0)
    c, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)


def pkt(buf):
    for i in range(len(buf)):
        if buf[i] != 0x01:
            continue
        if i + 2 >= len(buf):
            continue
        ln = buf[i + 1]
        if ln > 64 or i + 2 + ln >= len(buf):
            continue
        d = buf[i + 2:i + 2 + ln]
        ck = buf[i + 2 + ln]
        if ((0x01 + ln + sum(d)) & 0xFF) == ck:
            return i, d
    return None, None


def first_nonff(buf):
    for b in buf:
        if b != 0xFF:
            return b
    return 0xFF


def read_mode():
    r = xfer(build_frame(CMD_READ_INFO, []), pad=12, ib=1000000)
    i, d = pkt(r)
    return r, (d[0] if d else None)


# 0) 进 bootloader
r, mode = read_mode()
print("初始 0xFD: %s 模式=%s" % (' '.join('%02X' % b for b in r), mode))
if mode != 0x01:
    print("发送 toggle...")
    r = xfer(list(TOGGLE), pad=12, ib=1000000)
    i, d = pkt(r)
    print("  toggle 响应: %s -> %s" % (' '.join('%02X' % b for b in r),
                                        'ACK' if d == [0x78, 0x56, 0x34, 0x12] else 'no'))
    if d == [0x78, 0x56, 0x34, 0x12]:
        chunk = (PAT * 256)
        t0 = time.time()
        while time.time() - t0 < 2.5:
            xfer(chunk, pad=0, ib=0, ss_len=4)
    for _ in range(20):
        r, mode = read_mode()
        if mode == 0x01:
            break
        time.sleep(0.05)
    print("  抢发后 0xFD: %s 模式=%s" % (' '.join('%02X' % b for b in r), mode))

if mode != 0x01:
    print("!! 未能进入 bootloader, 中止")
    ch.ch_close(h)
    sys.exit(3)
print(">>> 已在 bootloader, 开始试擦除\n")

ERASE = build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK])
variants = [
    ("ib=0   pad=8", 0, 8),
    ("ib=100us pad=8", 100000, 8),
    ("ib=1ms pad=8", 1000000, 8),
    ("ib=0   pad=64", 0, 64),
    ("ib=1ms pad=512", 1000000, 512),
]
ok = False
for name, ib, pad in variants:
    r = xfer(list(ERASE), pad=pad, ib=ib)
    st = first_nonff(r)
    nz = [(k, b) for k, b in enumerate(r) if b != 0xFF]
    print("%-16s 首个非FF=0x%02X  非FF位置=%s" % (
        name, st, ' '.join('%d:%02X' % (k, b) for k, b in nz[:12]) or '无'))
    if st == 0x01:
        print("  >>> 擦除 ACK 成功 (%s)" % name)
        ok = True
        break
    time.sleep(0.1)

print()
# 擦除后读状态
r = xfer(build_frame(0x67, []), pad=12, ib=1000000)
i, d = pkt(r)
print("0x67 状态: %s -> %s" % (' '.join('%02X' % b for b in r),
                               ' '.join('%02X' % b for b in d) if d else None))
r, mode = read_mode()
print("0xFD 模式: %s -> 模式=%s" % (' '.join('%02X' % b for b in r), mode))
ch.ch_close(h)
sys.exit(0 if ok else 4)
