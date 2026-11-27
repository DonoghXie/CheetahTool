#include "PiccoloProtocol.h"

#include <cstring>

namespace PiccoloSPI {

    // ============================= 组包 =============================
    QByteArray build_piccolo_packet(Opcode raw_opcode, const QByteArray& data)
    {
        u08 opcode = static_cast<u08>(raw_opcode);

        if (data.size() > 255)
        {
            qWarning() << "Error: Data size exceeds protocol limit (255 bytes).";
            return QByteArray();
        }

        u08 len = static_cast<u08>(data.size());

        u08 checksum = opcode + len;
        for (char sum : data)
        {
            checksum += static_cast<u08>(sum);
        }

        QByteArray payload;
        payload.reserve(3 + len);
        payload.append(static_cast<char>(opcode));
        payload.append(static_cast<char>(len));
        if (len > 0)
        {
            payload.append(data);
        }
        payload.append(static_cast<char>(checksum));

        QByteArray packet;
        packet.reserve(1 + payload.size() * 2);
        packet.append(static_cast<char>(PICCOLO_HEADER));

        for (char c : payload)
        {
            u08 byte = static_cast<u08>(c);
            if (byte == PICCOLO_HEADER)
            {
                packet.append(static_cast<char>(PICCOLO_ESCAPE));
                packet.append(static_cast<char>(ESCAPE_SUFFIX_A5));
            }
            else if (byte == PICCOLO_ESCAPE)
            {
                packet.append(static_cast<char>(PICCOLO_ESCAPE));
                packet.append(static_cast<char>(ESCAPE_SUFFIX_5A));
            }
            else
            {
                packet.append(c);
            }
        }

        return packet;
    }

    // ============================= 解包 =============================
    bool parse_piccolo_packet(const QByteArray& recv_packet,
        const u08 send_packet_len,
        ResponseFrame& out_frame)
    {
        if (recv_packet.size() < send_packet_len)
        {
            qWarning() << "invaild packet.";
            return false;
        }

        // 1. 寻找响应头（跳过命令回显和 dummy 0xFF）
        int pos = -1;
        for (int i = send_packet_len; i < recv_packet.size(); i++)
        {
            if (static_cast<u08>(recv_packet[i]) != 0xFF)
            {
                pos = i;
                break;
            }
        }

        if (pos < 0)
        {
            qWarning() << "no Piccolo response, increase NDUMMY";
            return false;
        }

        // 2. 确保能读到响应头和长度字节
        if (pos + 1 >= recv_packet.size())
        {
            qWarning() << "no Piccolo response or packet too short";
            return false;
        }

        // 3. 检查响应头
        out_frame.resp_byte = static_cast<u08>(recv_packet[pos]);
        if (out_frame.resp_byte != 0x01)
        {
            qWarning() << QString("Piccolo response error: 0x%1")
                .arg(out_frame.resp_byte, 2, 16, QLatin1Char('0'));
            return false;
        }

        // 4. 读取长度
        out_frame.len = static_cast<u08>(recv_packet[pos + 1]);

        // 5. 边界检查（基于 pos 的相对剩余长度）
        int remaining_len = recv_packet.size() - pos;
        if ((2 + out_frame.len + 1) > remaining_len)
        {
            qWarning() << QString("response data incomplete, len=%1, remaining=%2")
                .arg(out_frame.len).arg(remaining_len);
            return false;
        }

        // 6. 提取数据
        if (out_frame.len > 0)
        {
            out_frame.data = recv_packet.mid(pos + 2, out_frame.len);
        }
        else
        {
            out_frame.data.clear();
        }

        // 7. 校验和验证
        out_frame.checksum = static_cast<u08>(recv_packet[pos + 2 + out_frame.len]);
        u08 sum = out_frame.resp_byte + out_frame.len;
        for (char c : out_frame.data)
        {
            sum += static_cast<u08>(c);
        }

        if (sum != out_frame.checksum)
        {
            qWarning() << QString("checksum error: calc=0x%1 got=0x%2")
                .arg(sum, 2, 16, QLatin1Char('0'))
                .arg(out_frame.checksum, 2, 16, QLatin1Char('0'));
            return false;
        }

        return true;
    }



} // namespace PiccoloSPI
