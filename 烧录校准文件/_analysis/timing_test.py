# -*- coding: utf-8 -*-
import sys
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
def rd(addr,n,ib,pad):
    xf(build_frame(0xE2,list(addr.to_bytes(4,'little'))),12,ib)
    r=xf(build_frame(0xE3,[n]),pad,ib)
    return r
for ib,name in [(0,'ib=0'),(1000000,'ib=1ms')]:
    r=xf(build_frame(0x65,[]),16,ib)
    print("%-6s 0x65: %s"%(name,' '.join('%02X'%b for b in r[:14])))
    r=rd(0x3F2000,4,ib,40)
    print("%-6s 读0x3F2000: %s"%(name,' '.join('%02X'%b for b in r[:24])))
ch.ch_close(h)
