#include "CheetahTool.h"
#include "doSpiWorker.h"

#include <QDebug>
#include <QTimer>

CheetahTool* CheetahTool::s_instance = nullptr;

// ============================= 构造/析构 =============================
CheetahTool::CheetahTool(QWidget* parent)
    : QMainWindow(parent)
{
    ui.setupUi(this);

    ui.plainTextEdit->setReadOnly(true);
    ui.plainTextEdit->setMaximumBlockCount(10000);
    ui.stackedWidget->setCurrentIndex(0);
    ui.stackedWidget_2->setCurrentIndex(0);
    ui.stackedWidget_3->setCurrentIndex(0);
    ui.tabWidget->setCurrentIndex(0);

    s_instance = this;
    qInstallMessageHandler(&CheetahTool::messageHandler);

    // ---- 创建线程和Spi Worker ----
    m_spiThread = new QThread(this);
    m_spiWorker = new SpiWorker();
    m_spiWorker->moveToThread(m_spiThread);

    // ---- UI请求 → Spiworker槽 ----
    connect(this, &CheetahTool::reqOpen,
        m_spiWorker, &SpiWorker::doOpen);
    connect(this, &CheetahTool::reqClose,
        m_spiWorker, &SpiWorker::doClose);
    connect(this, &CheetahTool::reqDeviceInfo
        , m_spiWorker, &SpiWorker::doReadCheetahVersion);
    connect(this, &CheetahTool::reqLanuch,
        m_spiWorker, &SpiWorker::doLaunch);
    connect(this, &CheetahTool::reqStop,
        m_spiWorker, &SpiWorker::doStop);

    connect(this, &CheetahTool::reqReadSwVer,
        m_spiWorker, &SpiWorker::doReadSwVersion);
    connect(this, &CheetahTool::reqReadSwStatus,
        m_spiWorker, &SpiWorker::doReadSwStatus);
    connect(this, &CheetahTool::reqReadSwMode,
        m_spiWorker, &SpiWorker::doReadSwMode);
    connect(this, &CheetahTool::reqReadMasterStatus,
        m_spiWorker, &SpiWorker::doReadMasterStatus);
    connect(this, &CheetahTool::reqReadCalFormatVer,
        m_spiWorker,&SpiWorker::doReadCalFormatVersion);
    connect(this, &CheetahTool::reqReadCalDataVersion,
        m_spiWorker, &SpiWorker::doReadCalDataVersion);
    connect(this, &CheetahTool::reqReadDlpc120RtlVer,
        m_spiWorker, &SpiWorker::doReadDlpc120RtlVersion);
    connect(this, &CheetahTool::reqReadAsicAppFlashDataVer,
        m_spiWorker, &SpiWorker::doReadAsicAppFlashDataVersion);
    connect(this, &CheetahTool::reqReadAsicInitType,
        m_spiWorker, &SpiWorker::doReadAsicInitType);
    connect(this, &CheetahTool::reqReadAsicBistResult,
        m_spiWorker, &SpiWorker::doReadAsicBistResult);
    connect(this, &CheetahTool::reqReadI2cClockRate,
        m_spiWorker, &SpiWorker::doReadI2cClockRate);

    connect(this, &CheetahTool::reqSwitchMasterStatus,
        m_spiWorker, &SpiWorker::doSwitchMasterStatus);
    connect(this, &CheetahTool::reqSwitchSwMode,
        m_spiWorker, &SpiWorker::doSwitchSwMode);

    // ---- SpiWorker结果 → UI槽 ----
    connect(m_spiWorker, &SpiWorker::openDone,
        this, &CheetahTool::onOpenDone);
    connect(m_spiWorker, &SpiWorker::closeDone,
        this, &CheetahTool::onCloseDone);
    connect(m_spiWorker, &SpiWorker::cheetahVersionReady,
        this, &CheetahTool::onCheetahVersionReady);
    connect(m_spiWorker, &SpiWorker::launchDone,
        this, &CheetahTool::onLaunchDone);
    connect(m_spiWorker, &SpiWorker::stopDone,
        this, &CheetahTool::onStopDone);

    connect(m_spiWorker, &SpiWorker::swVersionReady,
        this, &CheetahTool::onSwVersionReady);
    connect(m_spiWorker, &SpiWorker::swStatusReady,
        this, &CheetahTool::onSwStatusReady);
    connect(m_spiWorker, &SpiWorker::swModeReady,
        this, &CheetahTool::onSwModeReady);
    connect(m_spiWorker, &SpiWorker::masterStatusReady,
        this, &CheetahTool::onMasterStatusReady);
    connect(m_spiWorker, &SpiWorker::calFormatVersionReady,
        this, &CheetahTool::onCalFormatVersionReady);
    connect(m_spiWorker, &SpiWorker::calDataVersionReady,
        this, &CheetahTool::onCalDataVersionReady);
    connect(m_spiWorker, &SpiWorker::dlpc120RtlVersionReady,
        this, &CheetahTool::onDlpc120RtlVersionReady);
    connect(m_spiWorker, &SpiWorker::asicAppFlashDataVersionReady,
        this, &CheetahTool::onAsicAppFlashDataVersionReady);
    connect(m_spiWorker, &SpiWorker::asicInitTypeReady,
        this, &CheetahTool::onAsicInitTypeReady);
    connect(m_spiWorker, &SpiWorker::asicBistResultReady,
        this, &CheetahTool::onAsicBistResultReady);
    connect(m_spiWorker, &SpiWorker::i2cClockRateReady,
        this, &CheetahTool::onI2cClockRateReady);

    connect(m_spiWorker, &SpiWorker::switchMasterStatusDone,
        this, &CheetahTool::onSwitchMasterStatusDone);
    connect(m_spiWorker, &SpiWorker::switchSwModeDone,
        this, &CheetahTool::onSwitchSwModeDone);

    // ---- Worker生命周期 ----
    connect(m_spiThread, &QThread::finished, m_spiWorker, &QObject::deleteLater);

    m_spiThread->start();
    updateBtnStatus();
}

