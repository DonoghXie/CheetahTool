# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
import cheetah_py as ch
from piccolo_flasher import CheetahLink, build_frame, CMD_READ_STAT, CMD_READ_INFO

h = ch.ch_open(0)
# 断电复位
print("断电复位...")
ch.ch_target_power(h, ch.CH_TARGET_POWER_OFF)
time.sleep(0.3)
ch.ch_target_power(h, ch.CH_TARGET_POWER_ON)
ch.ch_close(h)
print("已重新上电, 等待 Bootloader 启动...")
time.sleep(0.15)

link = CheetahLink(0, 100, 3, inter_byte_ns=1000000)
for i in range(3):
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=8)
    print("复位后 0x65 #%d: %s" % (i+1, ' '.join('%02X' % b for b in r)))
    time.sleep(0.05)
r = link.transact(build_frame(CMD_READ_INFO, []), pad=5)
print("复位后 0xFD: %s" % ' '.join('%02X' % b for b in r))
link.close()
