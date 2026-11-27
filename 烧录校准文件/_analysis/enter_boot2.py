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

def first_status(resp, flen):
    for b in resp[flen:]:
        if b!=0xFF: return b
    return 0xFF

def mode_byte(resp):
    # 期望 ... 01 01 00 02 ...
    for i in range(len(resp)-2):
        if resp[i]==0x01 and resp[i+1]==0x01:
            return resp[i+2]
    return None

TOGGLE = build_frame(0xF5, [0x00,0x00,0xFF,0x00,0xFF])   # 小端签名
PAT_LE = [0x45,0x36,0x27,0x18]
PAT_BE = [0x18,0x27,0x36,0x45]

def caught(buf):
    for i in range(len(buf)-1):
        if buf[i]==0x55 and buf[i+1]==0xAA: return True
        if buf[i]==0xAA and buf[i+1]==0x55: return True
    return False

def read_mode():
    r = xfer(list(build_frame(CMD_READ_INFO,[]))+[0]*8, 1000000, 99)
    return r

def try_enter(pat, framing, name):
    r = xfer(list(TOGGLE)+[0]*4, 1000000, len(TOGGLE)+4)
    st = first_status(r, len(TOGGLE))
    if st != 0x01:
        print("  toggle 状态=0x%02X (非ACK) 跳过" % st); return False
    # 立即抢发
    t0=time.time(); buf=[]
    while (time.time()-t0)*1000 < 300:
        reps = 16 if framing is None else 1
        buf += xfer(pat*reps, 5000, framing)
        if caught(buf):
            break
    ok = caught(buf)
    if ok:
        ch.ch_sleep_ms(15)
        m = read_mode()
        mb = mode_byte(m)
        print("  [%s/%s] AA55 抓到! 0xFD=%s 模式字节=%s" % (
            name, ('held' if framing is None else framing), ' '.join('%02X'%b for b in m),
            ('0x%02X'%mb if mb is not None else '?')))
        return mb == 0x01
    return False

attempts = [(PAT_LE,4,'LE'),(PAT_LE,2,'LE'),(PAT_LE,1,'LE'),(PAT_LE,None,'LE'),
            (PAT_BE,4,'BE'),(PAT_BE,2,'BE')]
done=False
for k in range(2):
    for pat,fr,name in attempts:
        print("尝试 framing=%s pattern=%s" % (('held' if fr is None else fr), name))
        if try_enter(pat,fr,name):
            print(">>> 成功进入 Bootloader (STAY)")
            done=True; break
    if done: break
ch.ch_close(h)
sys.exit(0 if done else 3)
