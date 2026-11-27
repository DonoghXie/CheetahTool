# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')
from piccolo_flasher import (CheetahLink, build_frame, CMD_READ_STAT,
                             CMD_FLASH, OP_ERASE, SECTOR_MASK)

link = CheetahLink(0, 100, 3, inter_byte_ns=1000000)
link.reset_target()
ok = False
for _ in range(20):
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=16)
    if 0x01 in r and 0x04 in r:
        ok = True
        break
    link.ch.ch_sleep_ms(30)
print("Bootloader 就绪:", ok)

frame = build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK])
print("擦除帧:", ' '.join('%02X' % b for b in frame))
for pad in (2, 4, 8, 16):
    r = link.transact(frame, pad=pad)
    print("pad=%-2d 响应(%2d): %s" % (pad, len(r), ' '.join('%02X' % b for b in r)))
    link.ch.ch_sleep_ms(200)
link.close()
