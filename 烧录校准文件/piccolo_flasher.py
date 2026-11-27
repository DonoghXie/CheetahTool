#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Piccolo TMS320F28023 HUD LED Controller 烧录器
================================================
通过 Total Phase Cheetah SPI Host Adapter 给 DLP3030-Q1 HUD 的 Piccolo MCU
烧录 .hex 固件。协议完全还原自官方烧录 log + DLPU057 (ZHCU951A)。

依赖: 与本脚本同目录的 cheetah_py.py + cheetah.dll (来自 Cheetah SDK)。

用法:
    python piccolo_flasher.py <hex文件> [--port 0] [--bitrate 1000] [--mode 0]
                              [--dry-run]

    --dry-run  只生成 SPI 帧序列不连接硬件, 用于核对协议。

协议要点 (逐字节验证过官方 log):
    SPI 帧: [0xA5][CMD][LEN][数据...][CKSUM]
    CKSUM  = (CMD + LEN + sum(数据)) MOD 0x100        (不含起始字符 0xA5)
    转义  : 数据/校验和中的 0x5A -> 5A 5A ; 0xA5 -> 5A 00
    LEN    = 未转义数据字节数
    命令码:
        0x65  握手读(查询引导程序)
        0xFD  握手读(查询引导程序)
        0xF6  Flash 写, 数据首字节为子操作码:
                0x00 = 擦除       (数据 = [00][扇区掩码])
                0x01 = 程序头     (数据 = [01][起始地址 4B LE][字数 4B LE])
                0x02 = 程序数据   (数据 = [02][原始字节])
    每帧响应末尾一个状态字节, 0x01 = ACK 成功。
