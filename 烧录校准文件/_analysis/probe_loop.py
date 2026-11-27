# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame
h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0); ch.ch_spi_bitrate(h,100)
def xf(wire,pad=16,ib=1000000):
    out=list(wire)+[0]*pad; din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for i,b in enumerate(out):
        ch.ch_spi_queue_byte(h,1,b)
        if ib and i<len(out)-1: ch.ch_spi_queue_delay_ns(h,ib)
    ch.ch_spi_queue_ss(h,0)
    c,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)
for k in range(10):
    r=xf(build_frame(0x65,[]))
    nonff=[b for b in r if b!=0xFF]
    print("try%2d 0x65: %s  nonFF=%s"%(k+1,' '.join('%02X'%b for b in r[:14]),''.join('%02X'%b for b in nonff[:8]) or '无'))
    time.sleep(0.7)
ch.ch_close(h)
