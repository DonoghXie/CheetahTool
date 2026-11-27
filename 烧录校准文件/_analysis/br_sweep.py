# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)


def xf(wire, pad, ib):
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
        if ((0x01 + ln + sum(d)) & 0xFF) == buf[i + 2 + ln]:
            return d
    return None


for br in (25, 50, 100, 200, 400):
    ch.ch_spi_bitrate(h, br)
    ok = 0
    vals = []
    for _ in range(6):
        r = xf(build_frame(0x65, []), 24, 1000000)
        d = pkt(r)
        if d is not None:
            ok += 1
            vals.append(''.join('%02X' % b for b in d))
        time.sleep(0.05)
    print("br=%3dkHz 成功 %d/6  值=%s" % (br, ok, set(vals) if vals else '无'))
ch.ch_close(h)
