# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame
h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0); ch.ch_spi_bitrate(h,100)
def xf(wire,pad,ib):
    out=list(wire)+[0]*pad; din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for i,b in enumerate(out):
        ch.ch_spi_queue_byte(h,1,b)
        if ib and i<len(out)-1: ch.ch_spi_queue_delay_ns(h,ib)
    ch.ch_spi_queue_ss(h,0)
    c,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)
HDR=build_frame(0xF6,[0x01,0x00,0x20,0x3F,0x00,0xD1,0x3A,0x00,0x00])
for ib,name in [(0,'ib=0'),(100000,'ib=100us'),(1000000,'ib=1ms')]:
    r=xf(list(HDR),64,ib)
    nonff=[(k,b) for k,b in enumerate(r) if b!=0xFF]
    print("%-9s 头: %s"%(name,' '.join('%02X'%b for b in r[:20])))
    print("          非FF: %s"%(' '.join('%d:%02X'%(k,b) for k,b in nonff[:10]) or '无'))
    time.sleep(0.2)
ch.ch_close(h)
