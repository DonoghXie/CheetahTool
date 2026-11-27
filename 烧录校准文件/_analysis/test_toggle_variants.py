# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_INFO

PAT = [0x18, 0x27, 0x36, 0x45]
h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)

def xfer(out, ib_ns, ss_len):
    din = array('B', [0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h, 1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
        for b in out:
            ch.ch_spi_queue_byte(h,1,b)
            if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
        ch.ch_spi_queue_ss(h,0)
    else:
        for i in range(0,len(out),ss_len):
            ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
            for b in out[i:i+ss_len]:
                ch.ch_spi_queue_byte(h,1,b)
                if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
            ch.ch_spi_queue_ss(h,0)
    cnt,din = ch.ch_spi_batch_shift(h,len(out)); return list(din)

def probe(cmd, pad=10, ib=1000000):
    f = build_frame(cmd, [])
    return xfer(list(f)+[0]*pad, ib, len(f)+pad)

def mode():
    r = probe(0xFD, pad=8)
    return r

print("--- 指纹探测 ---")
print("0x65(32h):", ' '.join('%02X'%b for b in probe(0x65)))
print("0x69(34h):", ' '.join('%02X'%b for b in probe(0x69)))
print("0xE3(71h):", ' '.join('%02X'%b for b in probe(0xE3)))
print("0xFD(7Eh):", ' '.join('%02X'%b for b in mode()))
print()

def try_toggle(cmd, ib_toggle, framing=4):
    f = build_frame(cmd, [0x00,0xFF,0x00,0xFF,0x00])
    ack = xfer(list(f)+[0]*4, ib_toggle, len(f)+4)
    # fast blast
    t0=time.time(); seen=[]
    while (time.time()-t0)*1000 < 250:
        seen += xfer(PAT, 10000, framing)
        if any(seen[i]==0xAA and seen[i+1]==0x55 for i in range(len(seen)-1)):
            break
    ok = any(seen[i]==0xAA and seen[i+1]==0x55 for i in range(len(seen)-1))
    ch.ch_sleep_ms(20)
    m = mode()
    mbyte = m[-3] if len(m)>=9 else None
    print("toggle cmd=0x%02X ib=%s: 帧=%s 响应=%s | AA55=%s | 模式=%s modebyte=%s" % (
        cmd, ib_toggle, ' '.join('%02X'%b for b in f), ' '.join('%02X'%b for b in ack[-8:]), ok,
        ' '.join('%02X'%b for b in m), ('0x%02X'%mbyte if mbyte is not None else '?')))
    return ok

for cmd in (0xF5, 0xF4):
    for ib in (1000000, 10000):
        try_toggle(cmd, ib)
ch.ch_close(h)
