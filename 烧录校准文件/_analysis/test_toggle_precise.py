# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_INFO

h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0x0); ch.ch_spi_bitrate(h,100)

def xfer(out, ib_ns, ss_len):
    din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
        for b in out:
            ch.ch_spi_queue_byte(h,1,b)
            if ib_ns: ch.ch_spi_queue_delay_ns(h,ib_ns)
        ch.ch_spi_queue_ss(h,0)
    else:
        for i in range(0,len(out),ss_len):
            ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
            for b in out[i:i+ss_len]:
                ch.ch_spi_queue_byte(h,1,b)
                if ib_ns: ch.ch_spi_queue_delay_ns(h,ib_ns)
            ch.ch_spi_queue_ss(h,0)
    cnt,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)

def first_status(resp, frame_len):
    # 帧后第一个非 FF 字节
    for b in resp[frame_len:]:
        if b != 0xFF:
            return b
    return 0xFF

variants = [
    ("F5 sw00 sig(FF,00,FF,00)", 0xF5, [0x00,0xFF,0x00,0xFF,0x00]),
    ("F5 sw00 sig(00,FF,00,FF)", 0xF5, [0x00,0x00,0xFF,0x00,0xFF]),
    ("F4 sw00 sig(FF,00,FF,00)", 0xF4, [0x00,0xFF,0x00,0xFF,0x00]),
    ("F5 sw01 sig(FF,00,FF,00)", 0xF5, [0x01,0xFF,0x00,0xFF,0x00]),
]
print("参考 0xFD:", ' '.join('%02X'%b for b in xfer(list(build_frame(CMD_READ_INFO,[]))+[0]*8,1000000,99)))
print()
for name,cmd,data in variants:
    f = build_frame(cmd, data)
    pad = 12
    r = xfer(list(f)+[0]*pad, 1000000, len(f)+pad)
    st = first_status(r, len(f))
    print("%-28s 帧=%s" % (name, ' '.join('%02X'%b for b in f)))
    print("   响应=%s  首个非FF(帧后)=0x%02X" % (' '.join('%02X'%b for b in r), st))
    ch.ch_sleep_ms(50)
ch.ch_close(h)
