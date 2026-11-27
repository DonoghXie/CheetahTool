# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT, CMD_READ_INFO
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
print("0xFD:", ' '.join('%02X'%b for b in xfer(list(build_frame(CMD_READ_INFO,[]))+[0]*8,1000000,99)))
print("0x65:", ' '.join('%02X'%b for b in xfer(list(build_frame(CMD_READ_STAT,[]))+[0]*8,1000000,99)))
T = build_frame(0xF5, [0x00,0x00,0xFF,0x00,0xFF])
print("toggle 帧:", ' '.join('%02X'%b for b in T))
for i in range(4):
    r = xfer(list(T)+[0]*12, 1000000, len(T)+12)
    print("  #%d 原始: %s" % (i+1, ' '.join('%02X'%b for b in r)))
    time.sleep(0.1)
print("事后 0xFD:", ' '.join('%02X'%b for b in xfer(list(build_frame(CMD_READ_INFO,[]))+[0]*8,1000000,99)))
ch.ch_close(h)
