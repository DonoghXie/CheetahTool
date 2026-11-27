# -*- coding: utf-8 -*-
import sys
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT, CMD_READ_INFO
h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0); ch.ch_spi_bitrate(h,100)
def xf(wire,pad=12,ib=1000000):
    out=list(wire)+[0]*pad; din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for i,b in enumerate(out):
        ch.ch_spi_queue_byte(h,1,b)
        if ib and i<len(out)-1: ch.ch_spi_queue_delay_ns(h,ib)
    ch.ch_spi_queue_ss(h,0)
    c,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)
def pkt(buf):
    for i in range(len(buf)):
        if buf[i]!=0x01: continue
        if i+2>=len(buf): continue
        ln=buf[i+1]
        if ln>64 or i+2+ln>=len(buf): continue
        d=buf[i+2:i+2+ln]; ck=buf[i+2+ln]
        if ((0x01+ln+sum(d))&0xFF)==ck: return i,d
    return None,None
for cmd,name in [(CMD_READ_INFO,'0xFD 编程模式'),(CMD_READ_STAT,'0x65')]:
    r=xf(build_frame(cmd,[])); i,d=pkt(r)
    print("%-14s raw=%s  包=%s 数据=%s" % (name,' '.join('%02X'%b for b in r),i,' '.join('%02X'%b for b in d) if d else None))
ch.ch_close(h)
