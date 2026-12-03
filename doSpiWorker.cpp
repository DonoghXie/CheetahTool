#include "doSpiWorker.h"

SpiWorker::SpiWorker(QObject* parent) : QObject(parent) {}

SpiWorker::~SpiWorker()
{
    // 工作线程退出时兜底关闭（正常流程会在 doClose 里关）
    if (m_cheetah > 0) {
        ch_close(m_cheetah);
        m_cheetah = 0;
    }
}

bool SpiWorker::checkOpen() const
{
    if (m_cheetah <= 0) 
    {
        return false;
    }

    return true;
}

// ================================ 设备控制 ===================================
void SpiWorker::doOpen()
{
    if (m_cheetah > 0) {
        emit openDone(0); 
        return;
    }

    u16 device = 0;
    if (ch_find_devices(1, &device) <= 0) {
        emit openDone(-1);
        return;
    }
    if (device & CH_PORT_NOT_FREE) {
        emit openDone(-2);
        return;
    }

    m_cheetah = ch_open(0);
    if (m_cheetah <= 0) {
        m_cheetah = 0;
        emit openDone(-3);
        return;
    }
    emit openDone(0);
}

void SpiWorker::doClose()
{
    if (m_cheetah > 0) {
        ch_spi_queue_clear(m_cheetah);
        ch_spi_queue_ss(m_cheetah, 0x00);
        ch_spi_queue_oe(m_cheetah, 0);
        ch_spi_batch_shift(m_cheetah, 0, nullptr);
        ch_close(m_cheetah);
        m_cheetah = 0;
    }
    emit closeDone();
}

void SpiWorker::doLaunch()
{
    if (!checkOpen())
    {
        emit launchDone(-1);
        return;
    }

    if (ch_spi_bitrate(m_cheetah, 100) < 0) {
        emit launchDone(-2);
        return;
    }

    if (ch_spi_configure(m_cheetah,
        CH_SPI_POL_FALLING_RISING,
        CH_SPI_PHASE_SETUP_SAMPLE,
        CH_SPI_BITORDER_MSB, 0x00) != CH_OK) {
        emit launchDone(-3);
        return;
    }

    PiccoloDriver::SwVersion ver;
    int r = PiccoloDriver::read_SwVersion(m_cheetah, ver);
    if (r != 0)
    {
        emit launchDone(-4);
        return;
    }
    emit launchDone(0);
}

void SpiWorker::doStop()
{
    if (m_cheetah > 0) {
        ch_spi_queue_clear(m_cheetah);
        ch_spi_queue_ss(m_cheetah, 0x00);
        ch_spi_queue_oe(m_cheetah, 0);
        ch_spi_batch_shift(m_cheetah, 0, nullptr);
    }
    emit stopDone();
}

// ================================ 读取操作 ===================================

void SpiWorker::doReadCheetahVersion()
{
    CheetahVersion version = { 0 };
    if (!checkOpen())
    {
        emit cheetahVersionReady(-1, version);
        return;
    }

    int r = ch_version(m_cheetah, &version);
    if (r != CH_OK)
    {
        qWarning() << "获取 Cheetah 烧录器信息失败:" << ch_status_string(r);
        emit cheetahVersionReady(r, version);
        return;
    }

    //qDebug().noquote() << "Cheetah 烧录器信息如下：";
    //qDebug().noquote() << QString("软件版本：v%1.%2")
    //    .arg(version.software >> 8).arg(version.software & 0xFF);
    //qDebug().noquote() << QString("固件版本：v%1.%2")
    //    .arg(version.firmware >> 8).arg(version.firmware & 0xFF);
    //qDebug().noquote() << QString("硬件版本：v%1.%2")
    //    .arg(version.hardware >> 8).arg(version.hardware & 0xFF);

    emit cheetahVersionReady(r, version);
}

