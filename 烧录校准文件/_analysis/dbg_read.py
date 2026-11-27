# -*- coding: utf-8 -*-
import sys
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame
h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0); ch.ch_spi_bitrate(h,100)
def xf(wire,pad=32,ib=0):
    out=list(wire)+[0]*pad; din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for b in out:
        ch.ch_spi_queue_byte(h,1,b)
        if ib: ch.ch_spi_queue_delay_ns(h,ib)
    ch.ch_spi_queue_ss(h,0)
    c,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)
print("0x65 :", ' '.join('%02X'%b for b in xf(build_frame(0x65,[]),pad=16)))
print("0xFD :", ' '.join('%02X'%b for b in xf(build_frame(0xFD,[]),pad=16)))
for addr in (0x3F2000,0x3F5FF6):
    r1=xf(build_frame(0xE2,list(addr.to_bytes(4,'little'))),pad=12)
    print("set 0x%06X:"%addr, ' '.join('%02X'%b for b in r1))
    r2=xf(build_frame(0xE3,[4]),pad=40)
    print("read      :", ' '.join('%02X'%b for b in r2))
ch.ch_close(h)
