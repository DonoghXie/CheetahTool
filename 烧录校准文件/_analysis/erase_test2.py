# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, OP_ERASE, SECTOR_MASK, CMD_FLASH

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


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
    xf(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), 16, 1000000)
    r = xf(build_frame(0xE3, [n]), 64, 1000000)
    for i in range(len(r) - 1):
        if r[i] == 0x01 and r[i + 1] == 0xFF:
            d = r[i + 2:i + 2 + 2 * n]
            if len(d) == 2 * n:
                return bytes(d).hex()
    return None


def stat():
    r = xf(build_frame(0x67, []), 32, 1000000)
    return ' '.join('%02X' % b for b in r if b != 0xFF)


print("擦前 0x3F2000:", rd(0x3F2000, 2))
for name, ib, pad in [("ib=0 pad=8", 0, 8), ("ib=0 pad=2", 0, 2), ("ib=0 pad=4", 0, 4),
                      ("ib=100us pad=8", 100000, 8), ("ib=1ms pad=8", 1000000, 8)]:
    xf(build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK]), pad, ib)
    time.sleep(0.5)
    v = rd(0x3F2000, 2)
    print("%-16s -> 0x3F2000=%s  stat=%s" % (name, v, stat()))
    if v == 'ffff':
        break
ch.ch_close(h)
