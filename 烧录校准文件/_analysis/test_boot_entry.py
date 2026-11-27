# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, '.')
from piccolo_flasher import CheetahLink, build_frame, CMD_READ_STAT

link = CheetahLink(0, 100, 3, inter_byte_ns=1000000)
link.reset_target()
print("已复位, 轮询 Bootloader...")
ok = False
for attempt in range(20):
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=16)
    if 0x01 in r and 0x04 in r:
        ok = True
        print("第 %d 次: Bootloader 就绪 -> %s" % (attempt+1, ' '.join('%02X' % b for b in r)))
        break
    link.ch.ch_sleep_ms(30)
if not ok:
    print("20 次轮询均未就绪")
link.close()
