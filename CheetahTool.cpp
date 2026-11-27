#include "CheetahTool.h"
#include <QDebug>
#include <QTimer>
#include <QStringList>





CheetahTool* CheetahTool::s_instance = nullptr;

// ============================= 构造/析构 =============================
CheetahTool::CheetahTool(QWidget* parent)
    : QMainWindow(parent)
{
    ui.setupUi(this);

    ui.plainTextEdit->setReadOnly(true);
    ui.plainTextEdit->setMaximumBlockCount(10000);  // 限制行数，防止内存膨胀

    s_instance = this;
    qInstallMessageHandler(&CheetahTool::messageHandler);
    updateBtnStatus();

    connect(ui.btnLaunch, &QPushButton::clicked, this, [this]() {
        sw_mode_update();
        });
}

CheetahTool::~CheetahTool()
{
    qInstallMessageHandler(nullptr);
    s_instance = nullptr;
}
// ====================================================================

void CheetahTool::messageHandler(QtMsgType type,
    const QMessageLogContext& context,
    const QString& msg)
{
    Q_UNUSED(type);
    Q_UNUSED(context);

    if (!s_instance) {
        return;
    }

    const QString time = QDateTime::currentDateTime()
        .toString(QStringLiteral("yyyy-MM-dd HH:mm:ss.zzz"));
    const QString text = QStringLiteral("[%1] %2").arg(time, msg);

    QMetaObject::invokeMethod(s_instance, [text]() {
        s_instance->ui.plainTextEdit->appendPlainText(text);
        }, Qt::QueuedConnection);
}

// ============================= 按钮状态刷新 =============================
void CheetahTool::updateBtnStatus()
{
    // 启动/停止 SPI 总线
    ui.btnLaunch->setEnabled(m_isOpen && !m_islaunched);
    ui.btnStop->setEnabled(m_isOpen && m_islaunched);

    // Piccolo 软件
    ui.btnSwVer->setEnabled(m_isOpen && m_islaunched);
    ui.btnSwMode->setEnabled(m_isOpen && m_islaunched);
    ui.btnSwitchMode->setEnabled(m_isOpen && m_islaunched);
    ui.btnSwStatus->setEnabled(m_isOpen && m_islaunched);

    // 主器件（bootloader 模式下不可用）
    ui.btnMaster->setEnabled(m_isOpen && m_islaunched && !m_isBootloaderMode);
    ui.btnMasterOnOffStatus->setEnabled(m_isOpen && m_islaunched && !m_isBootloaderMode);

    // 软件系统信息（需要 application + master ON）
    const bool appAndMasterOn = m_isOpen && m_islaunched && !m_isBootloaderMode && m_masterIsON;
    ui.btnCalFormatVer->setEnabled(m_isOpen && m_islaunched && !m_isBootloaderMode);
    ui.btnDLPC120RTLVersion->setEnabled(appAndMasterOn);
    ui.btnFlashData->setEnabled(appAndMasterOn);
    ui.btnASICInitType->setEnabled(appAndMasterOn);
    ui.btnAsicBistRes->setEnabled(appAndMasterOn);
    ui.btnI2CClockRate->setEnabled(appAndMasterOn);
    ui.btnCalDataVersion->setEnabled(appAndMasterOn);

    // 设备打开状态
    if (m_isOpen) {
        ui.btnOpen->setText("关闭设备");
        ui.stackedWidget->setCurrentIndex(1);

        if (m_islaunched) {
            ui.stackedWidget_2->setCurrentIndex(1);

            if (m_isBootloaderMode) {
                ui.stackedWidget_3->setCurrentIndex(0);
                ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
                ui.btnSwMode->setText("Bootloader");
            }
            else {
                ui.stackedWidget_3->setCurrentIndex(1);
                ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
                ui.btnSwMode->setText("Application");
            }

            if (m_masterIsON) {
                ui.btnMasterOnOffStatus->setStyleSheet("QPushButton { background-color: #00FF00; color: white; }");
                ui.btnMasterOnOffStatus->setText("主器件状态：开启中");
            }
            else {
                ui.btnMasterOnOffStatus->setStyleSheet("QPushButton { background-color: #FF0000; color: white; }");
                ui.btnMasterOnOffStatus->setText("主器件状态：关闭中");
            }
        }
        else {
            ui.stackedWidget_2->setCurrentIndex(0);
            ui.stackedWidget_3->setCurrentIndex(0);
            ui.btnMasterOnOffStatus->setStyleSheet("");
            ui.btnMasterOnOffStatus->setText("主器件状态：未知");
            ui.btnSwMode->setStyleSheet("");
            ui.btnSwMode->setText("Piccolo 软件模式");
        }
    }
    else {
        ui.btnOpen->setText("打开设备");
        ui.stackedWidget->setCurrentIndex(0);
        ui.stackedWidget_2->setCurrentIndex(0);
        ui.stackedWidget_3->setCurrentIndex(0);
        ui.btnMasterOnOffStatus->setStyleSheet("");
        ui.btnMasterOnOffStatus->setText("主器件状态：未知");
        ui.btnSwMode->setStyleSheet("");
        ui.btnSwMode->setText("Piccolo 软件模式");
    }
}
// ====================================================================