CheetahTool::~CheetahTool()
{
    if (m_spiThread)
    {
        m_spiThread->quit();
        m_spiThread->wait(3000);
    }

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

// ============================= 辅助 =====================================
void CheetahTool::setBusy(bool busy)
{
    if (m_busy == busy) return;

    m_busy = busy;
    updateBtnStatus();
}
// ========================================================================

// ============================= 按钮状态刷新 =============================
void CheetahTool::updateBtnStatus()
{
    const bool ready = m_isOpen;

    // ---- 设备控制 ----
    //ui.btnOpen->setEnabled(!m_busy);
    ui.btnDeviceInfo->setEnabled(ready);
    ui.btnLaunch->setEnabled(ready && !m_islaunched);
    ui.btnStop->setEnabled(ready && m_islaunched);

    // ---- Piccolo 软件（需要 launch） ----
    const bool picReady = ready && m_islaunched;
    ui.btnSwVer->setEnabled(picReady);
    ui.btnSwStatus->setEnabled(picReady);
    ui.btnSwMode->setEnabled(picReady);
    ui.btnSwitchMode->setEnabled(picReady);

    // ---- 主器件（需要 launch + 非 bootloader） ----
    const bool masterReady = picReady && !m_isBootloaderMode;
    ui.btnMasterStatus->setEnabled(masterReady);
    ui.btnSwitchMasterStatus->setEnabled(masterReady);

    // ---- 系统信息（需要 master ON） ----
    const bool sysReady = masterReady && m_masterIsON;
    ui.btnCalFormatVer->setEnabled(masterReady);   // 校准格式不依赖 master
    ui.btnDlpc120RtlVersion->setEnabled(sysReady);
    ui.btnAsicAppFlashData->setEnabled(sysReady);
    ui.btnAsicInitType->setEnabled(sysReady);
    ui.btnAsicBistRes->setEnabled(sysReady);
    ui.btnI2cClockRate->setEnabled(sysReady);
    ui.btnCalDataVersion->setEnabled(sysReady);

    // ---- UI 状态显示 ----
    if (m_isOpen) {
        ui.btnOpen->setText("关闭设备");
        ui.stackedWidget->setCurrentIndex(1);

        if (m_islaunched) {
            ui.stackedWidget_2->setCurrentIndex(1);
            if (m_isBootloaderMode) {
                ui.stackedWidget_3->setCurrentIndex(0);
                ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
                ui.btnSwMode->setText("Bootloader");
                ui.btnMasterStatus->setStyleSheet("");
                ui.btnMasterStatus->setText("主器件状态：未知");
            }
            else {
                ui.stackedWidget_3->setCurrentIndex(1);
                ui.btnSwMode->setStyleSheet("QPushButton { background-color: #2D96FF; color: white; }");
                ui.btnSwMode->setText("Application");

                if (m_masterIsON) {
                    ui.btnMasterStatus->setStyleSheet("QPushButton { background-color: #00FF00; color: white; }");
                    ui.btnMasterStatus->setText("主器件状态：开启中");
                }
                else {
                    ui.btnMasterStatus->setStyleSheet("QPushButton { background-color: #FF0000; color: white; }");
                    ui.btnMasterStatus->setText("主器件状态：关闭中");
                }
            }
        }
        else {
            ui.btnMasterStatus->setStyleSheet("");
            ui.btnMasterStatus->setText("主器件状态：未知");
            ui.btnSwMode->setStyleSheet("");
            ui.btnSwMode->setText("Piccolo 软件模式");
            ui.stackedWidget_2->setCurrentIndex(0);
            ui.stackedWidget_3->setCurrentIndex(0);
        }
    }
    else {
        ui.stackedWidget->setCurrentIndex(0);
        ui.stackedWidget_2->setCurrentIndex(0);
        ui.stackedWidget_3->setCurrentIndex(0);
        ui.btnOpen->setText("打开设备");
        ui.btnMasterStatus->setStyleSheet("");
        ui.btnMasterStatus->setText("主器件状态：未知");
        ui.btnSwMode->setStyleSheet("");
        ui.btnSwMode->setText("Piccolo 软件模式");
    }
}
// ========================================================================

// ================================ 设备按钮 ==============================
void CheetahTool::on_btnOpen_clicked()
{
    if (m_busy) return;
    setBusy(true);

    if (m_isOpen) {
        reqClose();
    }
    else {
        reqOpen();
    }
}

void CheetahTool::on_btnDeviceInfo_clicked()
{
    if (!m_isOpen)
    {
        qWarning() << "设备未打开！";
        return;
    }

    reqDeviceInfo();
}

void CheetahTool::on_btnLaunch_clicked()
{
    if (!m_isOpen || m_busy) return;
    setBusy(true);
    emit reqLanuch();
}

void CheetahTool::on_btnStop_clicked()
{
    if (!m_isOpen || m_busy) return;
    setBusy(true);
    emit reqStop();
}

void CheetahTool::on_btnLogClear_clicked()
{
    ui.plainTextEdit->clear();
}

// ========================================================================
// =============================== 业务按钮 ===============================
void CheetahTool::on_btnSwVer_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy) return;
    setBusy(true);
    emit reqReadSwVer();
}

