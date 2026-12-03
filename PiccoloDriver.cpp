#include "PiccoloDriver.h"
#include <QDebug>
#include <QStringList>

namespace PiccoloDriver {
    // ============================= 工具函数 =============================
    QString error_to_string(int code)
    {
        switch (code) {
        case  0: return QStringLiteral("成功");
        case -1: return QStringLiteral("设备未打开");
        case -2: return QStringLiteral("字节延时排入失败");
        case -3: return QStringLiteral("batch 长度异常");
        case -4: return QStringLiteral("batch_shift 失败");
        case -5: return QStringLiteral("未收到 Piccolo 响应（可增大 NDUMMY）");
        case -6: return QStringLiteral("Piccolo 响应解析失败");
        case -7: return QStringLiteral("响应缺少长度字节");
        case -8: return QStringLiteral("响应数据不完整");
        case -9: return QStringLiteral("校验和错误");
        case -10: return QStringLiteral("响应数据长度不符合预期");
        case -11: return QStringLiteral("队列清除失败");
        case -12: return QStringLiteral("队列使能失败");
        case -13: return QStringLiteral("SS 片选失败");
        case -14: return QStringLiteral("签名对比失败");
        default: return QStringLiteral("未知错误(%1)").arg(code);
        }
    }

    QString bist_status_text(u08 code)
    {
        switch (code) {
        case 0: return QStringLiteral("失败");
        case 1: return QStringLiteral("成功");
        case 2: return QStringLiteral("未知");
        case 3: return QStringLiteral("未执行");
        default: return QStringLiteral("无效(%1)").arg(code);
        }
    }
    // ====================================================================

    // ============================= ASIC软件状态 =============================
    namespace {

        struct PiccoloStatusBit {
            int         byteIndex;   // 0=byte1, 1=byte2, 2=byte3, 3=byte4
            int         bitIndex;    // 0~7
            const char* description;
        };

        constexpr PiccoloStatusBit kStatusBits[] = {
            // byte1
            { 0, 0, "SPI 无效命令" },
            { 0, 1, "SPI 无效数据" },
            { 0, 2, "SPI 命令不可用" },
            { 0, 3, "SPI 不完整命令" },
            { 0, 4, "SPI 读取数据无效" },
            { 0, 7, "SPI 超限检测" },
            // byte2
            { 1, 5, "数据超出范围" },
            // byte3
            { 2, 3, "闪存扇区擦除失败" },
            { 2, 4, "闪存编程失败" },
            { 2, 5, "接收到未处理的中断" },
            { 2, 6, "计时器错误" },
            // byte4
            { 3, 4, "SPI 校验和不匹配" },
            { 3, 5, "SPI 忽略了一些字节" },
            { 3, 6, "SPI 长度不匹配/其他错误" },
            { 3, 7, "SPI 检测到转义字符" },
        };

    } // anonymous namespace
    // ====================================================================

    // ============================= 状态转字符串 =============================
    QString sw_status_to_string(const SwStatus& status)
    {
        const u08 bytes[4] = { status.byte1, status.byte2, status.byte3, status.byte4 };

        QStringList activeBits;
        for (const auto& entry : kStatusBits) {
            const u08 byteValue = bytes[entry.byteIndex];
            if (byteValue & (1u << entry.bitIndex)) {
                activeBits << QString::fromUtf8(entry.description);
            }
        }

        return activeBits.isEmpty()
            ? QStringLiteral("状态正常（无错误位）")
            : activeBits.join(QStringLiteral("；"));
    }
    // ====================================================================

    /**************************************** 读取 ****************************************/
    int read_SwVersion(Cheetah ch, SwVersion& version)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::SwVersion,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::SwVersion, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        if (respFrame.data.size() < 1) {
            qWarning() << "响应数据为空";
            return -10;
        }

        if (respFrame.len != 4) {
            qWarning() << "无效软件版本数据长度" << respFrame.len;
            return -10;
        }

