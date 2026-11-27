# -*- coding: utf-8 -*-
"""Piccolo 最终烧录: 擦除->校验擦除->分块编程->校验->切回应用。
时序: 读 100kHz/ib=1ms; 擦 100kHz/ib=0; 编程 100kHz/ib=100us。
"""
import sys, time, argparse
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import (parse_hex, contiguous_blocks, build_frame,
                             CMD_FLASH, OP_ERASE, OP_PROG_HEADER, OP_PROG_DATA,
                             SECTOR_MASK)

IB_RD = 1000000
IB_WR = 100000
PAD_WR = 512
PAD_RD = 300


class Link:
    def __init__(self):
        self.h = ch.ch_open(0)
        if self.h <= 0:
            raise RuntimeError("open failed %d" % self.h)
        ch.ch_spi_configure(self.h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
        ch.ch_spi_bitrate(self.h, 100)

    def xfer(self, wire, pad, ib):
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


def get_mode(L):
    for _ in range(3):
        r = L.xfer(build_frame(0xFD, []), 32, IB_RD)
        i, d = find_packet(r)
        if d is not None:
            return d[0]
        time.sleep(0.05)
    return None


def clear_status(L):
    for _ in range(2):
        L.xfer(build_frame(0x67, []), 32, IB_RD)


def read_words(L, addr, n, tries=4):
    for t in range(tries):
        L.xfer(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), 16, IB_RD)
        r = L.xfer(build_frame(0xE3, [n]), PAD_RD, IB_RD)
        for i in range(len(r) - 1):
            if r[i] == 0x01 and r[i + 1] == 0xFF:
                d = r[i + 2:i + 2 + 2 * n]
                if len(d) == 2 * n and 0xFF not in d[:2 * n][:0]:
                    return bytes(d)
        time.sleep(0.05)
    return None


def wr(L, wire, pad=PAD_WR, ib=IB_WR):
    r = L.xfer(wire, pad, ib)
    return r, any(b == 0x01 for b in r[len(wire) - 1:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hex', nargs='?', default='Piccolo_TMS320F28023_HUD_LED_Controller.hex')
    ap.add_argument('--skip-erase', action='store_true')
    a = ap.parse_args()

    mem = parse_hex(a.hex)
    blocks = contiguous_blocks(mem)
    total = sum(len(b[2]) for b in blocks)
    L = Link()
    try:
        mode = get_mode(L)
        print("当前模式:", mode)
        if mode != 1:
            print("!! 不在 bootloader, 中止"); return 2
        clear_status(L)

        # 1) 擦除 + 校验
        if not a.skip_erase:
            erased_ok = False
            for attempt in range(3):
                print("擦除尝试 %d ..." % (attempt + 1))
                L.xfer(build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK]), 256, 0)
                time.sleep(0.4)
                w0 = read_words(L, 0x3F2000, 4)
                w1 = read_words(L, 0x3F5FF6, 2)
                print("  回读 0x3F2000=%s 0x3F5FF6=%s" % (
                    w0.hex() if w0 else None, w1.hex() if w1 else None))
                if w0 == b'\xff' * 8 and w1 == b'\xff' * 4:
                    erased_ok = True
                    break
            if not erased_ok:
                print("!! 擦除未确认"); return 3
            print("擦除已确认 (全 FF)")
        clear_status(L)

        # 2) 编程
        t0 = time.time()
        done = 0
        for bi, (s, wc, raw) in enumerate(blocks):
            ok_block = False
            for attempt in range(3):
                hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')
                clear_status(L)
                _, ack = wr(L, build_frame(CMD_FLASH, list(hdr)))
                if not ack:
                    print("块%d 头无ACK (尝试%d)" % (bi + 1, attempt + 1))
                    time.sleep(0.2); continue
                print("块%d 0x%06X 头ACK, 写 %d 字节" % (bi + 1, s, len(raw)))
                ok = True
                for off in range(0, len(raw), 254):
                    chunk = raw[off:off + 254]
                    _, ack = wr(L, build_frame(CMD_FLASH, [OP_PROG_DATA] + list(chunk)))
                    if not ack:
                        print("  偏移 %d 无ACK, 重启该块" % off)
                        ok = False; break
                    done += len(chunk)
                if ok:
                    ok_block = True
                    print("  块%d 完成 (累计 %d/%d, %.1fs)" % (bi + 1, done, total, time.time() - t0))
                    break
            if not ok_block:
                print("!! 块%d 失败" % (bi + 1)); return 4
        print("编程完成 %.1fs" % (time.time() - t0))

        # 3) 校验命令
        time.sleep(0.3)
        clear_status(L)
        r = L.xfer(build_frame(0xF7, [0x03]), PAD_WR, IB_WR)
        i, d = find_packet(r)
        print("验证 0xF7/03: status=%s data=%s" % (
            '0x%02X' % (next((b for b in r if b != 0xFF), 0xFF)),
            ' '.join('%02X' % b for b in d) if d else None))
        vok = d is not None and d[0] == 0x01

        # 4) 抽查若干地址
        for addr in (0x3F2000, 0x3F3000, 0x3F5AD0, 0x3F5FF6, 0x3F5FFE):
            w = read_words(L, addr, 2)
            exp = mem.get(addr, 0xFFFF)
            print("  抽查 0x%06X = %s (期望 %04X)" % (
                addr, w.hex() if w else None, exp))

        if not vok:
            print("!! 校验未通过, 不切回应用")
            return 5

        # 5) 切回应用
        r = L.xfer(build_frame(0xF5, [0x01, 0x00, 0xFF, 0x00, 0xFF]), PAD_WR, IB_WR)
        print("切回应用响应:", ' '.join('%02X' % b for b in r[:20]))
        time.sleep(0.5)
        print("切回后模式:", get_mode(L))
        print("\n=== 烧录完成 ===")
        return 0
    finally:
        L.close()


if __name__ == '__main__':
    sys.exit(main())