void SpiWorker::doReadSwVersion()
{
    PiccoloDriver::SwVersion ver;

    if (!checkOpen())
    {
        emit swVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_SwVersion(m_cheetah, ver);
    emit swVersionReady(r, ver);
}

void SpiWorker::doReadSwStatus()
{
    PiccoloDriver::SwStatus status;

    if (!checkOpen())
    {
        emit swStatusReady(-1, status);
        return;
    }

    int r = PiccoloDriver::read_sw_status(m_cheetah, status);
    emit swStatusReady(r, status);
}

void SpiWorker::doReadSwMode()
{
    PiccoloDriver::SwMode mode = PiccoloDriver::SwMode::Unknown_SwMode;

    if (!checkOpen())
    {
        emit swModeReady(-1, mode);
        return;
    }

    int r = PiccoloDriver::read_sw_mode(m_cheetah, mode);
    emit swModeReady(r, mode);
}

void SpiWorker::doReadMasterStatus()
{
    PiccoloDriver::MasterStatus status = PiccoloDriver::MasterStatus::Unknown_MasterStatus;

    if (!checkOpen())
    {
        emit masterStatusReady(-1, status);
        return;
    }

    int r = PiccoloDriver::read_master_onoff_status(m_cheetah, status);
    emit masterStatusReady(r, status);
}

void SpiWorker::doReadCalFormatVersion()
{
    PiccoloDriver::CalibrationFileFormat ver;
    
    if (!checkOpen())
    {
        emit calFormatVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_calibration_file_format_version(m_cheetah, ver);
    emit calFormatVersionReady(r, ver);
}

void SpiWorker::doReadCalDataVersion()
{
    PiccoloDriver::CalibrationDataVersion ver;

    if (!checkOpen())
    {
        emit calDataVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_calibration_data_version(m_cheetah, ver);
    emit calDataVersionReady(r, ver);
}

void SpiWorker::doReadDlpc120RtlVersion()
{
    PiccoloDriver::Dlpc120RtlVersion ver;

    if (!checkOpen())
    {
        emit dlpc120RtlVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_dlpc120_rtl_version(m_cheetah, ver);
    emit dlpc120RtlVersionReady(r, ver);
}

void SpiWorker::doReadAsicAppFlashDataVersion()
{
    PiccoloDriver::AsicAppFlashVersion ver;

    if (!checkOpen())
    {
        emit asicAppFlashDataVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_asic_app_flash_version(m_cheetah, ver);
    emit asicAppFlashDataVersionReady(r, ver);
}

void SpiWorker::doReadAsicInitType()
{
    PiccoloDriver::AsicInitType type = PiccoloDriver::AsicInitType::Unknown_AsicInitType;

    if (!checkOpen())
    {
        emit asicInitTypeReady(-1, type);
        return;
    }

    int r = PiccoloDriver::read_asic_init_type(m_cheetah, type);
    emit asicInitTypeReady(r, type);
}

void SpiWorker::doReadAsicBistResult()
{
    PiccoloDriver::AsicBistResult res;

    if (!checkOpen())
    {
        emit asicBistResultReady(-1, res);
        return;
    }

    int r = PiccoloDriver::read_asic_bist_result(m_cheetah, res);
    emit asicBistResultReady(r, res);
}

void SpiWorker::doReadI2cClockRate()
{
    PiccoloDriver::I2c_ClockRate res = PiccoloDriver::I2c_ClockRate::Unknown_I2c_ClockRate;

    if (!checkOpen())
    {
        emit i2cClockRateReady(-1, res);
        return;
    }

    int r = PiccoloDriver::read_asic_i2c_clock_rate(m_cheetah, res);
    emit i2cClockRateReady(r, res);
}

// ================================ 设置操作 ===================================

void SpiWorker::doSwitchMasterStatus()
{
    PiccoloDriver::MasterStatus current = PiccoloDriver::MasterStatus::Unknown_MasterStatus;

    if (!checkOpen())
    {
        emit switchMasterStatusDone(-1, current);
        return;
    }

    int r = PiccoloDriver::read_master_onoff_status(m_cheetah, current);
    if (r != 0)
    {
        qWarning() << "切换主器件：读取主器件当前状态失败，err=" << r;
        emit switchMasterStatusDone(-1, PiccoloDriver::MasterStatus::Unknown_MasterStatus);
        return;
    }

    PiccoloDriver::MasterStatus target = PiccoloDriver::MasterStatus::Unknown_MasterStatus;
    switch (current)
    {
    case PiccoloDriver::OFF:
        target = PiccoloDriver::ON;
        break;
    case PiccoloDriver::ON:
        target = PiccoloDriver::OFF;
        break;
    default:
        qWarning() << "切换主器件失败：当前器件状态未知";
        emit switchMasterStatusDone(-30, PiccoloDriver::MasterStatus::Unknown_MasterStatus);
        return;
    }

    r = PiccoloDriver::set_master_onoff(m_cheetah, target);
    if (r != 0)
    {
        qWarning() << "切换主器件：写入失败" << r;
        emit switchMasterStatusDone(r, target);
        return;
    }

    emit switchMasterStatusDone(r, target);
}

void SpiWorker::doSwitchSwMode()
{
    PiccoloDriver::SwMode current = PiccoloDriver::SwMode::Unknown_SwMode;

    if (!checkOpen())
    {
        emit switchSwModeDone(-1, PiccoloDriver::SwMode::Unknown_SwMode);
        return;
    }

    int r = PiccoloDriver::read_sw_mode(m_cheetah, current);
    if (r != 0)
    {
        qWarning() << "切换软件模式：读取当前软件模式失败，err=" << r;
        emit switchSwModeDone(r, PiccoloDriver::SwMode::Unknown_SwMode);
        return;
    }

    PiccoloDriver::SwMode target = PiccoloDriver::SwMode::Unknown_SwMode;
    switch (current)
    {
    case PiccoloDriver::Bootloader:
        target = PiccoloDriver::Application;
        break;
    case PiccoloDriver::Application:
        target = PiccoloDriver::Bootloader;
        break;
    default:
        qWarning() << "切换软件模式失败：当前软件模式未知";
        emit switchSwModeDone(-30, PiccoloDriver::SwMode::Unknown_SwMode);
        return;
    }

    r = PiccoloDriver::set_sw_mode(m_cheetah, target);
    if (r != 0)
    {
        qWarning() << "设置软件模式失败：" << r;
        emit switchSwModeDone(r, target);
        return;
    }

    emit switchSwModeDone(r, target);
}

