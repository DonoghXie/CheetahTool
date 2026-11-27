# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_INFO, _status

TOGGLE = build_frame(0xF5, [0x00, 0xFF, 0x00, 0xFF, 0x00])  # to bootloader
PAT = [0x18, 0x27, 0x36, 0x45]

h = ch.ch_open(0)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)

def xfer(out, ib_ns, ss_frame_len):
    """按 ss_frame_len 分组拉 SS 发送 out, 返回 MISO。ss_frame_len=None 表示整段拉低。"""
    din = array('B', [0]*len(out))
    ch.ch_spi_queue_clear(h); ch.ch_spi_queue_oe(h, 1)
    if ss_frame_len is None:
        ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
        for b in out:
            ch.ch_spi_queue_byte(h,1,b)
            if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
        ch.ch_spi_queue_ss(h,0)
    else:
        for i in range(0, len(out), ss_frame_len):
            grp = out[i:i+ss_frame_len]
            ch.ch_spi_queue_ss(h,0); ch.ch_spi_queue_ss(h,1)
            for b in grp:
                ch.ch_spi_queue_byte(h,1,b)
                if ib_ns: ch.ch_spi_queue_delay_ns(h, ib_ns)
            ch.ch_spi_queue_ss(h,0)
    cnt, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)

def read_mode():
    r = xfer(list(build_frame(CMD_READ_INFO, [])) + [0]*8, 1000000, len(build_frame(CMD_READ_INFO, []))+8)
    return r

def blast_stay(framing, duration_ms=200, ib_ns=10000):
    t0 = time.time(); seen=[]
    while (time.time()-t0)*1000 < duration_ms:
        din = xfer(PAT, ib_ns, framing)
        seen += din
        for i in range(len(seen)-1):
            if seen[i]==0xAA and seen[i+1]==0x55:
                return True, seen
        seg = din
        if 0xAA in seg:
            pass
    return any(seen[i]==0xAA and seen[i+1]==0x55 for i in range(len(seen)-1)), seen

for framing,label in [(4,'group4'), (1,'byte1'), (None,'heldlow'), (2,'group2')]:
    print("=== 尝试 framing=%s ===" % label)
    r = read_mode(); print("  切换前 0xFD:", ' '.join('%02X'%b for b in r))
    # 发 toggle (最小字节间延时)
    tr = xfer(list(TOGGLE)+[0]*6, 10000, len(TOGGLE)+6)
    print("  toggle 帧:", ' '.join('%02X'%b for b in TOGGLE), " 响应:", ' '.join('%02X'%b for b in tr))
    ok, seen = blast_stay(framing, 200)
    print("  stay 捕获 AA55AA55:", ok, " MISO尾:", ' '.join('%02X'%b for b in seen[-12:]))
    ch.ch_sleep_ms(30)
    r = read_mode(); print("  切换后 0xFD:", ' '.join('%02X'%b for b in r), " 状态:", hex(_status(r)))
    if r and 0x01 in r and len(r)>=9 and r[-3]==0x01:
        print("  >>> 模式字节=01, 已进入 Bootloader")
        break
    print()
ch.ch_close(h)
