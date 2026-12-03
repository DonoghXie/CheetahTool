#pragma once

#include <QObject>
#include <QMetaType> 

#include "cheetah.h"
#include "PiccoloProtocol.h"
#include "PiccoloDriver.h" 

Q_DECLARE_METATYPE(CheetahVersion)

Q_DECLARE_METATYPE(PiccoloDriver::SwVersion)
Q_DECLARE_METATYPE(PiccoloDriver::SwStatus)
Q_DECLARE_METATYPE(PiccoloDriver::SwMode)
Q_DECLARE_METATYPE(PiccoloDriver::MasterStatus)
Q_DECLARE_METATYPE(PiccoloDriver::Dlpc120RtlVersion)
Q_DECLARE_METATYPE(PiccoloDriver::CalibrationFileFormat)
Q_DECLARE_METATYPE(PiccoloDriver::AsicAppFlashVersion)
Q_DECLARE_METATYPE(PiccoloDriver::AsicBistResult)
Q_DECLARE_METATYPE(PiccoloDriver::AsicInitType)
Q_DECLARE_METATYPE(PiccoloDriver::CalibrationDataVersion)
Q_DECLARE_METATYPE(PiccoloDriver::I2c_ClockRate)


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
    void doReadCheetahVersion();

    void doReadSwVersion();
    void doReadSwStatus();
    void doReadSwMode();
    void doReadMasterStatus();
    void doReadCalFormatVersion();
    void doReadCalDataVersion();
    void doReadDlpc120RtlVersion();
    void doReadAsicAppFlashDataVersion();
    void doReadAsicInitType();
    void doReadAsicBistResult();
    void doReadI2cClockRate();

    // ---- 设置操作 ----
    void doSwitchMasterStatus();
    void doSwitchSwMode();

signals:
    // ---- 设备控制结果 ----
    void openDone(int result);
    void closeDone();
    void launchDone(int result);
    void stopDone();

    // ---- 读取操作结果 ----
    void cheetahVersionReady(int result, CheetahVersion version);

    void swVersionReady(int result, PiccoloDriver::SwVersion version);
    void swStatusReady(int result, PiccoloDriver::SwStatus status);
    void swModeReady(int result, PiccoloDriver::SwMode mode);
    void masterStatusReady(int result, PiccoloDriver::MasterStatus status); 
    void calFormatVersionReady(int result, PiccoloDriver::CalibrationFileFormat version);
    void calDataVersionReady(int result, PiccoloDriver::CalibrationDataVersion version);
    void dlpc120RtlVersionReady(int result, PiccoloDriver::Dlpc120RtlVersion version);
    void asicAppFlashDataVersionReady(int result, PiccoloDriver::AsicAppFlashVersion version);
    void asicBistResultReady(int result, PiccoloDriver::AsicBistResult bist);
    void asicInitTypeReady(int result, PiccoloDriver::AsicInitType type);
    void i2cClockRateReady(int result, PiccoloDriver::I2c_ClockRate clock);

    // ---- 设置操作结果 ----
    void switchMasterStatusDone(int result, PiccoloDriver::MasterStatus status);
    void switchSwModeDone(int result, PiccoloDriver::SwMode mode);

private:
    Cheetah m_cheetah = 0;

    bool checkOpen() const;
};

