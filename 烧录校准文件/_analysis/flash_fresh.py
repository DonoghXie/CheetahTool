# -*- coding: utf-8 -*-
"""等上电 -> 擦除(多种时序) -> 编程 -> 校验 -> 切回应用。

应用已损坏, bootloader 上电会自动 STAY。用户在上电后运行即可。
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


def read_words(L, addr, n, tries=5):
    for t in range(tries):
        L.xfer(build_frame(0xE2, list(addr.to_bytes(4, 'little'))), 16, IB_RD)
        r = L.xfer(build_frame(0xE3, [n]), 64 + 2 * n, IB_RD)
        for i in range(len(r) - 1):
            if r[i] == 0x01 and r[i + 1] == 0xFF:
                d = r[i + 2:i + 2 + 2 * n]
                if len(d) == 2 * n:
                    return bytes(d)
        time.sleep(0.1)
    return None


def wr(L, wire, pad=PAD_WR, ib=IB_WR):
    r = L.xfer(wire, pad, ib)
    return any(b == 0x01 for b in r[len(wire) - 1:])


def wait_device(L, timeout=180):
    t0 = time.time()
    print("等待目标板响应 (请现在拔插电源)...", flush=True)
    while time.time() - t0 < timeout:
        r = L.xfer(build_frame(0x65, []), 24, IB_RD)
        i, d = find_packet(r)
        if d is not None:
            print("设备响应 0x65: %s  模式=%s" % (
                ' '.join('%02X' % b for b in d), get_mode(L)), flush=True)
            return True
        time.sleep(0.3)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hex', nargs='?', default='Piccolo_TMS320F28023_HUD_LED_Controller.hex')
    a = ap.parse_args()
    mem = parse_hex(a.hex)
    blocks = contiguous_blocks(mem)
    total = sum(len(b[2]) for b in blocks)
    L = Link()
    try:
        if not wait_device(L):
            print("超时, 设备无响应"); return 2
        if get_mode(L) != 1:
            print("当前不是 bootloader 模式"); return 2

        # 擦除: 多种时序, 以回读全 FF 为准
        erase_cfgs = [(2, 0), (8, 0), (8, 100000), (8, 1000000), (64, 1000000), (256, 0)]
        erased = False
        for pad, ib in erase_cfgs:
            print("擦除尝试 pad=%d ib=%d ..." % (pad, ib), flush=True)
            L.xfer(build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK]), pad, ib)
            time.sleep(1.2)
            v = read_words(L, 0x3F2000, 2)
            print("   0x3F2000 ->", v.hex() if v else None, flush=True)
            if v == b'\xff\xff\xff\xff':
                erased = True
                break
        if not erased:
            print("!! 擦除无法确认"); return 3

        # 编程
        t0 = time.time()
        done = 0
        for bi, (s, wc, raw) in enumerate(blocks):
            okb = False
            for attempt in range(3):
                hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')
                if not wr(L, build_frame(CMD_FLASH, list(hdr))):
                    print("块%d 头无ACK" % (bi + 1)); time.sleep(0.2); continue
                ok = True
                for off in range(0, len(raw), 254):
                    chunk = raw[off:off + 254]
                    if not wr(L, build_frame(CMD_FLASH, [OP_PROG_DATA] + list(chunk))):
                        print("  偏移 %d 无ACK" % off); ok = False; break
                    done += len(chunk)
                if ok:
                    okb = True
                    print("块%d 0x%06X 完成 (累计 %d/%d, %.1fs)" % (
                        bi + 1, s, done, total, time.time() - t0), flush=True)
                    break
            if not okb:
                print("!! 块%d 失败" % (bi + 1)); return 4

        # 校验
        time.sleep(0.3)
        r = L.xfer(build_frame(0xF7, [0x03]), PAD_WR, IB_WR)
        i, d = find_packet(r)
        print("验证 0xF7/03 数据:", ' '.join('%02X' % b for b in d) if d else None, flush=True)
        vok = d is not None and d[0] == 0x01

        for addr in (0x3F2000, 0x3F3000, 0x3F5FF6, 0x3F5FFE):
            w = read_words(L, addr, 2)
            print("  抽查 0x%06X = %s (期望 %04X)" % (
                addr, w.hex() if w else None, mem.get(addr, 0xFFFF)))

        if not vok:
            print("!! 校验未通过, 不切回应用"); return 5

        r = L.xfer(build_frame(0xF5, [0x01, 0x00, 0xFF, 0x00, 0xFF]), PAD_WR, IB_WR)
        print("切回应用:", ' '.join('%02X' % b for b in r[:16]), flush=True)
        time.sleep(0.6)
        print("切回后模式:", get_mode(L), flush=True)
        print("=== 烧录完成 ===")
        return 0
    finally:
        L.close()


if __name__ == '__main__':
    sys.exit(main())
