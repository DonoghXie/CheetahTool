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
    emit closeDone(0);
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
        CH_SPI_BITORDER_MSB, 0x00) < 0) {
        emit launchDone(-3);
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
    emit stopDone(0);
}

void SpiWorker::doReadSwVersion()
{
    PiccoloDriver::SwVersion ver;

    if (!checkOpen())
    {
        emit swVersionReady(-1, ver);
        return;
    }

    int r = PiccoloDriver::read_sw_version(m_cheetah, ver);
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
    PiccoloDriver::SwMode mode = PiccoloDriver::SwMode::Unknown;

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
    PiccoloDriver::MasterStatus status = PiccoloDriver::MasterStatus::Unknown;

    if (!checkOpen())
    {
        emit masterStatusReady(-1, status);
        return;
    }

    int r = PiccoloDriver::read_master_onoff_status(m_cheetah, status);
    emit masterStatusReady(r, status);
}
