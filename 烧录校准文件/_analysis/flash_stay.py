# -*- coding: utf-8 -*-
"""在已进入 STAY bootloader 的前提下烧录 Piccolo 固件。

前提: 先运行 boot_capture2.py 抓到 55 AA 55 AA (STAY=true)。
本脚本: 确认模式 -> 擦除扇区B+C -> 逐块 起始地址/长度 + 编程 -> 校验 -> 切回主应用。

状态解析修正: 响应包为 [响应字节][长度][数据...][校验和],
成功后第一个非 0xFF 字节 == 0x01 (不能用最后一个非 FF)。
"""
import sys, time, argparse
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import (parse_hex, contiguous_blocks, build_frame,
                             CMD_READ_STAT, CMD_READ_INFO, CMD_FLASH,
                             OP_ERASE, OP_PROG_HEADER, OP_PROG_DATA,
                             SECTOR_MASK, CHUNK_SIZE)

CMD_TOGGLE = 0xF5            # 7Ah
CMD_VERIFY = 0xF7            # 7Bh 读
OP_VERIFY = 0x03
SIG_APP_TO_BL = [0x00, 0x00, 0xFF, 0x00, 0xFF]  # 切到引导: 00h + FF00FF00h(LE)
SIG_BL_TO_APP = [0x01, 0x00, 0xFF, 0x00, 0xFF]  # 切到应用: 01h + FF00FF00h(LE)


class Link:
    def __init__(self, bitrate_khz=100, inter_byte_ns=1000000):
        self.h = ch.ch_open(0)
        if self.h <= 0:
            raise RuntimeError("无法打开 Cheetah (%d)" % self.h)
        ch.ch_spi_configure(self.h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
        ch.ch_spi_bitrate(self.h, bitrate_khz)
        self.ib = inter_byte_ns

    def xfer(self, wire, pad=8):
        out = list(wire) + [0] * pad
        din = array('B', [0] * len(out))
        ch.ch_spi_queue_clear(self.h)
        ch.ch_spi_queue_oe(self.h, 1)
        ch.ch_spi_queue_ss(self.h, 0)
        ch.ch_spi_queue_ss(self.h, 1)
        for i, b in enumerate(out):
            ch.ch_spi_queue_byte(self.h, 1, b)
            if self.ib and i < len(out) - 1:
                ch.ch_spi_queue_delay_ns(self.h, self.ib)
        ch.ch_spi_queue_ss(self.h, 0)
        cnt, din = ch.ch_spi_batch_shift(self.h, len(out))
        return list(din)

    def close(self):
        ch.ch_close(self.h)


def first_status(buf):
    """响应包第一个非 0xFF 字节 = 响应/状态字节。"""
    for b in buf:
        if b != 0xFF:
            return b
    return 0xFF


def read_packet(buf):
    """解析 [01][len][data..][cksum], 返回 (status, data, ok_cksum)。"""
    i = next((k for k, b in enumerate(buf) if b != 0xFF), None)
    if i is None:
        return 0xFF, [], False
    st = buf[i]
    while i + 1 < len(buf) and buf[i + 1] == 0xFF:
        i += 1
    if i + 2 >= len(buf):
        return st, [], False
    ln = buf[i + 1]
    if ln > 128 or i + 2 + ln >= len(buf):
        return st, [], False
    data = buf[i + 2:i + 2 + ln]
    ck = buf[i + 2 + ln]
    ok = ((st + ln + sum(data)) & 0xFF) == ck
    return st, data, ok


def cmd(link, c, data, pad=10):
    return link.xfer(build_frame(c, data), pad=pad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hex', nargs='?', default='Piccolo_TMS320F28023_HUD_LED_Controller.hex')
    ap.add_argument('--inter-byte-ms', type=float, default=1.0)
    ap.add_argument('--erase-only', action='store_true')
    a = ap.parse_args()

    mem = parse_hex(a.hex)
    blocks = contiguous_blocks(mem)
    print("hex: %d 字, %d 块" % (len(mem), len(blocks)))
    for s, c, raw in blocks:
        print("   0x%06X  %d 字 (%d 字节)" % (s, c, len(raw)))

    link = Link(inter_byte_ns=int(a.inter_byte_ms * 1e6))
    try:
        # 0) 确认处于 bootloader
        r = cmd(link, CMD_READ_INFO, [])
        print("0xFD 编程模式: %s" % ' '.join('%02X' % b for b in r))
        st, data, ok = read_packet(r)
        mode = data[0] if data else None
        if st != 0x01 or mode != 0x01:
            raise RuntimeError("未处于 bootloader (status=0x%02X mode=%s) 请先抢窗" %
                               (st, mode))
        print("  已在 Bootloader 模式 (mode=1), 开始烧录")

        # 1) 擦除扇区 B+C
        r = cmd(link, CMD_FLASH, [OP_ERASE, SECTOR_MASK], pad=96)
        st = first_status(r)
        print("擦除 -> 状态 0x%02X  (%s)" % (st, ' '.join('%02X' % b for b in r)))
        if st != 0x01:
            raise RuntimeError("擦除失败")
        if a.erase_only:
            print("仅擦除模式, 结束")
            return 0

        # 2) 逐块编程
        total = sum(len(b[2]) for b in blocks)
        done = 0
        t0 = time.time()
        for s, wc, raw in blocks:
            hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + wc.to_bytes(4, 'little')
            r = cmd(link, CMD_FLASH, list(hdr), pad=32)
            st = first_status(r)
            if st != 0x01:
                raise RuntimeError("起始地址 0x%06X 失败 (0x%02X) %s" % (s, st, r))
            print("块 0x%06X 起始 ACK (%d 字)" % (s, wc))
            for off in range(0, len(raw), CHUNK_SIZE):
                chunk = raw[off:off + CHUNK_SIZE]
                r = cmd(link, CMD_FLASH, [OP_PROG_DATA] + list(chunk), pad=48)
                st = first_status(r)
                if st != 0x01:
                    raise RuntimeError("写 0x%06X+%d 失败 (0x%02X) %s" %
                                       (s, off, st, ' '.join('%02X' % b for b in r)))
                done += len(chunk)
                if done % 2048 < CHUNK_SIZE or done == total:
                    el = time.time() - t0
                    print("  已写 %d/%d 字节 (%.0fs)" % (done, total, el))
        print("编程完成: %d 字节, 用时 %.1fs" % (done, time.time() - t0))

        # 3) 校验
        r = cmd(link, CMD_VERIFY, [OP_VERIFY], pad=192)
        st, data, ok = read_packet(r)
        print("校验 0xF7/03 -> status=0x%02X data=%s cksum_ok=%s" % (
            st, ' '.join('%02X' % b for b in data), ok))
        if st != 0x01 or not data or data[0] != 0x01:
            print("!! 校验未通过 (继续切回应用, 但请复查)")

        # 4) 切回主应用
        r = cmd(link, CMD_TOGGLE, SIG_BL_TO_APP, pad=32)
        st, data, ok = read_packet(r)
        print("切回应用 0xF5/01 -> status=0x%02X sig=%s" % (st, ' '.join('%02X' % b for b in data)))
        time.sleep(0.2)
        r = cmd(link, CMD_READ_STAT, [], pad=10)
        print("切回后 0x65: %s" % ' '.join('%02X' % b for b in r))
        print("\n烧录完成")
        return 0
    finally:
        link.close()


if __name__ == '__main__':
    sys.exit(main() or 0)