// ============================= 设备打开/关闭 =============================
bool CheetahTool::onOpenCheetah()
{
    if (m_cheetahHandle > 0) {
        return false;
    }

    m_cheetahHandle = ch_open(0);
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器无法打开：" << error_to_string(m_cheetahHandle);
        return false;
    }
    return true;
}

bool CheetahTool::onCloseCheetah()
{
    if (m_cheetahHandle > 0) {
        on_btnStop_clicked();

        int ret = ch_close(m_cheetahHandle);
        if (ret != 1) {
            qDebug() << "关闭 Cheetah 烧录器失败";
            m_cheetahHandle = 0;
            return false;
        }
        m_cheetahHandle = 0;
    }
    return true;
}
// ====================================================================



// ============================= 状态刷新 =============================
void CheetahTool::sw_mode_update()
{
    PiccoloMode sw_mode;
    int ret = read_sw_mode(m_cheetahHandle, sw_mode);
    if (ret != 0) {
        qWarning() << "读取 Piccolo 软件模式失败, 错误原因：" << ret;
        return;
    }

    if (sw_mode == PiccoloMode::application) {
        ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
        ui.btnSwMode->setText("Application");
        m_isBootloaderMode = false;
        master_status_update();
        updateBtnStatus();
    }
    else if (sw_mode == PiccoloMode::bootloader) {
        ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
        ui.btnSwMode->setText("Bootloader");
        m_isBootloaderMode = true;
        updateBtnStatus();
    }
}

void CheetahTool::master_status_update()
{
    MasterStatus master_status;
    int ret = read_master_onoff_status(m_cheetahHandle, master_status);
    if (ret != 0) {
        qWarning() << "读取主器件开关状态失败，错误原因：" << ret;
        return;
    }

    if (master_status == ON) {
        m_masterIsON = true;
        updateBtnStatus();
    }
    else if (master_status == OFF) {
        m_masterIsON = false;
        updateBtnStatus();
    }
    else {
        ui.btnMasterOnOffStatus->setStyleSheet("");
        ui.btnMasterOnOffStatus->setText("主器件状态：未知");
    }
}
// ====================================================================



/**************************************** 按钮槽 ****************************************/
void CheetahTool::on_btnSwVer_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        return;
    }

    PiccoloDriver::PiccoloSwVersion version;
    int r = read_sw_version(m_cheetahHandle, version);

    if (r == 0) {
        qDebug().noquote() << QString("Piccolo 软件版本: %1.%2(%3)")
            .arg(version.major).arg(version.minor).arg(version.build);
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << PiccoloDriver::error_to_string(r);
    }
}

void CheetahTool::on_btnSwStatus_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        return;
    }

    PiccoloDriver::PiccoloSwStatus sw_status = {};
    int r = read_sw_status(m_cheetahHandle, sw_status);

    if (r == 0) {
        // 修复点：原代码丢弃了返回值，等于什么都没做
        qDebug().noquote() << "Piccolo 软件状态："
            << sw_status_to_string(sw_status);
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << PiccoloDriver::error_to_string(r);
    }
}

