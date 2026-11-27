#pragma once

#include <QObject>

#include "cheetah.h"
#include "PiccoloProtocol.h"
#include "PiccoloDriver.h" 

class SpiWorker : public QObject
{
    Q_OBJECT

public:
    explicit SpiWorker(QObject* parent = nullptr);
    ~SpiWorker();


public slots:
    // ---- 设备控制 ----
    void doOpen();
    void doClose();
    void doLaunch();
    void doStop();

    // ---- 读取操作 ----
    void doReadSwVersion();
    void doReadSwStatus();
    void doReadSwMode();
    void doReadMasterStatus();
    void doReadCalFormatVersion();
    void doReadCalDataVersion();
    void doReadDlpc120RtlVersion();
    void doReadAsicAppFlashData();
    void doReadAsicInitType();
    void doReadAsicBistResult();
    void doReadI2cClockRate();

    // ---- 设置操作 ----
    void doSwitchMasterStatus();
    void doSwitchSwMode();

signals:
    // ---- 设备控制结果 ----
    void openDone(int result);
    void closeDone(int result);
    void launchDone(int result);
    void stopDone(int result);

    // ---- 读取操作结果 ----
    void swVersionReady(int result, PiccoloDriver::SwVersion version);
    void swStatusReady(int result, PiccoloDriver::SwStatus status);
    void swModeReady(int result, PiccoloDriver::SwMode mode);
    void masterStatusReady(int result, PiccoloDriver::MasterStatus status); 
    void calFormatVersionReady(int result, PiccoloDriver::CalibrationFileFormat version);
    void calDataVersionReady(int result, PiccoloDriver::CalibrationDataVersion version);
    void dlpc120RtlVersionReady(int result, PiccoloDriver::Dlpc120RtlVersion version);
    void asicAppFlashDataReady(int result, PiccoloDriver::AsicAppFlashVersion version);
    void asicBistResultReady(int result, PiccoloDriver::AsicBistResult bist);
    void i2cClockRate(int result, PiccoloDriver::I2C_ClockRate clock);

    // ---- 设置操作结果 ----
    void switchMasterStatusDone(int result);
    void switchSwMode(int result);

private:
    Cheetah m_cheetah = 0;

    bool checkOpen() const;
};

