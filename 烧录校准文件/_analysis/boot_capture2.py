# -*- coding: utf-8 -*-
"""上电抢窗: 连续发送 Stay-in-Bootloader 4 字节模式 (18273645h, 小端 45 36 27 18),
抢 Piccolo bootloader 上电后 10ms 窗口。检测到应答 55 AA 55 AA 即停止并确认模式。

用法:
    python boot_capture2.py [--be] [--framing group4|held|group2|byte1] [--secs 180]
"""
import sys, time, argparse
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT, CMD_READ_INFO

PAT_LE = [0x45, 0x36, 0x27, 0x18]   # 18273645h 小端
PAT_BE = [0x18, 0x27, 0x36, 0x45]   # 18273645h 大端 (备选)

FR_MAP = {'group4': 4, 'held': None, 'group2': 2, 'byte1': 1}


def open_spi(bitrate_khz=100):
    h = ch.ch_open(0)
    if h <= 0:
        raise RuntimeError("无法打开 Cheetah (错误码 %d)" % h)
    ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
    ch.ch_spi_bitrate(h, bitrate_khz)
    return h


def xfer(h, out, ss_len, ib_ns=0):
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h, 0)
        ch.ch_spi_queue_ss(h, 1)
        for b in out:
            ch.ch_spi_queue_byte(h, 1, b)
            if ib_ns:
                ch.ch_spi_queue_delay_ns(h, ib_ns)
        ch.ch_spi_queue_ss(h, 0)
    else:
        for i in range(0, len(out), ss_len):
            ch.ch_spi_queue_ss(h, 0)
            ch.ch_spi_queue_ss(h, 1)
            for b in out[i:i + ss_len]:
                ch.ch_spi_queue_byte(h, 1, b)
                if ib_ns:
                    ch.ch_spi_queue_delay_ns(h, ib_ns)
            ch.ch_spi_queue_ss(h, 0)
    cnt, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)


def find_pat(buf):
    """找 4 字节应答模式 (55AA55AA 或 AA55AA55), 返回索引或 None。"""
    for i in range(len(buf) - 3):
        if buf[i] == 0x55 and buf[i + 1] == 0xAA and buf[i + 2] == 0x55 and buf[i + 3] == 0xAA:
            return i
        if buf[i] == 0xAA and buf[i + 1] == 0x55 and buf[i + 2] == 0xAA and buf[i + 3] == 0x55:
            return i
    return None


def probe(h, cmd, pad=12):
    f = build_frame(cmd, [])
    return xfer(h, list(f) + [0] * pad, len(f) + pad, ib_ns=1000000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--be', action='store_true', help='用大端字节序')
    ap.add_argument('--framing', default='group4', choices=list(FR_MAP))
    ap.add_argument('--secs', type=float, default=180)
    ap.add_argument('--bitrate', type=int, default=100)
    a = ap.parse_args()

    pat = PAT_BE if a.be else PAT_LE
    ss_len = FR_MAP[a.framing]
    h = open_spi(a.bitrate)

    print("== 抢窗: pattern=%s framing=%s bitrate=%dkHz 时长=%.0fs ==" % (
        ' '.join('%02X' % b for b in pat), a.framing, a.bitrate, a.secs), flush=True)
    print("上电前 0x65: %s" % ' '.join('%02X' % b for b in probe(h, CMD_READ_STAT)), flush=True)

    # 一次批量发送 2048 字节 (512 组模式)
    group_bytes = len(pat) if ss_len is None else ss_len
    reps_per_chunk = 2048 // max(1, len(pat) if ss_len is None else ss_len)
    chunk = pat * (reps_per_chunk if ss_len is None else max(1, ss_len // len(pat)) * reps_per_chunk)
    # 简化: 生成 2048 字节的 pat 重复
    chunk = (pat * ((2048 // len(pat)) + 1))[:2048]

    t0 = time.time()
    last_msg = 0
    total = 0
    print("\n>>> 请现在拔掉目标板电源再插上 (每 20s 提示一次) <<<\n", flush=True)
    while time.time() - t0 < a.secs:
        buf = xfer(h, chunk, ss_len)
        total += len(chunk)
        idx = find_pat(buf)
        if idx is not None:
            el = time.time() - t0
            print("\n*** 捕捉到应答模式 at %.2fs (index %d) ***" % (el, idx), flush=True)
            print("MISO 上下文: %s" % ' '.join('%02X' % b for b in buf[max(0, idx - 8):idx + 12]), flush=True)
            ch.ch_sleep_ms(20)
            print("0xFD: %s" % ' '.join('%02X' % b for b in probe(h, CMD_READ_INFO)), flush=True)
            print("0x65: %s" % ' '.join('%02X' % b for b in probe(h, CMD_READ_STAT)), flush=True)
            with open('_analysis/BOOT_CAUGHT.txt', 'w') as f:
                f.write("caught %.2fs\n" % el)
            ch.ch_close(h)
            print("=== 已进入 Bootloader (STAY) ===", flush=True)
            sys.exit(0)
        el = time.time() - t0
        if el - last_msg >= 5:
            last_msg = el
            st = probe(h, CMD_READ_STAT, pad=8)
            alive = '有响应' if any(b != 0xFF for b in st) else '全FF(未上电/无响应)'
            print("[%5.1fs] 已发 %d 字节  0x65: %-24s %s" % (
                el, total, ' '.join('%02X' % b for b in st), alive), flush=True)

    print("== 超时, 未捕获 ==", flush=True)
    ch.ch_close(h)
    sys.exit(2)


if __name__ == '__main__':
    main()
