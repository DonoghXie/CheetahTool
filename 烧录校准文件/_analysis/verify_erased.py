# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


def xf(wire, pad=24, ib=0):
    out = list(wire) + [0] * pad
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    ch.ch_spi_queue_ss(h, 0)
    ch.ch_spi_queue_ss(h, 1)
    for i, b in enumerate(out):
        ch.ch_spi_queue_byte(h, 1, b)
        if ib:
            ch.ch_spi_queue_delay_ns(h, ib)
    ch.ch_spi_queue_ss(h, 0)
    c, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)


def read_words(addr, n):
    xf(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), pad=12)
    r = xf(build_frame(0xE3, [n]), pad=8 + 2 * n)
    # 找 01 FF 头
    for i in range(len(r) - 1):
        if r[i] == 0x01 and r[i + 1] == 0xFF:
            d = r[i + 2:i + 2 + 2 * n]
            if len(d) == 2 * n:
                return d
    return None


for addr, n in [(0x3F2000, 4), (0x3F3FFE, 2), (0x3F4000, 4), (0x3F5AD0, 4), (0x3F5FF6, 2), (0x3F5FFE, 2)]:
    d = read_words(addr, n)
    if d is None:
        print("0x%06X: 无有效响应" % addr)
    else:
        print("0x%06X: %s" % (addr, ' '.join('%04X' % ((d[k] << 8) | d[k + 1]) for k in range(0, len(d), 2))))
ch.ch_close(h)
