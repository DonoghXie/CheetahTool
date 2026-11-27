# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_INFO

PATTERN = [0x18, 0x27, 0x36, 0x45]
h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)  # mode3
ch.ch_spi_bitrate(h, 100)

def pwr_cycle(off_ms=250):
    ch.ch_target_power(h, ch.CH_TARGET_POWER_OFF)
    ch.ch_sleep_ms(off_ms)
    ch.ch_target_power(h, ch.CH_TARGET_POWER_ON)

def one_group(ss_per_group, ib_ns=10000):
    out = PATTERN
    din = array('B', [0]*len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    if ss_per_group:
        ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
    for b in out:
        ch.ch_spi_queue_byte(h, 1, b)
        if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
    if ss_per_group:
        ch.ch_spi_queue_ss(h, 0)
    cnt, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)

def try_mode(ss_per_group, label, duration_ms=40):
    pwr_cycle()
    t0 = time.time()
    seen = []
    it = 0
    while (time.time() - t0) * 1000 < duration_ms:
        r = one_group(ss_per_group)
        it += 1
        seen += r
        if 0xAA in r and 0x55 in r:
            print("  [%s] 第 %d 次迭代抓到 AA55: %s" % (label, it, ' '.join('%02X'%b for b in r)))
            break
    has = any(seen[i]==0xAA and seen[i+1]==0x55 for i in range(len(seen)-1))
    print("  [%s] 迭代 %d, 累计MISO=%s, AA55=%s" % (label, it, ' '.join('%02X'%b for b in seen[-16:]), has))
    # 之后读编程模式
    ch.ch_sleep_ms(20)
    frame = build_frame(CMD_READ_INFO, [])
    out = list(frame) + [0]*8
    din = array('B', [0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for b in out:
        ch.ch_spi_queue_byte(h,1,b); ch.ch_spi_queue_delay_ns(h,1000000)
    ch.ch_spi_queue_ss(h,0)
    cnt,din = ch.ch_spi_batch_shift(h, len(out))
    print("  [%s] 0xFD 编程模式响应: %s" % (label, ' '.join('%02X'%b for b in din)))
    return has

print("=== A: SS 每 4 字节一组 ===")
try_mode(True, "per-group")
print()
print("=== B: SS 整段拉低 ===")
try_mode(False, "held-low")
ch.ch_close(h)