        version.major = static_cast<u08>(respFrame.data[0]);
        version.minor = static_cast<u08>(respFrame.data[1]);
        version.build = static_cast<u16>(static_cast<u08>(respFrame.data[2])) |
            (static_cast<u16>(static_cast<u08>(respFrame.data[3])) << 8);

        return 0;
    }

    int read_sw_status(Cheetah ch, SwStatus& status)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::SwStatus,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::SwStatus, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        status.byte1 = static_cast<u08>(respFrame.data[0]);
        status.byte2 = static_cast<u08>(respFrame.data[1]);
        status.byte3 = static_cast<u08>(respFrame.data[2]);
        status.byte4 = static_cast<u08>(respFrame.data[3]);

        return 0;
    }

    int read_sw_mode(Cheetah ch, SwMode& mode)
    {
        const int MAX_PROBE_DUMMY = 5000;
        const int MAX_FRAME_BYTES = 50;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd_progressive(ch, PiccoloSPI::Opcode::SwMode,
            QByteArray(), MAX_PROBE_DUMMY, MAX_FRAME_BYTES, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = 0;

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        mode = (static_cast<u08>(respFrame.data[0]) & 0x01)
            ? SwMode::Bootloader
            : SwMode::Application;
        return 0;
    }

    int read_master_onoff_status(Cheetah ch, MasterStatus& status)
    {
        const int MAX_PROBE_DUMMY = 5000;
        const int MAX_FRAME_BYTES = 50;
        const int BYTE_DELAY_NS = 1000000;
        

        if (ch < 0) return -1;

        QByteArray rx_packet;

        int ret = read_custom_cmd_progressive(ch, PiccoloSPI::Opcode::MasterOnOffStatusRead,
                QByteArray(), MAX_PROBE_DUMMY, MAX_FRAME_BYTES, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }


        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = 0;

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        status = static_cast<MasterStatus>(static_cast<u08>(respFrame.data[0]));
        return 0;
    }

    int read_calibration_file_format_version(Cheetah ch, CalibrationFileFormat& version)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::CalFileFormatVersion,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::CalFileFormatVersion, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        version.ver = (static_cast<u32>(static_cast<u08>(respFrame.data[0])) << 24) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[1])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[2])) << 8) |
            static_cast<u32>(static_cast<u08>(respFrame.data[3]));
        return 0;
    }

    int read_dlpc120_rtl_version(Cheetah ch, Dlpc120RtlVersion& version)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        QByteArray cmd_data = QByteArray::fromHex("04");

        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::AsicRegRead, cmd_data,
            NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::AsicRegRead, cmd_data).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        version.major = static_cast<u08>(respFrame.data[0]);
        version.minor = static_cast<u08>(respFrame.data[1]);
        version.build = static_cast<u16>(static_cast<u08>(respFrame.data[2])) |
            (static_cast<u16>(static_cast<u08>(respFrame.data[3])) << 8);
        return 0;
    }

    int read_asic_app_flash_version(Cheetah ch, AsicAppFlashVersion& version)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        QByteArray cmd_data = QByteArray::fromHex("05");

        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::AsicRegRead, cmd_data,
            NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::AsicRegRead, cmd_data).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        
        version.ver = static_cast<u32>(static_cast<u08>(respFrame.data[0])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[1])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[2])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[3])) << 24);
        return 0;
    }

    int read_asic_init_type(Cheetah ch, AsicInitType& init_type)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::AsicInitType,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::AsicInitType, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        init_type = static_cast<AsicInitType>(static_cast<u08>(respFrame.data[0]));
        return 0;
    }

    int read_asic_bist_result(Cheetah ch, AsicBistResult& result)
    {
        const int NDUMMY = 30;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::AsicBistResult,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::AsicBistResult, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        result.bist_result = static_cast<u08>(respFrame.data[0]);
        result.flash_bist_checksum =
            static_cast<u32>(static_cast<u08>(respFrame.data[1])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[2])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[3])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[4])) << 24);
        result.DMD_ID =
            static_cast<u32>(static_cast<u08>(respFrame.data[5])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[6])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[7])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[8])) << 24);
        result.sys_bist_checksum =
            static_cast<u32>(static_cast<u08>(respFrame.data[9])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[10])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[11])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[12])) << 24);

        return 0;
    }

    int read_asic_i2c_clock_rate(Cheetah ch, I2c_ClockRate& i2c_clock_rate)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::AsicI2CClockRate,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::AsicI2CClockRate, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        i2c_clock_rate = static_cast<I2c_ClockRate>(static_cast<u08>(respFrame.data[0]));
        return 0;
    }

    int read_calibration_data_version(Cheetah ch, CalibrationDataVersion& version)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::CalFileDataVersion,
            QByteArray(), NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }

        PiccoloSPI::ResponseFrame respFrame;
        int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
            PiccoloSPI::Opcode::CalFileDataVersion, QByteArray()).size();

        ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
        if (!ret) return -6;

        version.cal_data_version =
            static_cast<u32>(static_cast<u08>(respFrame.data[0])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[1])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[2])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[3])) << 24);
        version.ASIC_flash_file_ID =
            static_cast<u32>(static_cast<u08>(respFrame.data[4])) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[5])) << 8) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[6])) << 16) |
            (static_cast<u32>(static_cast<u08>(respFrame.data[7])) << 24);

        return 0;
    }

    /**************************************** 设置 ****************************************/
    int set_master_onoff(Cheetah ch, MasterStatus setting)
    {
        const int NDUMMY = 15;
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray setting_data;
        setting_data.append(static_cast<char>(static_cast<u08>(setting)));

        QByteArray rx_packet;
        int ret = read_custom_cmd(ch, PiccoloSPI::Opcode::MasterOnOffSet,
            setting_data, NDUMMY, BYTE_DELAY_NS, rx_packet);
        if (ret != 0) {
            qWarning() << "SPI 发送失败，错误原因：" << ret;
            return ret;
        }
        return 0;
    }

    int set_sw_mode(Cheetah ch, SwMode mode)
    {
        const int BYTE_DELAY_NS = 1000000;

        if (ch < 0) return -1;

        QByteArray mode_data = { 0 };
        QByteArray signature = QByteArray::fromHex("00FF00FF");
        mode_data.append(static_cast<char>(static_cast<u08>(mode)));
        mode_data.append(signature);

        QByteArray rx_packet;
        int ret = -1;

        if (mode == SwMode::Bootloader) {           //设置为 Bootloader 模式时，尝试验证签名
            const int NDUMMY = 15;
            const int Attempts = 10;

            ret = read_custom_cmd(ch, PiccoloSPI::Opcode::ModeSwitch,
                mode_data, NDUMMY, BYTE_DELAY_NS, rx_packet);
            if (ret != 0) {
                qWarning() << "SPI 发送失败, 错误原因：" << ret;
                return ret;
            }

            QByteArray rx_sig;
            for (int i = 0; i < Attempts; i++) {
                ret = parse_packet_with_signature(ch, BYTE_DELAY_NS, rx_sig);
                qDebug().noquote() << QString("尝试验证签名 %1: 收到的数据为 %2")
                    .arg(i + 1)
                    .arg(QString::fromLatin1(rx_sig.toHex(' ').toUpper()));
                if (ret == 0) {
                    break;
                }
            }

            if (ret != 0) {
                qWarning() << "尝试验证签名失败，最后一次错误：" << ret;
                return -14;
            }
        }
        else {                                     //设置为 Application 模式时，发送命令后等待 Piccolo 响应
            const int NDUMMY = 100;

            ret = read_custom_cmd(ch, PiccoloSPI::Opcode::ModeSwitch,
                mode_data, NDUMMY, BYTE_DELAY_NS, rx_packet);
            if (ret != 0) {
                qWarning() << "SPI 发送失败，错误原因：" << ret;
                return ret;
            }

            PiccoloSPI::ResponseFrame respFrame;
            int cmd_phy_len = PiccoloSPI::build_piccolo_packet(
                PiccoloSPI::Opcode::ModeSwitch, mode_data).size();

            ret = PiccoloSPI::parse_piccolo_packet(rx_packet, cmd_phy_len, respFrame);
            if (!ret) return -6;
        }

        return 0;
    }

    // ============================= 发送自定义命令 =============================
    int read_custom_cmd(Cheetah ch, PiccoloSPI::Opcode opcode,
        const QByteArray& payload, int ndummy,
        int byte_delay_ns, QByteArray& rx_out)
    {
        QByteArray tx_cmd = build_piccolo_packet(opcode, payload);
        int        cmd_phy_len = tx_cmd.size();
        int        total_len = cmd_phy_len + ndummy;

        QByteArray tx(total_len, 0x00);
        memcpy(tx.data(), tx_cmd.data(), cmd_phy_len);

        if (CH_OK != ch_spi_queue_clear(ch)) return -11;
        if (CH_OK != ch_spi_queue_oe(ch, 1)) return -12;
        if (CH_OK != ch_spi_queue_ss(ch, 0x01)) return -13;

        for (int i = 0; i < total_len; i++)
        {
            ch_spi_queue_byte(ch, 1, static_cast<u08>(tx[i]));
            if (byte_delay_ns > 0)
            {
                if (ch_spi_queue_delay_ns(ch, byte_delay_ns) <= 0)
                {
                    ch_spi_queue_clear(ch);
                    return -2;
                }
            }
        }
        ch_spi_queue_ss(ch, 0x00);

        int num = ch_spi_batch_length(ch);
        if (num < 0 || num > total_len) return -3;

        rx_out.resize(num);
        if (ch_spi_batch_shift(ch, num, reinterpret_cast<u08*>(rx_out.data())) < 0) return -4;

        return 0;
    }

    // ============================= 签名解包 =============================
    int parse_packet_with_signature(Cheetah ch, int byte_delay_ns, QByteArray& rx_out)
    {
        const u08 write_signature[4] = { 0x45, 0x36, 0x27, 0x18 };
        const u08 read_signature[4] = { 0x55, 0xAA, 0x55, 0xAA };

        if (CH_OK != ch_spi_queue_clear(ch)) return -11;
        if (CH_OK != ch_spi_queue_oe(ch, 1)) return -12;
        if (CH_OK != ch_spi_queue_ss(ch, 0x01)) return -13;

        for (int i = 0; i < 4; i++)
        {
            ch_spi_queue_byte(ch, 1, write_signature[i]);
            if (byte_delay_ns > 0)
            {
                if (ch_spi_queue_delay_ns(ch, byte_delay_ns) <= 0)
                {
                    ch_spi_queue_clear(ch);
                    return -2;
                }
            }
        }

        ch_spi_queue_ss(ch, 0x00);

        int num = ch_spi_batch_length(ch);
        if (num != 4) return -3;

        rx_out.resize(num);
        if (ch_spi_batch_shift(ch, num, reinterpret_cast<u08*>(rx_out.data())) < 0) return -4;

        if (std::memcmp(rx_out.constData(), read_signature, 4) != 0) return -14;

        return 0;
    }

    int read_custom_cmd_progressive(
        Cheetah ch,
        PiccoloSPI::Opcode opcode,
        const QByteArray& payload,
        int max_probe_dummy,
        int max_frame_bytes,
        int byte_delay_ns,
        QByteArray& rx_frame)
    {
        rx_frame.clear();
        if (ch < 0) return -1;

        // =========================================================
        // 阶段 1：拉低 SS，发命令帧（回显丢弃）
        // =========================================================
        QByteArray tx_cmd = PiccoloSPI::build_piccolo_packet(opcode, payload);

        ch_spi_queue_clear(ch);
        ch_spi_queue_oe(ch, 1);
        ch_spi_queue_ss(ch, 0x01);

        for (char c : tx_cmd) {
            ch_spi_queue_byte(ch, 1, static_cast<u08>(c));
            if (byte_delay_ns > 0) ch_spi_queue_delay_ns(ch, byte_delay_ns);
        }

        int n = ch_spi_batch_length(ch);
        QByteArray buf(n, 0);
        if (ch_spi_batch_shift(ch, n, reinterpret_cast<u08*>(buf.data())) < 0) {
            ch_spi_queue_clear(ch);
            ch_spi_queue_ss(ch, 0x00);
            ch_spi_batch_shift(ch, 0, nullptr);
            return -4;
        }

        // =========================================================
        // 阶段 2：逐批探测 0x01
        // =========================================================
        const int PROBE_BATCH = 4;
        int probe_sent = 0;
        bool found = false;

        while (probe_sent < max_probe_dummy && !found) {
            int batch = std::min(PROBE_BATCH, max_probe_dummy - probe_sent);
            ch_spi_queue_clear(ch);
            for (int i = 0; i < batch; i++) {
                ch_spi_queue_byte(ch, 1, 0x00);
                if (byte_delay_ns > 0) ch_spi_queue_delay_ns(ch, byte_delay_ns);
            }

            int m = ch_spi_batch_length(ch);
            buf.resize(m);
            if (ch_spi_batch_shift(ch, m, reinterpret_cast<u08*>(buf.data())) < 0) {
                ch_spi_queue_clear(ch);
                ch_spi_queue_ss(ch, 0x00);
                ch_spi_batch_shift(ch, 0, nullptr);
                return -4;
            }
            probe_sent += batch;

            for (int k = 0; k < buf.size(); k++) {
                if (static_cast<u08>(buf[k]) == 0x01) {
                    rx_frame.append(buf.mid(k));
                    found = true;
                    break;
                }
            }
        }

        if (!found) {
            ch_spi_queue_clear(ch);
            ch_spi_queue_ss(ch, 0x00);
            ch_spi_batch_shift(ch, 0, nullptr);
            return -5;
        }

        // =========================================================
        // 阶段 3：逐字节收完整帧（无转义，直接按原始字节数）
        // =========================================================
        // 结构：[0x01] [len] [data × len] [checksum]
        // need 是完整帧的物理字节数，无转义膨胀
        int need = -1;

        while (rx_frame.size() < max_frame_bytes) {
            if (need > 0 && rx_frame.size() >= need) break;

            ch_spi_queue_clear(ch);
            ch_spi_queue_byte(ch, 1, 0x00);
            if (byte_delay_ns > 0) ch_spi_queue_delay_ns(ch, byte_delay_ns);

            int m = ch_spi_batch_length(ch);
            buf.resize(m);
            if (ch_spi_batch_shift(ch, m, reinterpret_cast<u08*>(buf.data())) < 0) {
                ch_spi_queue_clear(ch);
                ch_spi_queue_ss(ch, 0x00);
                ch_spi_batch_shift(ch, 0, nullptr);
                return -4;
            }
            rx_frame.append(buf);

            // 收到第 2 字节（len）后，立即算出完整帧长
            if (need < 0 && rx_frame.size() >= 2) {
                u08 len = static_cast<u08>(rx_frame[1]);
                need = 3 + len;   // 0x01 + len + data + checksum
            }
        }

        ch_spi_queue_clear(ch);
        ch_spi_queue_ss(ch, 0x00);
        ch_spi_batch_shift(ch, 0, nullptr);

        if (need < 0 || rx_frame.size() < need) {
            return -7;
        }
        return 0;
    }

} // namespace PiccoloDriver
