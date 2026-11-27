# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)

def read65(n=8):
    frame = build_frame(CMD_READ_STAT, [])
    out = list(frame) + [0]*n
    din = array('B', [0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for b in out:
        ch.ch_spi_queue_byte(h,1,b); ch.ch_spi_queue_delay_ns(h,1000000)
    ch.ch_spi_queue_ss(h,0)
    cnt,din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)

print("电源 ON 状态:", ch.ch_target_power(h, ch.CH_TARGET_POWER_QUERY))
print("--- 断电前 0x65 ---")
for _ in range(3):
    print("  ", ' '.join('%02X'%b for b in read65()))
print("--- 断电 (OFF), 等 300ms ---")
ch.ch_target_power(h, ch.CH_TARGET_POWER_OFF)
ch.ch_sleep_ms(300)
for _ in range(3):
    print("  ", ' '.join('%02X'%b for b in read65()))
print("--- 上电 (ON), 等 300ms ---")
ch.ch_target_power(h, ch.CH_TARGET_POWER_ON)
ch.ch_sleep_ms(300)
for _ in range(3):
    print("  ", ' '.join('%02X'%b for b in read65()))
print("电源查询:", ch.ch_target_power(h, ch.CH_TARGET_POWER_QUERY))
ch.ch_close(h)
