# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


def xf(wire, pad=12, ib=1000000, pad_byte=0xFF):
    out = list(wire) + [pad_byte] * pad
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    ch.ch_spi_queue_ss(h, 0)
    ch.ch_spi_queue_ss(h, 1)
    for i, b in enumerate(out):
        ch.ch_spi_queue_byte(h, 1, b)
        if ib and i < len(out) - 1:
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


def show(name, r):
    i, d = pkt(r)
    print("%-16s raw=%s" % (name, ' '.join('%02X' % b for b in r)))
    print("%-16s 包idx=%s data=%s" % ('', i, ' '.join('%02X' % b for b in d) if d else None))


# 1) bootloader 软件状态 33h -> 0x67
show("0x67 状态", xf(build_frame(0x67, [])))
show("0xFD 模式", xf(build_frame(0xFD, [])))

# 2) 重发擦除, 400 字节长窗口, dummy=0xFF
print("\n-- 重发擦除 (pad=400, dummy=FF) --")
r = xf(build_frame(0xF6, [0x00, 0x06]), pad=400, pad_byte=0xFF)
print("raw: %s" % ' '.join('%02X' % b for b in r))
i, d = pkt(r)
print("包idx=%s data=%s" % (i, ' '.join('%02X' % b for b in d) if d else None))
# 找所有非 FF 位置
nz = [(k, b) for k, b in enumerate(r) if b != 0xFF]
print("非FF字节: %s" % (' '.join('%d:%02X' % (k, b) for k, b in nz[:40]) if nz else '无'))

time.sleep(0.2)
show("擦后 0x67", xf(build_frame(0x67, [])))
show("擦后 0xFD", xf(build_frame(0xFD, [])))
ch.ch_close(h)
