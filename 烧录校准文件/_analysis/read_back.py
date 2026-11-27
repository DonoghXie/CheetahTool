# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


def xf(wire, pad=12, ib=1000000):
    out = list(wire) + [0] * pad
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


def show(name, r):
    print("%-12s raw=%s" % (name, ' '.join('%02X' % b for b in r)))


show("0x65", xf(build_frame(0x65, [])))
show("0xFD", xf(build_frame(0xFD, [])))

addr = 0x3F2000
r = xf(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), pad=12)
show("0xE2 设址", r)
r = xf(build_frame(0xE3, [0x08]), pad=32, ib=1000000)
show("0xE3 读8字", r)

# 找 [01][FF] 响应头并解析
for i in range(len(r) - 1):
    if r[i] == 0x01 and r[i + 1] == 0xFF:
        ln = 0xFF
        end = i + 2 + ln
        if end < len(r):
            data = r[i + 2:end]
            ck = r[end]
            ok = ((0x01 + ln + sum(data)) & 0xFF) == ck
            print("找到数据包 idx=%d cksum_ok=%s" % (i, ok))
            print("前 32 字节: %s" % ' '.join('%02X' % b for b in data[:32]))
            print("按大端字: %s" % ' '.join('%04X' % ((data[k] << 8) | data[k + 1]) for k in range(0, 32, 2)))
            print("按小端字: %s" % ' '.join('%04X' % ((data[k + 1] << 8) | data[k]) for k in range(0, 32, 2)))
        break
ch.ch_close(h)
