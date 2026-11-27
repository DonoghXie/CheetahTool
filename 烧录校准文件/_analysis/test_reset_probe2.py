# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from piccolo_flasher import CheetahLink, build_frame, CMD_READ_STAT, CMD_READ_INFO

link = CheetahLink(0, 100, 3, inter_byte_ns=1000000)
link.reset_target()
print("已复位, 探测 Bootloader...")
for i in range(3):
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=8)
    print("  0x65 #%d: %s" % (i+1, ' '.join('%02X' % b for b in r)))
    time.sleep(0.05)
r = link.transact(build_frame(CMD_READ_INFO, []), pad=5)
print("  0xFD:     %s" % ' '.join('%02X' % b for b in r))
link.close()
