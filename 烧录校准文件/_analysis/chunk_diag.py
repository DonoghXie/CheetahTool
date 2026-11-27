# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0,'.')
from array import array
import cheetah_py as ch
from piccolo_flasher import parse_hex, contiguous_blocks, build_frame, OP_PROG_HEADER, OP_PROG_DATA
h=ch.ch_open(0); ch.ch_spi_configure(h,1,1,ch.CH_SPI_BITORDER_MSB,0); ch.ch_spi_bitrate(h,100)
def xf(wire,pad=512,ib=1000000):
    out=list(wire)+[0]*pad; din=array('B',[0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h,1)
    ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
    for i,b in enumerate(out):
        ch.ch_spi_queue_byte(h,1,b)
        if ib and i<len(out)-1: ch.ch_spi_queue_delay_ns(h,ib)
    ch.ch_spi_queue_ss(h,0)
    c,din=ch.ch_spi_batch_shift(h,len(out)); return list(din)
def rd(addr,n):
    xf(build_frame(0xE2,list(addr.to_bytes(4,'little'))),pad=16)
    r=xf(build_frame(0xE3,[n]),pad=48)
    for i in range(len(r)-1):
        if r[i]==0x01 and r[i+1]==0xFF:
            d=r[i+2:i+2+2*n]
            if len(d)==2*n: return ['%04X'%((d[k]<<8)|d[k+1]) for k in range(0,len(d),2)]
    return None
m=parse_hex('Piccolo_TMS320F28023_HUD_LED_Controller.hex'); s,wc,raw=contiguous_blocks(m)[0]
print("块0 0x%06X %d字 前8字节 %s"%(s,wc,' '.join('%02X'%b for b in raw[:8])))
print("当前 0x3F2000:", rd(0x3F2000,4))
# 重发头复位指针
hdr=bytes([OP_PROG_HEADER])+s.to_bytes(4,'little')+wc.to_bytes(4,'little')
r=xf(list(build_frame(0xF6,list(hdr))))
print("头 ACK 非FF位置:", [ (k,b) for k,b in enumerate(r) if b!=0xFF ][:6])
time.sleep(0.05)
# 发一个 chunk
r=xf(list(build_frame(0xF6,[OP_PROG_DATA]+list(raw[:254]))))
nz=[(k,b) for k,b in enumerate(r) if b!=0xFF]
print("数据帧 非FF: %s"%(' '.join('%d:%02X'%(k,b) for k,b in nz[:12])))
print("   尾部: %s"%(' '.join('%02X'%b for b in r[max(0,len(r)-12):])))
time.sleep(0.2)
print("写后 0x3F2000:", rd(0x3F2000,4))
ch.ch_close(h)
