# -*- coding: utf-8 -*-
"""Piccolo 烧录 v2: ib=1ms + pad=512, 状态清除, 块级重试(重发头保证位置安全)。

用法:
  python flash_v2.py --test        只写第一个块的前 1 个 chunk 并回读
  python flash_v2.py               全量烧录(不擦除, 假定已擦)
  python flash_v2.py --erase       先擦除再烧
"""
import sys, time, argparse
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import (parse_hex, contiguous_blocks, build_frame,
                             CMD_FLASH, OP_ERASE, OP_PROG_HEADER, OP_PROG_DATA,
                             SECTOR_MASK)

CMD_TOGGLE = 0xF5
CMD_VERIFY = 0xF7
OP_VERIFY = 0x03
IB = 1000000
PAD = 512


class Link:
    def __init__(self, bitrate=100):
        self.h = ch.ch_open(0)
        if self.h <= 0:
            raise RuntimeError("open cheetah failed %d" % self.h)
        ch.ch_spi_configure(self.h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
        ch.ch_spi_bitrate(self.h, bitrate)

    def xfer(self, wire, pad=PAD, ib=IB):
        out = list(wire) + [0] * pad
        din = array('B', [0] * len(out))
        ch.ch_spi_queue_clear(self.h)
        ch.ch_spi_queue_oe(self.h, 1)
        ch.ch_spi_queue_ss(self.h, 0)
        ch.ch_spi_queue_ss(self.h, 1)
        for i, b in enumerate(out):
            ch.ch_spi_queue_byte(self.h, 1, b)
            if ib and i < len(out) - 1:
                ch.ch_spi_queue_delay_ns(self.h, ib)
        ch.ch_spi_queue_ss(self.h, 0)
        c, din = ch.ch_spi_batch_shift(self.h, len(out))
        return list(din)

    def close(self):
        ch.ch_close(self.h)


def first_nonff(buf):
    for b in buf:
        if b != 0xFF:
            return b
    return 0xFF


def find_packet(buf):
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
            return i, d
    return None, None


def clear_status(L):
    for _ in range(2):
        L.xfer(build_frame(0x67, []), pad=32)


def get_mode(L):
    r = L.xfer(build_frame(0xFD, []), pad=32)
    i, d = find_packet(r)
    return d[0] if d else None


def read_words(L, addr, n):
    L.xfer(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), pad=16)
    r = L.xfer(build_frame(0xE3, [n]), pad=48)
    for i in range(len(r) - 1):
        if r[i] == 0x01 and r[i + 1] == 0xFF:
            d = r[i + 2:i + 2 + 2 * n]
            if len(d) == 2 * n:
                return ['%04X' % ((d[k] << 8) | d[k + 1]) for k in range(0, len(d), 2)]
    return None


def send_ack(L, data, pad=PAD, tries=3):
    for t in range(tries):
        clear_status(L)
        r = L.xfer(build_frame(CMD_FLASH, data), pad=pad)
        if first_nonff(r) == 0x01:
            return True
        print("    重试 %d: 非FF=%s" % (t + 1, ' '.join('%02X' % b for b in r if b != 0xFF)[:40]))
        time.sleep(0.2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hex', nargs='?', default='Piccolo_TMS320F28023_HUD_LED_Controller.hex')
    ap.add_argument('--test', action='store_true')
    ap.add_argument('--erase', action='store_true')
    a = ap.parse_args()

    mem = parse_hex(a.hex)
    blocks = contiguous_blocks(mem)
    L = Link()
    try:
        print("模式:", get_mode(L))
        clear_status(L)

        if a.erase:
            print("擦除扇区 B+C ...")
            if not send_ack(L, [OP_ERASE, SECTOR_MASK]):
                print("擦除失败"); return 2
            print("擦除 ACK, 回读 0x3F2000:", read_words(L, 0x3F2000, 4))

        if a.test:
            s, wc, raw = blocks[0]
            hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')
            print("头 0x%06X ..." % s)
            if not send_ack(L, list(hdr)):
                print("头失败"); return 3
            chunk = raw[:254]
            print("写 1 个 chunk (%d 字节) ..." % len(chunk))
            if not send_ack(L, [OP_PROG_DATA] + list(chunk)):
                print("写失败"); return 4
            time.sleep(0.1)
            print("回读 0x%06X:" % s, read_words(L, s, 8))
            return 0

        # 全量
        for bi, (s, wc, raw) in enumerate(blocks):
            for attempt in range(3):
                hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')
                print("块 %d 0x%06X (%d 字) 尝试 %d" % (bi + 1, s, wc, attempt + 1))
                if not send_ack(L, list(hdr)):
                    print("  头失败, 重试整块"); continue
                ok = True
                for off in range(0, len(raw), 254):
                    chunk = raw[off:off + 254]
                    if not send_ack(L, [OP_PROG_DATA] + list(chunk)):
                        print("  偏移 %d 写失败" % off); ok = False; break
                    if (off // 254) % 20 == 0:
                        print("    %d/%d" % (off + len(chunk), len(raw)))
                if ok:
                    print("  块完成")
                    break
            else:
                print("块 %d 失败" % bi)
                return 5

        r = L.xfer(build_frame(CMD_VERIFY, [OP_VERIFY]), pad=PAD)
        i, d = find_packet(r)
        print("校验: status=%s data=%s" % (
            '0x%02X' % first_nonff(r), ' '.join('%02X' % b for b in d) if d else None))
        r = L.xfer(build_frame(CMD_TOGGLE, [0x01, 0x00, 0xFF, 0x00, 0xFF]), pad=PAD)
        print("切回应用:", ' '.join('%02X' % b for b in r[:20]))
        time.sleep(0.2)
        print("模式:", get_mode(L))
        return 0
    finally:
        L.close()


if __name__ == '__main__':
    sys.exit(main())
