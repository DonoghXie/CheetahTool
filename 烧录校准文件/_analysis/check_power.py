# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, '.')
import cheetah_py as ch

devs = ch.ch_find_devices(8)
print("发现设备数:", devs[0])
if devs[0] > 0:
    print("端口列表:", [hex(d) for d in devs[1]])

h = ch.ch_open(0)
print("打开句柄:", h)
if h > 0:
    # 查询目标供电状态
    st = ch.ch_target_power(h, ch.CH_TARGET_POWER_QUERY)
    print("目标供电状态 (0=关,1=开):", st)
    # 查询版本
    (ret, ver) = ch.ch_version(h)
    print("固件版本: %d.%02d  硬件版本: %d.%02d" %
          ((ver.firmware>>8)&0xff, ver.firmware&0xff,
           (ver.hardware>>8)&0xff, ver.hardware&0xff))
    ch.ch_close(h)
