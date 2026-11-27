# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import parse_hex, contiguous_blocks, build_frame, OP_PROG_HEADER, OP_PROG_DATA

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


def rd(addr, n):
    ch.ch_spi_bitrate(h, 100)
    xf(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), 16, 1000000)
    r = xf(build_frame(0xE3, [n]), 48, 1000000)
    for i in range(len(r) - 1):
        if r[i] == 0x01 and r[i + 1] == 0xFF:
            d = r[i + 2:i + 2 + 2 * n]
            if len(d) == 2 * n:
                return ['%04X' % ((d[k] << 8) | d[k + 1]) for k in range(0, len(d), 2)]
    return None


m = parse_hex('Piccolo_TMS320F28023_HUD_LED_Controller.hex')
s, wc, raw = contiguous_blocks(m)[0]
expect = ['%04X' % ((raw[k] << 8) | raw[k + 1]) for k in range(0, 8, 2)]
print("期望前4字:", expect)

hdr = build_frame(0xF6, list(bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')))
dat = build_frame(0xF6, [OP_PROG_DATA] + list(raw[:254]))

configs = [
    (100, 0, 64), (100, 0, 512), (100, 100000, 512),
    (100, 1000000, 512), (400, 0, 512), (400, 100000, 512),
]
for br, ib, pad in configs:
    ch.ch_spi_bitrate(h, br)
    rh = xf(hdr, pad, ib)
    nh = [(k, b) for k, b in enumerate(rh) if b != 0xFF]
    time.sleep(0.05)
    rd_ = xf(dat, pad, ib)
    nd = [(k, b) for k, b in enumerate(rd_) if b != 0xFF]
    time.sleep(0.15)
    back = rd(s, 4)
    print("br=%3d ib=%-7s pad=%3d | 头非FF=%s | 数据非FF=%s | 回读=%s %s" % (
        br, ('%dus' % (ib // 1000)) if ib else '0', pad,
        ' '.join('%d:%02X' % (k, b) for k, b in nh[:5]) or '无',
        ' '.join('%d:%02X' % (k, b) for k, b in nd[:5]) or '无',
        back,
        'OK' if back == expect else 'MISMATCH'))
ch.ch_close(h)
