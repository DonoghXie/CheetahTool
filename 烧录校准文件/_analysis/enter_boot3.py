# -*- coding: utf-8 -*-
"""切换主应用 -> Bootloader 并立即连发 Stay 模式 (DLPU057 §2.5.2 + §2.8)。

修正点:
  - 应答解析不再跳过帧内字节 (Cheetah MISO 有 ±1 字节流水线偏移)
  - 用 [01][len][data][cksum] 整包校验定位应答
  - toggle ACK 后 IMMEDIATELY 连发 4 字节 Stay 模式, 覆盖 bootloader 10ms 窗口
"""
import sys, time
sys.path.insert(0, '.')
from array import array
import cheetah_py as ch
from piccolo_flasher import build_frame, CMD_READ_STAT, CMD_READ_INFO

TOGGLE = build_frame(0xF5, [0x00, 0x00, 0xFF, 0x00, 0xFF])   # 切到引导 (app 侧)
PAT_LE = [0x45, 0x36, 0x27, 0x18]   # 18273645h 小端
PAT_BE = [0x18, 0x27, 0x36, 0x45]   # 备选大端

h = ch.ch_open(0)
if h <= 0:
    print("无法打开 Cheetah: %d" % h)
    sys.exit(9)
ch.ch_spi_configure(h, 1, 1, ch.CH_SPI_BITORDER_MSB, 0x0)
ch.ch_spi_bitrate(h, 100)


def xfer(out, ib_ns, ss_len):
    din = array('B', [0] * len(out))
    ch.ch_spi_queue_clear(h)
    ch.ch_spi_queue_oe(h, 1)
    if ss_len is None:
        ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
        for b in out:
            ch.ch_spi_queue_byte(h, 1, b)
            if ib_ns:
                ch.ch_spi_queue_delay_ns(h, ib_ns)
        ch.ch_spi_queue_ss(h, 0)
    else:
        for i in range(0, len(out), ss_len):
            ch.ch_spi_queue_ss(h, 0); ch.ch_spi_queue_ss(h, 1)
            for b in out[i:i + ss_len]:
                ch.ch_spi_queue_byte(h, 1, b)
                if ib_ns:
                    ch.ch_spi_queue_delay_ns(h, ib_ns)
            ch.ch_spi_queue_ss(h, 0)
    cnt, din = ch.ch_spi_batch_shift(h, len(out))
    return list(din)


def find_packet(buf):
    """在响应流里找 [01][len][data][cksum] 合法包。"""
    for i in range(len(buf)):
        if buf[i] != 0x01:
            continue
        if i + 2 >= len(buf):
            continue
        ln = buf[i + 1]
        if ln > 64 or i + 2 + ln >= len(buf):
            continue
        data = buf[i + 2:i + 2 + ln]
        ck = buf[i + 2 + ln]
        if ((0x01 + ln + sum(data)) & 0xFF) == ck:
            return i, data
    return None, None


def first_nonff(buf):
    for b in buf:
        if b != 0xFF:
            return b
    return 0xFF


def read_mode():
    f = build_frame(CMD_READ_INFO, [])
    r = xfer(list(f) + [0] * 12, 1000000, len(f) + 12)
    i, data = find_packet(r)
    return r, (data[0] if data else None)


def caught(buf):
    for i in range(len(buf) - 3):
        if buf[i] == 0x55 and buf[i+1] == 0xAA and buf[i+2] == 0x55 and buf[i+3] == 0xAA:
            return i
        if buf[i] == 0xAA and buf[i+1] == 0x55 and buf[i+2] == 0xAA and buf[i+3] == 0x55:
            return i
    return None


# 0) 先看当前模式, 也许已经在 bootloader
r, mode = read_mode()
print("初始 0xFD: %s  模式=%s" % (' '.join('%02X' % b for b in r), mode))
if mode == 0x01:
    print(">>> 已经在 Bootloader (STAY), 无需切换")
    ch.ch_close(h)
    sys.exit(0)


def try_once(pat, ss_len, label):
    # 1) 发送 toggle, 读 ACK
    r = xfer(list(TOGGLE) + [0] * 12, 1000000, len(TOGGLE) + 12)
    i, data = find_packet(r)
    ok = (i is not None and data == [0x78, 0x56, 0x34, 0x12])
    print("  toggle(%s) 响应=%s -> %s" % (
        label, ' '.join('%02X' % b for b in r), 'ACK(应用)' if ok else '无有效ACK'))
    if not ok:
        return False

    # 2) ACK 后立刻连发 Stay 模式 (bootloader 复位后 10ms 窗口)
    chunk = (pat * (1024 // len(pat)))[:1024]
    t0 = time.time()
    tail = []
    n = 0
    while time.time() - t0 < 3.0:
        buf = xfer(chunk, 0, ss_len)
        n += 1
        idx = caught(buf)
        if idx is not None:
            print("  *** 捕捉 55AA55AA! (%.0fms, 第%d块, idx=%d) ***" % (
                (time.time() - t0) * 1000, n, idx))
            ch.ch_sleep_ms(30)
            r2, m2 = read_mode()
            print("  事后 0xFD: %s 模式=%s" % (' '.join('%02X' % b for b in r2), m2))
            if m2 == 0x01:
                print(">>> 成功进入 Bootloader (STAY)")
                return True
        tail = (tail + buf)[-8:]
    print("  3s 内未捕获 (最后 MISO: %s)" % ' '.join('%02X' % b for b in tail))
    return False


for attempt in range(3):
    print("== 第 %d 轮 ==" % (attempt + 1))
    if try_once(PAT_LE, 4, 'LE/g4'):
        ch.ch_close(h)
        sys.exit(0)
    time.sleep(0.3)

print(">>> 未能进入 Bootloader")
ch.ch_close(h)
sys.exit(3)