void CheetahTool::on_btnSwMode_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        return;
    }

    PiccoloDriver::PiccoloMode mode;
    int r = read_sw_mode(m_cheetahHandle, mode);

    if (r == 0) {
        if (mode == PiccoloDriver::PiccoloMode::application) {
            qDebug().noquote() << "当前 Piccolo 处于 Application 模式";
            ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
            ui.btnSwMode->setText("Application");
        }
        else if (mode == PiccoloDriver::PiccoloMode::bootloader) {
            qDebug().noquote() << "当前 Piccolo 处于 Bootloader 模式";
            ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
            ui.btnSwMode->setText("Bootloader");
        }
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << PiccoloDriver::error_to_string(r);
    }
}

void CheetahTool::on_btnOpen_clicked()
{
    u16 device = 0;
    ch_find_devices(1, &device);

    if (m_isOpen) {
        if (m_cheetahHandle > 0) {
            if (onCloseCheetah()) {
                m_isOpen = false;
            }
        }
        else {
            if (onOpenCheetah()) {
                m_isOpen = true;
            }
        }
    }
    else {
        if (m_cheetahHandle > 0) {
            if (device & CH_PORT_NOT_FREE) {
                qWarning() << "烧录器已被占用";
                return;
            }
            qWarning() << "无法打开设备";
        }
        else {
            if (device & CH_PORT_NOT_FREE) {
                qWarning() << "烧录器已被占用";
                return;
            }
            if (onOpenCheetah()) {
                m_isOpen = true;
            }
        }
    }
    updateBtnStatus();
}

void CheetahTool::on_btnDeviceInfo_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        return;
    }

    CheetahVersion version;
    int ret = ch_version(m_cheetahHandle, &version);
    if (ret < 0) {
        qWarning() << "获取 Cheetah 烧录器信息失败:" << ch_status_string(ret);
        return;
    }

    qDebug().noquote() << "Cheetah 烧录器信息如下：";
    qDebug().noquote() << QString("软件版本：v%1.%2")
        .arg(version.software >> 8).arg(version.software & 0xFF);
    qDebug().noquote() << QString("固件版本：v%1.%2")
        .arg(version.firmware >> 8).arg(version.firmware & 0xFF);
    qDebug().noquote() << QString("硬件版本：v%1.%2")
        .arg(version.hardware >> 8).arg(version.hardware & 0xFF);
}

void CheetahTool::on_btnLaunch_clicked()
{
    int setBitRate = 100;

    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        m_islaunched = false;
        return;
    }

    int ret = ch_spi_bitrate(m_cheetahHandle, setBitRate);
    if (ret != setBitRate) {
        qWarning() << "波特率设置失败，失败原因：" << m_cheetahHandle;
        m_islaunched = false;
        updateBtnStatus();
        return;
    }

    int res = ch_spi_configure(m_cheetahHandle,
        CH_SPI_POL_FALLING_RISING, CH_SPI_PHASE_SETUP_SAMPLE,
        CH_SPI_BITORDER_MSB, 0x00);
    if (res != CH_OK) {
        qWarning() << "配置 SPI 模式失败，失败原因：" << m_cheetahHandle;
        m_islaunched = false;
        updateBtnStatus();
        return;
    }

    PiccoloDriver::PiccoloMode sw_mode;
    ret = read_sw_mode(m_cheetahHandle, sw_mode);
    if (ret != 0) {
        qWarning() << "读取 Piccolo 软件模式失败, 错误原因：" << ret;
        m_islaunched = false;
        return;
    }
    m_islaunched = true;
    updateBtnStatus();
    qWarning() << "启动成功";
}