void CheetahTool::on_btnSwStatus_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy) return;
    setBusy(true);
    emit reqReadSwStatus();
}

void CheetahTool::on_btnSwMode_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy) return;
    setBusy(true);
    emit reqReadSwMode();
}

void CheetahTool::on_btnMasterStatus_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode) return;
    setBusy(true);
    emit reqReadMasterStatus();
}

void CheetahTool::on_btnCalFormatVer_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy) return;
    setBusy(true);
    emit reqReadCalFormatVer();
}

void CheetahTool::on_btnCalDataVersion_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadCalDataVersion();
}

void CheetahTool::on_btnDlpc120RtlVersion_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadDlpc120RtlVer();
}

void CheetahTool::on_btnAsicAppFlashData_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadAsicAppFlashDataVer();
}

void CheetahTool::on_btnAsicInitType_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadAsicInitType();
}

void CheetahTool::on_btnAsicBistRes_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadAsicBistResult();
}

void CheetahTool::on_btnI2cClockRate_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode || !m_masterIsON) return;
    setBusy(true);
    emit reqReadI2cClockRate();
}

void CheetahTool::on_btnSwitchMasterStatus_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy || m_isBootloaderMode) return;
    setBusy(true);

    int target = m_masterIsON ? 1 : 0;
    emit reqSwitchMasterStatus(target);
}

void CheetahTool::on_btnSwitchMode_clicked()
{
    if (!m_isOpen || !m_islaunched || m_busy) return;
    setBusy(true);

    int target = m_isBootloaderMode ? 1 : 0;   // 0=Bootloader, 1=Application
    emit reqSwitchSwMode(target);
}

// ========================================================================
// =============================== 结果槽 =================================

void CheetahTool::onOpenDone(int result)
{
    setBusy(false);
    if (result == 0)
    {
        m_isOpen = true;
        qDebug() << "设备已打开";
    }
    else
    {
        m_isOpen = false;
        switch (result) {
        case -1: qWarning() << "未检测到 Cheetah 烧录器"; break;
        case -2: qWarning() << "Cheetah 烧录器已被占用"; break;
        case -3: qWarning() << "ch_open 打开失败"; break;
        default: qWarning() << "打开失败, result:" << result; break;
        }
    }
    updateBtnStatus();
}

void CheetahTool::onCloseDone()
{
    setBusy(false);
    m_isOpen = false;
    m_islaunched = false;
    m_isBootloaderMode = false;
    m_masterIsON = false;
    qDebug() << "设备已关闭";
    updateBtnStatus();
}

