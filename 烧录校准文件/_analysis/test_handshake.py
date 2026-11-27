# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from piccolo_flasher import CheetahLink, build_frame, CMD_READ_STAT, CMD_READ_INFO

link = CheetahLink(0, 100, 3, inter_byte_ns=1000000)
print("已连接, 波特率 %d kHz" % link.bitrate)

for rnd in (1, 2):
    print("\n=== 第 %d 轮握手 ===" % rnd)
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=8)
    print("  CMD 0x65 响应: %s" % ' '.join('%02X' % b for b in r))
    r = link.transact(build_frame(CMD_READ_INFO, []), pad=5)
    print("  CMD 0xFD 响应: %s" % ' '.join('%02X' % b for b in r))
    if rnd == 1:
        print("  ... 等待 3 秒 (官方 log 的间隔) ...")
        time.sleep(3)

link.close()
print("\n关闭")