void CheetahTool::on_btnStop_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没有打开";
        return;
    }

    int ret = ch_spi_queue_clear(m_cheetahHandle);
    if (ret < 0) {
        return;
    }

    ch_spi_queue_ss(m_cheetahHandle, 0x00);
    ch_spi_queue_oe(m_cheetahHandle, 0);

    int res = ch_spi_batch_shift(m_cheetahHandle, 0, NULL);
    if (res < 0) {
        return;
    }

    m_islaunched = false;
    updateBtnStatus();
    qDebug() << "停止成功";
}

void CheetahTool::on_btnLogClear_clicked()
{
    ui.plainTextEdit->clear();
}

void CheetahTool::on_btnMasterOnOffStatus_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    MasterStatus masterStatus;
    int r = read_master_onoff_status(m_cheetahHandle, masterStatus);

    if (r == 0) {
        qDebug().noquote() << "当前主器件开关状态：" << static_cast<u08>(masterStatus);
        master_status_update();
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnCalFormatVer_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    CalibrationFileFormat version;
    int r = read_calibration_file_format_version(m_cheetahHandle, version);

    if (r == 0) {
        qDebug().noquote() << "校准文件格式版本:" << version.ver;
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnDLPC120RTLVersion_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    Dlpc120RtlVersion version;
    int r = read_Dlpc120RtlVersion(m_cheetahHandle, version);

    if (r == 0) {
        qDebug().noquote() << QString("DLPC120 RTL 版本: %1.%2(%3)")
            .arg(version.major).arg(version.minor).arg(version.build);
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnFlashData_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    AsicAppFlashVersion version;
    int r = read_AsicAppFlashVersion(m_cheetahHandle, version);

    if (r == 0) {
        qDebug().noquote() << "ASIC 应用闪存数据:" << version.ver.toHex().toUpper();
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnASICInitType_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    ASIC_Init_Type init_type;
    int r = read_ASIC_init_type(m_cheetahHandle, init_type);

    if (r == 0) {
        switch (init_type) {
        case FPGA:    qDebug().noquote() << "ASIC 应用闪存数据:FPGA";    break;
        case ODT_OFF: qDebug().noquote() << "ASIC 应用闪存数据:ODT_OFF"; break;
        case ODT_ON:  qDebug().noquote() << "ASIC 应用闪存数据:ODT_ON";  break;
        default: break;
        }
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnMaster_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    MasterStatus masterStatus;
    int ret = read_master_onoff_status(m_cheetahHandle, masterStatus);
    if (ret != 0) {
        qWarning() << "读取主器件开关状态失败，错误原因：" << ret;
        return;
    }

    if (masterStatus == OFF) {
        MasterStatus setting = ON;
        ret = set_master_onoff(m_cheetahHandle, setting);
        if (ret != 0) {
            qWarning() << "开启主器件失败，错误原因：" << ret;
            return;
        }
        qDebug() << "主器件开启成功！！";
        m_masterIsON = true;
        master_status_update();
        updateBtnStatus();
    }
    else if (masterStatus == ON) {
        MasterStatus setting = OFF;
        ret = set_master_onoff(m_cheetahHandle, setting);
        if (ret != 0) {
            qWarning() << "关闭主器件失败，错误原因：" << ret;
            return;
        }
        qDebug() << "主器件关闭成功！！";
        m_masterIsON = false;
        master_status_update();
        updateBtnStatus();
    }
}

void CheetahTool::on_btnAsicBistRes_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    AsicBistResult res;
    int r = read_AsicBistResult(m_cheetahHandle, res);

    u08 ddr2_result = (res.bist_result >> 0) & 0x03;
    u08 flash_result = (res.bist_result >> 2) & 0x03;
    u08 dmd_result = (res.bist_result >> 4) & 0x03;
    u08 sys_result = (res.bist_result >> 6) & 0x03;

    if (r == 0) {
        qDebug() << "|————————————ASIC BIST result1————————————|";

        if (ddr2_result == 0)       qDebug() << " DDR2 BIST 结果：失败";
        else if (ddr2_result == 1)  qDebug() << " DDR2 BIST 结果：成功";
        else if (ddr2_result == 2)  qDebug() << " DDR2 BIST 结果：未知";
        else                        qDebug() << " DDR2 BIST 结果：未执行";

        if (flash_result == 0)      qDebug() << " 闪存 BIST 结果：失败";
        else if (flash_result == 1) qDebug() << " 闪存 BIST 结果：成功";
        else if (flash_result == 2) qDebug() << " 闪存 BIST 结果：未知";
        else                        qDebug() << " 闪存 BIST 结果：未执行";
        qDebug().noquote() << QString(" 闪存 BIST 校验和：%1")
            .arg(res.flash_bist_checksum, 8, 16, QChar('0')).toUpper();

        if (dmd_result == 0)        qDebug() << " DMD JTAG BIST 结果：失败";
        else if (dmd_result == 1)   qDebug() << " DMD JTAG BIST 结果：成功";
        else if (dmd_result == 2)   qDebug() << " DMD JTAG BIST 结果：未知";
        else                        qDebug() << " DMD JTAG BIST 结果：未执行";
        qDebug().noquote() << QString(" DMD 器件 ID：%1")
            .arg(res.DMD_ID, 8, 16, QChar('0')).toUpper();

        if (sys_result == 0)        qDebug() << " 系统 BIST 结果：失败";
        else if (sys_result == 1)   qDebug() << " 系统 BIST 结果：成功";
        else if (sys_result == 2)   qDebug() << " 系统 BIST 结果：未知";
        else                        qDebug() << " 系统 BIST 结果：未执行";
        qDebug().noquote() << QString(" 系统 BIST 校验和：%1")
            .arg(res.sys_bist_checksum, 8, 16, QChar('0')).toUpper();

        qDebug() << "|—————————————————————————————————|";
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnI2CClockRate_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    I2C_ClockRate clock_rate;
    int r = read_ASIC_I2C_ClockRate(m_cheetahHandle, clock_rate);

    if (r == 0) {
        if (clock_rate == Freq_100kHz) {
            qDebug().noquote() << "Piccolo IIC 时钟速率：100kHz";
        }
        else if (clock_rate == Freq_400kHz) {
            qDebug().noquote() << "Piccolo IIC 时钟速率：400kHz";
        }
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnCalDataVersion_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    CalibrationDataVersion version;
    int r = read_CalibrationDataVersion(m_cheetahHandle, version);

    if (r == 0) {
        qDebug().noquote() << QString("校准数据版本：%1")
            .arg(version.cal_data_version, 8, 16, QChar('0')).toUpper();
        qDebug().noquote() << QString("ASIC 闪存文件 ID：%1")
            .arg(version.ASIC_flash_file_ID, 8, 16, QChar('0')).toUpper();
    }
    else {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
    }
}

void CheetahTool::on_btnSwitchMode_clicked()
{
    if (m_cheetahHandle <= 0) {
        qWarning() << "Cheetah 烧录器没打开";
        return;
    }

    PiccoloMode mode;
    int r = read_sw_mode(m_cheetahHandle, mode);
    if (r != 0) {
        qWarning() << QStringLiteral("读取失败：") << error_to_string(r);
        return;
    }

    if (mode == application) {
        r = set_sw_mode(m_cheetahHandle, bootloader);
        if (r == 0) {
            qDebug().noquote() << "Piccolo 软件切换至 bootloader 模式";
            m_isBootloaderMode = true;
            updateBtnStatus();
        }
        else {
            qWarning() << QStringLiteral("切换失败：") << error_to_string(r);
        }
        ui.btnMasterOnOffStatus->setStyleSheet("");
        ui.btnMasterOnOffStatus->setText("主器件状态：未知");
    }
    else if (mode == bootloader) {
        r = set_sw_mode(m_cheetahHandle, application);
        if (r == 0) {
            qDebug().noquote() << "Piccolo 软件切换至 application 模式";
            m_isBootloaderMode = false;
            QTimer::singleShot(2000, this, [this]() {
                master_status_update();
                });
        }
        else {
            qWarning() << QStringLiteral("切换失败：") << error_to_string(r);
        }
        updateBtnStatus();
    }
}