void CheetahTool::onCheetahVersionReady(int result, CheetahVersion version)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << "Cheetah 烧录器信息如下：";
        qDebug().noquote() << QString("软件版本：v%1.%2")
            .arg(version.software >> 8).arg(version.software & 0xFF);
        qDebug().noquote() << QString("固件版本：v%1.%2")
            .arg(version.firmware >> 8).arg(version.firmware & 0xFF);
        qDebug().noquote() << QString("硬件版本：v%1.%2")
            .arg(version.hardware >> 8).arg(version.hardware & 0xFF);
    }
    else
    {
        qWarning() << "读取设备信息失败" << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onLaunchDone(int result)
{
    setBusy(false);
    if (result == 0)
    {
        m_islaunched = true;
        qDebug() << "启动成功";
        emit reqReadSwMode();
    } else {
        m_islaunched = false;
        switch (result)
        {
        case -1: qWarning() << "设备未打开！"; break;
        case -2: qWarning() << "SPI 波特率设置小于 0"; break;
        case -3: qWarning() << "SPI 配置失败"; break;
        case -4: qWarning() << "SPI 通讯失败"; break;
        default:
            break;
        }
    }
    updateBtnStatus();
}

void CheetahTool::onStopDone()
{
    setBusy(false);
    m_islaunched = false;
    qDebug() << "停止成功";
    updateBtnStatus();
}

void CheetahTool::onSwVersionReady(int result, PiccoloDriver::SwVersion version)
{
    setBusy(false);
    if (result == 0) {
        qDebug().noquote() << QString("Piccolo 软件版本: %1.%2(%3)")
            .arg(static_cast<int>(version.major))
            .arg(static_cast<int>(version.minor))
            .arg(version.build);
    }
    else {
        qWarning() << "读取软件版本失败:" << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onSwStatusReady(int result, PiccoloDriver::SwStatus status)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << "Piccolo 软件状态："
            << PiccoloDriver::sw_status_to_string(status);
    }
    else {
        qWarning() << "读取软件状态失败:" << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onSwModeReady(int result, PiccoloDriver::SwMode mode)
{
    setBusy(false);
    if (result == 0)
    {
        if (mode & PiccoloDriver::SwMode::Application)
        {
            m_isBootloaderMode = false;
            qDebug().noquote() << "当前模式：Application";
            emit reqReadMasterStatus();
        }
        else
        {
            m_isBootloaderMode = true;
            qDebug().noquote() << "当前模式：Bootloader";
        }
    }
    else {
        qWarning() << "读取软件模式失败:" << PiccoloDriver::error_to_string(result);
    }
    updateBtnStatus();
}

void CheetahTool::onMasterStatusReady(int result, PiccoloDriver::MasterStatus status)
{
    setBusy(false);
    if (result == 0)
    {
        if (status & PiccoloDriver::MasterStatus::ON)
        {
            m_masterIsON = true;
        }
        qDebug() << "主器件状态:" << (m_masterIsON ? "开启" : "关闭");
        updateBtnStatus();
    }
    else {
        qWarning() << "读取主器件状态失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onCalFormatVersionReady(int result,
    PiccoloDriver::CalibrationFileFormat version)
{
    setBusy(false);
    if (result == 0)
    {
        QByteArray ba;
        ba.append(static_cast<char>((version.ver >> 24) & 0xFF));
        ba.append(static_cast<char>((version.ver >> 16) & 0xFF));
        ba.append(static_cast<char>((version.ver >> 8) & 0xFF));
        ba.append(static_cast<char>(version.ver & 0xFF));
        QString calFormatVer = QString::fromLatin1(ba);
        qDebug().noquote() << "校准文件格式版本:" << calFormatVer;
    }
    else {
        qWarning() << "读取校准文件格式版本失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onCalDataVersionReady(int result,
    PiccoloDriver::CalibrationDataVersion version)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << QString("校准数据版本: %1, ASIC Flash 文件 ID: %2")
            .arg(version.cal_data_version, 8, 16, QLatin1Char('0'))
            .arg(version.ASIC_flash_file_ID, 8, 16, QLatin1Char('0')).toUpper();
    }
    else {
        qWarning() << "读取校准数据版本失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onDlpc120RtlVersionReady(int result,
    PiccoloDriver::Dlpc120RtlVersion version)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << QString("DLPC120 RTL 版本: %1.%2(%3)")
            .arg(static_cast<int>(version.major))
            .arg(static_cast<int>(version.minor))
            .arg(version.build);
    }
    else {
        qWarning() << "读取 DLPC120 RTL 版本失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onAsicAppFlashDataVersionReady(int result,
    PiccoloDriver::AsicAppFlashVersion version)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << QString("ASIC Flash 数据版本：%1").arg(version.ver,
            8, 16, QLatin1Char('0')).toUpper();
    }
    else
    {
        qWarning() << "读取 ASIC Flash 数据版本失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onAsicBistResultReady(int result,
    PiccoloDriver::AsicBistResult bist)
{
    setBusy(false);
    if (result == 0)
    {
        // 位域拆解
        u08 ddr2 = (bist.bist_result >> 0) & 0x03;
        u08 flash = (bist.bist_result >> 2) & 0x03;
        u08 dmd = (bist.bist_result >> 4) & 0x03;
        u08 sys = (bist.bist_result >> 6) & 0x03;

        qDebug().noquote() << "|—————— ASIC BIST 结果 ————————|";

        qDebug().noquote() << QString(" DDR2 BIST  : %1")
            .arg(PiccoloDriver::bist_status_text(ddr2));

        qDebug().noquote() << QString(" 闪存 BIST  : %1，校验和: %2")
            .arg(PiccoloDriver::bist_status_text(flash))
            .arg(QString("%1").arg(bist.flash_bist_checksum, 8, 16, QLatin1Char('0')).toUpper());

        qDebug().noquote() << QString(" DMD JTAG   : %1，器件 ID: %2")
            .arg(PiccoloDriver::bist_status_text(dmd))
            .arg(QString("%1").arg(bist.DMD_ID, 8, 16, QLatin1Char('0')).toUpper());

        qDebug().noquote() << QString(" 系统 BIST  : %1，校验和: %2")
            .arg(PiccoloDriver::bist_status_text(sys))
            .arg(QString("%1").arg(bist.sys_bist_checksum, 8, 16, QLatin1Char('0')).toUpper());

        qDebug().noquote() << "|——————————————————————|";
    }
    else
    {
        qWarning() << "读取 ASIC BIST 结果失败:" 
            << PiccoloDriver::error_to_string(result);
    }
}

void CheetahTool::onAsicInitTypeReady(int result,
    PiccoloDriver::AsicInitType type)
{
    setBusy(false);
    if (result == 0)
    {
        switch (type)
        {
        case PiccoloDriver::FPGA:
            qDebug().noquote() << "ASIC 初始化类型: FPGA";
            break;
        case PiccoloDriver::ODT_OFF:
            qDebug().noquote() << "ASIC 初始化类型: ODT_OFF";
            break;
        case PiccoloDriver::ODT_ON:
            qDebug().noquote() << "ASIC 初始化类型: ODT_ON";
            break;
        default:
            break;
        }
    }
}

void CheetahTool::onI2cClockRateReady(int result,
    PiccoloDriver::I2c_ClockRate clock)
{
    setBusy(false);
    if (result == 0)
    {
        qDebug().noquote() << "I2C 时钟速率："
            << (clock == PiccoloDriver::I2c_ClockRate::Freq_400kHz ? "400kHz" : "100kHz");
    }
    else
    {
        qWarning() << "读取 I2C 时钟速率 结果失败:"
            << PiccoloDriver::error_to_string(result);
    }
}


void CheetahTool::onSwitchMasterStatusDone(int result,
    PiccoloDriver::MasterStatus status)
{
    setBusy(false);
    if (result == 0)
    {
        m_masterIsON = (status & PiccoloDriver::MasterStatus::ON);
        qDebug() << "主器件状态切换成功，当前状态:" 
            << (m_masterIsON ? "开启" : "关闭");
    }
    else
    {
        qWarning() << "切换主器件状态失败:" 
            << PiccoloDriver::error_to_string(result);
    }
    updateBtnStatus();
}

void CheetahTool::onSwitchSwModeDone(int result,
    PiccoloDriver::SwMode mode)
{
    setBusy(false);
    if (result == 0)
    {
        if (mode == PiccoloDriver::SwMode::Bootloader)
        {
            m_isBootloaderMode = true;
        }
        else
        {
            m_isBootloaderMode = false;
            emit reqReadMasterStatus();  // 切换到 Application 模式后，读取主器件状态
        }
        qDebug() << "软件模式切换成功，当前模式:" 
            << (m_isBootloaderMode ? "Bootloader" : "Application");
    }
    else
    {
        qWarning() << "切换软件模式失败:" 
            << PiccoloDriver::error_to_string(result);
    }
    updateBtnStatus();
}

// ========================================================================