"""

import sys
import argparse
from array import array

# ======================================================================
# 常量
# ======================================================================
START_CHAR   = 0xA5
ESCAPE_CHAR  = 0x5A

CMD_READ_STAT = 0x65   # 握手读
CMD_READ_INFO = 0xFD   # 握手读
CMD_FLASH     = 0xF6   # Flash 写

OP_ERASE       = 0x00
OP_PROG_HEADER = 0x01
OP_PROG_DATA   = 0x02

SECTOR_MASK    = 0x06  # 扇区 B + C (0x3F2000-0x3F5FFF)
STATUS_ACK     = 0x01

CHUNK_SIZE     = 254   # 每帧程序数据最大字节数(不含操作码, LEN 上限 255)


# ======================================================================
# Intel HEX 解析
# ======================================================================
def parse_hex(path):
    """解析 Intel HEX, 返回 {字地址: 16位字} (C2000 大端字节序)。

    地址为 16 位字地址, 范围 0x3F0000-0x3F7FFF。每字 = 2 字节, MSB 在前。
    """
    mem = {}
    base = 0
    with open(path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line[0] != ':':
                continue
            d = bytes.fromhex(line[1:])
            ll = d[0]
            addr16 = (d[1] << 8) | d[2]
            typ = d[3]
            payload = d[4:4 + ll]
            if typ == 0x04:                       # 扩展线性地址
                base = int.from_bytes(payload, 'big') << 16
            elif typ == 0x00:                     # 数据记录
                for i in range(0, len(payload), 2):
                    if i + 1 < len(payload):
                        mem[base + addr16 + (i >> 1)] = \
                            int.from_bytes(payload[i:i + 2], 'big')
            elif typ == 0x01:                     # EOF
                break
    if not mem:
        raise ValueError("hex 文件中没有有效数据")
    return mem


def contiguous_blocks(mem):
    """把地址连续的字典拆成若干连续块 [(起始地址, 字数, 原始字节)]。"""
    addrs = sorted(mem)
    blocks = []
    s = e = addrs[0]
    for a in addrs[1:]:
        if a == e + 1:
            e = a
        else:
            blocks.append((s, e))
            s = e = a
    blocks.append((s, e))

    result = []
    for s, e in blocks:
        raw = b''.join(mem[a].to_bytes(2, 'big') for a in range(s, e + 1))
        result.append((s, e - s + 1, raw))
    return result


# ======================================================================
# SPI 帧构建 (转义 + 校验和)
# ======================================================================
def _escape(byte):
    if byte == 0x5A:
        return [0x5A, 0x5A]
    if byte == 0xA5:
        return [0x5A, 0x00]
    return [byte]


def build_frame(cmd, data):
    """构建一条 SPI 帧的线上字节(已转义)。

    data 为未转义字节列表。起始字符 0xA5 不转义。
    """
    length = len(data)
    cksum = (cmd + length + sum(data)) & 0xFF
    wire = [START_CHAR, cmd, length]
    for b in data:
        wire += _escape(b)
    wire += _escape(cksum)
    return wire


# ======================================================================
# Cheetah SPI 收发
# ======================================================================
class CheetahLink:
    def __init__(self, port, bitrate_khz, mode, inter_byte_ns=1000000):
        import cheetah_py as ch
        self.ch = ch
        self.inter_byte_ns = inter_byte_ns
        self.handle = ch.ch_open(port)
        if self.handle <= 0:
            raise RuntimeError("无法打开 Cheetah 端口 %d (错误码 %d)" %
                               (port, self.handle))
        # SPI 模式: polarity=(mode>>1), phase=(mode&1), MSB 先, SS 低有效(0x0)
        ch.ch_spi_configure(self.handle, (mode >> 1), (mode & 1),
                            ch.CH_SPI_BITORDER_MSB, 0x0)
        actual = ch.ch_spi_bitrate(self.handle, bitrate_khz)
        if actual < 0:
            ch.ch_close(self.handle)
            raise RuntimeError("设置 SPI 波特率失败 (错误码 %d)" % actual)
        self.bitrate = actual

    def transact(self, wire, pad=2):
        """发送一帧 (wire 字节) + pad 个 0x00 填充, 返回收到的字节列表。

        字节间插入 inter_byte_ns 纳秒延时 (Piccolo 从机状态机需逐字节处理)。
        响应有 ±1 字节的流水线偏移, 调用方应加大 pad 并在响应流里搜模式,
        不要硬对齐字节位置。
        """
        ch = self.ch
        out = list(wire) + [0] * pad
        data_in = array('B', [0] * len(out))
        ch.ch_spi_queue_clear(self.handle)
        ch.ch_spi_queue_oe(self.handle, 1)
        ch.ch_spi_queue_ss(self.handle, 0)   # 先释放, 复位从机状态
        ch.ch_spi_queue_ss(self.handle, 1)   # 拉低片选(SS0, 低有效)
        for i, b in enumerate(out):
            ch.ch_spi_queue_byte(self.handle, 1, b)
            # 每个字节后延时, 让从机状态机有时间处理
            if self.inter_byte_ns > 0 and i < len(out) - 1:
                ch.ch_spi_queue_delay_ns(self.handle, self.inter_byte_ns)
        ch.ch_spi_queue_ss(self.handle, 0)   # 释放片选
        (count, data_in) = ch.ch_spi_batch_shift(self.handle, len(out))
        if count != len(out):
            raise RuntimeError("SPI 移位长度异常: 期望 %d 实际 %d" %
                               (len(out), count))
        return list(data_in)

    def reset_target(self, off_ms=300, on_wait_ms=200):
        """断电复位目标板, 让 Piccolo 回到 Bootloader。"""
        ch = self.ch
        ch.ch_target_power(self.handle, ch.CH_TARGET_POWER_OFF)
        ch.ch_sleep_ms(off_ms)
        ch.ch_target_power(self.handle, ch.CH_TARGET_POWER_ON)
        ch.ch_sleep_ms(on_wait_ms)

    def close(self):
        self.ch.ch_close(self.handle)


def _status(response):
    """取响应末尾的状态字节 (最后一个非 0xFF 字节)。"""
    for b in reversed(response):
        if b != 0xFF:
            return b
    return 0xFF


# ======================================================================
# 链路探测 (只发握手, 不擦不写)
# ======================================================================
def probe(link, log=print):
    """发送握手命令, 读回引导程序响应, 确认 SPI 链路连通。"""
    log("=== SPI 链路探测 ===\n")
    # 0x65 读引导程序状态 (log: 12 字节总长, 8 字节填充)
    log("[1] 探测 Cheetah 设备...")
    r = link.transact(build_frame(CMD_READ_STAT, []), pad=8)
    log("    CMD 0x65 响应: %s" % ' '.join('%02X' % b for b in r))
    ok65 = any(b != 0xFF for b in r)

    # 0xFD 读引导程序信息 (log: 9 字节总长, 5 字节填充)
    r = link.transact(build_frame(CMD_READ_INFO, []), pad=5)
    log("    CMD 0xFD 响应: %s" % ' '.join('%02X' % b for b in r))
    okfd = any(b != 0xFF for b in r)

    log("")
    if ok65 and okfd:
        log("[OK] 链路正常: Piccolo Bootloader 已响应")
        return 0
    elif ok65 or okfd:
        log("[WARN] 部分响应: 65=%s FD=%s (可能接线/模式有偏差)" %
            (ok65, okfd))
        return 1
    else:
        log("[FAIL] 无响应 (全 0xFF): 请检查 Cheetah 接线/片选/SPI 模式/供电")
        return 2


# ======================================================================
# 烧录主流程
# ======================================================================
def flash(link, hex_path, log=print):
    mem = parse_hex(hex_path)
    blocks = contiguous_blocks(mem)
    log("解析 hex: %d 字, %d 个连续块" % (len(mem), len(blocks)))
    for s, cnt, raw in blocks:
        log("  块 0x%06X: %d 字 (%d 字节)" % (s, cnt, len(raw)))

    # 0) 复位进入 Bootloader, 并握手确认
    log("\n[0/4] 断电复位进入 Bootloader...")
    link.reset_target()
    bootloader_ok = False
    for attempt in range(20):
        r = link.transact(build_frame(CMD_READ_STAT, []), pad=16)
        # 期望响应含版本 0x01 0x04 (Bootloader v1.4), 在响应流里搜模式
        if 0x01 in r and 0x04 in r:
            bootloader_ok = True
            log("  Bootloader 就绪 (响应 %s)" %
                ' '.join('%02X' % b for b in r))
            break
        link.ch.ch_sleep_ms(30)
    if not bootloader_ok:
        raise RuntimeError("无法进入 Bootloader (20 次握手均无版本响应)")

    # 1) 握手: 0x65 / 0xFD 各两次
    log("\n[1/4] 握手确认...")
    for _ in range(2):
        for cmd in (CMD_READ_STAT, CMD_READ_INFO):
            r = link.transact(build_frame(cmd, []), pad=8)
            log("  CMD 0x%02X -> 状态 0x%02X" % (cmd, _status(r)))

    # 2) 擦除扇区 B+C
    log("\n[2/4] 擦除扇区 (mask=0x%02X)...")
    r = link.transact(build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK]))
    st = _status(r)
    log("  擦除 -> 状态 0x%02X" % st)
    if st != STATUS_ACK:
        raise RuntimeError("擦除失败 (状态 0x%02X)" % st)

    # 3) 逐块写程序
    log("\n[3/4] 写程序数据...")
    total_bytes = sum(len(b[2]) for b in blocks)
    done = 0
    for s, word_cnt, raw in blocks:
        # 程序头: [01][起始地址 4B LE][字数 4B LE]
        hdr = bytes([OP_PROG_HEADER]) + \
            s.to_bytes(4, 'little') + word_cnt.to_bytes(4, 'little')
        r = link.transact(build_frame(CMD_FLASH, list(hdr)))
        st = _status(r)
        if st != STATUS_ACK:
            raise RuntimeError("程序头 0x%06X 失败 (状态 0x%02X)" % (s, st))
        log("  块 0x%06X 起始 (程序头 ACK)" % s)

        # 程序数据: [02][原始字节], 每帧 <= CHUNK_SIZE 字节
        for off in range(0, len(raw), CHUNK_SIZE):
            chunk = raw[off:off + CHUNK_SIZE]
            r = link.transact(build_frame(CMD_FLASH, [OP_PROG_DATA] + list(chunk)))
            st = _status(r)
            if st != STATUS_ACK:
                raise RuntimeError("写数据 0x%06X 偏移 %d 失败 (状态 0x%02X)" %
                                   (s, off, st))
            done += len(chunk)
            if (done % 4096) < CHUNK_SIZE or done == total_bytes:
                log("  已写 %d/%d 字节" % (done, total_bytes))

    # 4) 校验 / 跳转 (log 中被截断, 此处预留)
    log("\n[4/4] 完成. 校验与 Toggle Mode 命令见 DLPU057 第 3 章命令表.")
    log("        (官方 log 在 0x5FAA 处截断, 未捕获最终校验/跳转命令)")
    log("\n烧录完成!")


# ======================================================================
# 命令行入口
# ======================================================================
def main():
    ap = argparse.ArgumentParser(description="Piccolo F28023 HUD LED 烧录器")
    ap.add_argument('hex', help='Intel HEX 固件文件')
    ap.add_argument('--port', type=int, default=0, help='Cheetah 端口号')
    ap.add_argument('--bitrate', type=int, default=100, help='SPI 波特率 (kHz)')
    ap.add_argument('--mode', type=int, default=3, help='SPI 模式 0-3')
    ap.add_argument('--inter-byte-ms', type=float, default=1.0,
                    help='字节间延时 (毫秒), 默认 1.0')
    ap.add_argument('--dry-run', action='store_true', help='只生成帧不连硬件')
    ap.add_argument('--probe', action='store_true', help='只探测 SPI 链路, 不擦写')
    args = ap.parse_args()

    if args.dry_run:
        mem = parse_hex(args.hex)
        blocks = contiguous_blocks(mem)
        print("=== DRY-RUN: 生成的 SPI 帧序列 ===\n")
        for _ in range(2):
            for cmd in (CMD_READ_STAT, CMD_READ_INFO):
                print("  握手: %s" % ' '.join('%02X' % b for b in
                                              build_frame(cmd, [])))
        print("  擦除: %s" % ' '.join('%02X' % b for b in
                                      build_frame(CMD_FLASH, [OP_ERASE, SECTOR_MASK])))
        for s, cnt, raw in blocks:
            hdr = bytes([OP_PROG_HEADER]) + s.to_bytes(4, 'little') + \
                cnt.to_bytes(4, 'little')
            print("  程序头 0x%06X: %s" % (s, ' '.join('%02X' % b for b in
                                                       build_frame(CMD_FLASH, list(hdr)))))
            print("  程序数据 0x%06X: %d 字节, %d 帧" %
                  (s, len(raw), (len(raw) + CHUNK_SIZE - 1) // CHUNK_SIZE))
        print("\n共 %d 个数据块" % len(blocks))
        return

    link = CheetahLink(args.port, args.bitrate, args.mode,
                       inter_byte_ns=int(args.inter_byte_ms * 1e6))
    print("Cheetah 已连接: 波特率 %d kHz, SPI mode %d, 字节间 %.1f ms" %
          (link.bitrate, args.mode, args.inter_byte_ms))
    try:
        if args.probe:
            sys.exit(probe(link))
        flash(link, args.hex)
    finally:
        link.close()
        print("Cheetah 已关闭")


if __name__ == '__main__':
    main()
