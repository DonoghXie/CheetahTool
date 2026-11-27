#pragma once

#include <QString>
#include <QByteArray>

#include "cheetah.h"
#include "PiccoloProtocol.h"

namespace PiccoloDriver {
    // ============================= 数据结构 =============================

    struct SwVersion {
        u08 major = 0;      // 主要版本
        u08 minor = 0;      // 次要版本
        u16 build = 0;      // 内部版本
    };

    struct Dlpc120RtlVersion {
        u08 major = 0;      // 主要版本
        u08 minor = 0;      // 次要版本
        u16 build = 0;      // 内部版本
    };

    struct SwStatus {
        u08 byte1 = 0;      // 对应手册中的字节 3
        u08 byte2 = 0;      // 对应手册中的字节 4
        u08 byte3 = 0;      // 对应手册中的字节 5
        u08 byte4 = 0;      // 对应手册中的字节 6
    };

    struct AsicAppFlashVersion {
        QByteArray ver;
    };

    struct CalibrationFileFormat {
        QString ver;
    };

    struct AsicBistResult {
        u08 bist_result = 0;
        u32 flash_bist_checksum = 0;
        u32 DMD_ID = 0;
        u32 sys_bist_checksum = 0;
    };

    struct CalibrationDataVersion {
        u32 cal_data_version = 0;
        u32 ASIC_flash_file_ID = 0;
    };

    // ============================= 枚举定义 =============================

    enum ASIC_Init_Type : u08 {
        Unknown = 0xFF,     // 未知
        FPGA    = 0x00,     // FPGA
        ODT_OFF = 0x01,     // 外部终端
        ODT_ON  = 0x02,     // 片上终端
    };

    enum MasterStatus : u08 {
        Unknown = 0xFF,     // 未知
        OFF     = 0x00,     // 关闭
        ON      = 0x01,     // 开启
    };

    enum SwMode : u08 {
        Unknown     = 0xFF, // 未知
        Bootloader  = 0x00, // Boot 程序
        Application = 0x01, // App 程序
    };

    enum I2C_ClockRate : u08 {
        Unknown     = 0xFF, // 未知
        Freq_400kHz = 0x00, // 400kHz
        Freq_100kHz = 0x01, // 100kHz
    };
    // ---- 错误码 → 字符串 ----
    QString error_to_string(int code);

    // ---- 转换工具 ----
    QString sw_status_to_string(const SwStatus& status);

    // ---- Piccolo 读取 ----
    int read_sw_version(Cheetah ch, SwVersion& version);
    int read_sw_status(Cheetah ch, SwStatus& status);
    int read_sw_mode(Cheetah ch, SwMode& mode);
    int read_master_onoff_status(Cheetah ch, MasterStatus& status);
    int read_calibration_file_format_version(Cheetah ch, CalibrationFileFormat& version);
    int read_Dlpc120RtlVersion(Cheetah ch, Dlpc120RtlVersion& version);
    int read_AsicAppFlashVersion(Cheetah ch, AsicAppFlashVersion& version);
    int read_ASIC_init_type(Cheetah ch, ASIC_Init_Type& init_type);
    int read_AsicBistResult(Cheetah ch, AsicBistResult& result);
    int read_ASIC_I2C_ClockRate(Cheetah ch, I2C_ClockRate& i2c_clock_rate);
    int read_CalibrationDataVersion(Cheetah ch, CalibrationDataVersion& version);

    // ---- Piccolo 设置 ----
    int set_master_onoff(Cheetah ch, MasterStatus setting);
    int set_sw_mode(Cheetah ch, SwMode mode);

    /**
     * @brief 签名解包
     * @param ch            Cheetah 句柄
     * @param byte_delay_ns 每个字节发送后的延迟，单位纳秒
     * @param rx_out        [输出] 接收到的原始字节流
     * @return 成功返回 0，失败返回负数
     */
    int parse_packet_with_signature(Cheetah ch, int byte_delay_ns, QByteArray& rx_out);

    /**
     * @brief read_custom_cmd 发送自定义命令，并接收响应
     * @param ch            Cheetah 句柄
     * @param opcode        命令字
     * @param payload       发送数据
     * @param ndummy        空字节数（发送端：发送 ndummy 个 0x00；接收端：接收 ndummy 个 0xFF）
     * @param byte_delay_ns 每个字节发送后的延迟，单位纳秒
     * @param rx_out        [输出] 接收到的原始字节流
     * @return 0 表示成功，负数表示失败
     */
    int read_custom_cmd(Cheetah ch, PiccoloSPI::Opcode opcode,
        const QByteArray& payload, int ndummy,
        int byte_delay_ns, QByteArray& rx_out);
} // namespace PiccoloDriver