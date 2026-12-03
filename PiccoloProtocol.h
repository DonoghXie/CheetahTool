#pragma once

#include <QByteArray>
#include <QDebug>

#include "cheetah.h"

namespace PiccoloSPI {

    // ============================= 协议常量 =============================
    constexpr u08 PICCOLO_HEADER = 0xA5;      // 起始字符
    constexpr u08 PICCOLO_ESCAPE = 0x5A;      // 转义字符

    // 转义规则
    constexpr u08 ESCAPE_SUFFIX_A5 = 0x00;    // 数据和校验和中包含 A5，则以 0x5A 0x00 表示
    constexpr u08 ESCAPE_SUFFIX_5A = 0x5A;    // 数据和校验和中包含 5A，则以 0x5A 0x5A 表示

    // ============================= 命令字 =============================
    enum class Opcode : u08
    {
        // SPI 命令规格——加载引导程序
        SwVersion = 0x65,    // 引导加载程序软件版本读取 (32h)
        SwStatus = 0x67,    // 引导加载程序软件状态读取 (33h)
        SwMode = 0xFD,    // Piccolo 编程模式读取 (7Eh)

        // SPI 命令规格——IAP命令
        // 需要携带辅助操作码
        // 擦除：0x00，起始地址和长度：0x01，编程：0x02，验证数据：0x03
        IAPcmd = 0xF6,    // Piccolo IAP 命令 (7Fh)

        // SPI 命令规格——主应用程序
        MasterOnOffSet = 0x02,    // 主器件开关设置 (01h)
        MasterOnOffStatusRead = 0x03,    // 主器件开关读取 (01h)
        CalFileFormatVersion = 0xDD,    // 校准数据格式版本读取 (6Eh)
        CalFileDataVersion = 0xDF,    // 校准数据版本读取 (6Fh)
        AsicRegRead = 0x69,    // ASIC 寄存器读取 (34h)
        AsicInitType = 0x63,    // ASIC 初始化类型读取 (31h)
        AsicBistResult = 0x61,    // ASIC 自检结果读取 (30h)
        SoftwareSecondaryStatus = 0x71,    // Piccolo 软件辅助状态 (38h)
        AsicI2CClockRate = 0xF9,    // Piccolo IIC 主器件时钟速率读取 (7Ch)
        ModeSwitch = 0xF5,    // 切换 bootloader 与 application 模式

        Ndummy = 0x00,    // 空字节
    };

    // ============================= 帧结构 =============================
    struct RequestFrame
    {
        u08        opcode = 0;
        u08        len = 0;
        QByteArray data;
        u08        checksum = 0;
    };

    struct ResponseFrame
    {
        u08        resp_byte = 0;
        u08        len = 0;
        QByteArray data;
        u08        checksum = 0;
    };

    // ============================= 响应状态码 =============================
    /**
     * @brief Piccolo SPI 协议 - 响应状态码 (Response Status Codes)
     *
     * 用于解析从设备 (Piccolo) 返回的应答帧中的第一个字节 (Status Byte)。
     * 主机发送命令后，Piccolo 通过该字节告知命令的执行结果。
     *
     * @note 0xFF        – 虚拟（不应视为响应字节）
     *       0x00        – 保留
     *       0x01        – 成功
     *       0x02        – 校验和错误
     *       0x03        – 命令无效（指示无效的命令 ID）
     *       0x04        – 命令不可用（命令 ID 有效，但在此模式下不允许）
     *       0x05        – 长度不匹配（此命令的预期长度不同）
     *       0x06        – 保留
     *       0x07        – 写入命令执行失败
     *       0x08        – 读取命令执行失败
     *       0x09-0xFE   – 保留
     */
    enum RespCode : u08
    {
        OK = 0x01,    // 成功
        ChecksumError = 0x02,    // 校验和错误
        InvalidOpCode = 0x03,    // 命令无效
        UnavailableOpCode = 0x04,    // 命令不可用
        LengthMismatch = 0x05,    // 长度不匹配
        WriteError = 0x07,    // 写入命令执行失败
        ReadError = 0x08,    // 读取命令执行失败
    };

    // ============================= 函数声明 =============================
    /**
     * @brief 组包：计算校验和，并处理特殊字符转义
     * @param opcode 命令字符
     * @param data   传入数据
     * @return 转义后的完整物理字节流（含帧头）
     */
    QByteArray build_piccolo_packet(Opcode opcode, const QByteArray& data);

    /**
     * @brief 解包：处理特殊字符转义，并校验数据完整性
     * @param recv_packet     接收到的原始字节流
     * @param send_packet_len 发送包的长度
     * @param out_frame       [输出] 解析成功的帧结构
     * @return 成功返回 true，失败返回 false
     */
    bool parse_piccolo_packet(const QByteArray& recv_packet,
        const u08 send_packet_len,
        ResponseFrame& out_frame);

    

} // namespace PiccoloSPI
