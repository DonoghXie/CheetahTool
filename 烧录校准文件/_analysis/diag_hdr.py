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
def show(n,r): print("%-12s %s"%(n,' '.join('%02X'%b for b in r)))
for cmd,n in [(0x65,'0x65 ver'),(0xFD,'0xFD mode'),(0x67,'0x67 status'),(0x67,'0x67 status2')]:
    show(n, xf(build_frame(cmd,[]),20,1000000))
HDR=build_frame(0xF6,[0x01,0x00,0x20,0x3F,0x00,0xD1,0x3A,0x00,0x00])
print("头帧:", ' '.join('%02X'%b for b in HDR))
r=xf(list(HDR),512,1000000)
nonff=[(k,b) for k,b in enumerate(r) if b!=0xFF]
print("头@1ms/pad512: 非FF=%s"%(' '.join('%d:%02X'%(k,b) for k,b in nonff[:20]) or '无'))
show("头@1ms head", r[:30])
ch.ch_close(h)
