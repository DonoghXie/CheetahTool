# -*- coding: utf-8 -*-
"""持续发送 Stay-in-Bootloader 模式, 抢 Bootloader 上电后 10ms 窗口。
用户在此期间反复给目标板断电重上电。抓到 AA55 即停止并确认模式。
"""
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT, CMD_READ_INFO

DURATION_S = 170

# 写入签名 18273645h 的两种字节序
PATTERNS = {
    'P1[18 27 36 45]': [0x18, 0x27, 0x36, 0x45],
    'P2[27 18 45 36]': [0x27, 0x18, 0x45, 0x36],
}
# (framing 名称, SS 每几字节拉一次; None=整段拉低)
FRAMINGS = [('group4', 4), ('group2', 2), ('byte1', 1), ('heldlow', None)]

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)

def log(msg):
    print(msg, flush=True)

def xfer(out, ib_ns, ss_len):
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h, 1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
        for b in out:
            ch.ch_spi_queue_byte(h, 1, b)
            if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
        ch.ch_spi_queue_ss(h, 0)
    else:
        for i in range(0, len(out), ss_len):
            ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
            for b in out[i:i + ss_len]:
                ch.ch_spi_queue_byte(h, 1, b)
                if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
            ch.ch_spi_queue_ss(h, 0)
    cnt, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)

def caught(buf):
    for i in range(len(buf) - 1):
        if buf[i] == 0xAA and buf[i + 1] == 0x55:
            return True
        if buf[i] == 0x55 and buf[i + 1] == 0xAA:
            return True
    return False

def probe(cmd, pad=10, ib=1000000):
    f = build_frame(cmd, [])
    return xfer(list(f) + [0] * pad, ib, len(f) + pad)

seg = 0
t0 = time.time()
whole = []
log("=== 开始抢 Bootloader, 总时长 %d 秒 ===" % DURATION_S)
try:
    while (time.time() - t0) < DURATION_S:
        pat_name, pat = list(PATTERNS.items())[seg % len(PATTERNS)]
        fr_name, fr = FRAMINGS[(seg // len(PATTERNS)) % len(FRAMINGS)]
        seg_t0 = time.time()
        log("SEG %d  pattern=%s  framing=%s  (%.0fs)  请重插板子电源" % (
            seg, pat_name, fr_name, time.time() - t0))
        buf = []
        while (time.time() - seg_t0) < 11.0:
            reps = 16 if fr is None else 1
            chunk = pat * reps
            buf += xfer(chunk, 8000, fr)
            if caught(buf):
                break
        if caught(buf):
            log("")
            log("*** CAUGHT pattern=%s framing=%s at %.1fs ***" % (pat_name, fr_name, time.time() - t0))
            log("MISO 尾: %s" % ' '.join('%02X' % b for b in buf[-24:]))
            ch.ch_sleep_ms(20)
            r = probe(CMD_READ_INFO)
            log("0xFD 编程模式: %s" % ' '.join('%02X' % b for b in r))
            r = probe(CMD_READ_STAT)
            log("0x65 版本:     %s" % ' '.join('%02X' % b for b in r))
            log("=== 已进入 Bootloader, 停止抢窗 ===")
            sys.exit(0)
        seg += 1
    log("=== 超时, 未捕获 AA55 ===")
    ch.ch_close(h)
    sys.exit(2)
except SystemExit:
    try: ch.ch_close(h)
    except Exception: pass
    raise
