#pragma once

#include <QtWidgets/QMainWindow>
#include <QDateTime>
#include <QByteArray>
#include <QString>
#include <QThread>

#include "ui_CheetahTool.h"
#include "PiccoloDriver.h"

class SpiWorker;   // 前向声明

// ============================= 主窗口类 =============================

class CheetahTool : public QMainWindow
{
    Q_OBJECT

public:
    CheetahTool(QWidget* parent = nullptr);
    ~CheetahTool();

signals:
    void reqOpen();
    void reqClose();
    void reqDeviceInfo();
    void reqLanuch();
    void reqStop();

    void reqReadSwVer();
    void reqReadSwStatus();
    void reqReadSwMode();
    void reqReadMasterStatus();
    void reqReadCalFormatVer();
    void reqReadCalDataVersion();
    void reqReadDlpc120RtlVer();
    void reqReadAsicAppFlashDataVer();
    void reqReadAsicInitType();
    void reqReadAsicBistResult();
    void reqReadI2cClockRate();
    
    void reqSwitchMasterStatus(int setting);
    void reqSwitchSwMode(int target);

private slots:
    // 设备控制
    void on_btnOpen_clicked();
    void on_btnDeviceInfo_clicked();
    void on_btnLaunch_clicked();
    void on_btnStop_clicked();

    // 系统信息
    void on_btnSwVer_clicked();
    void on_btnSwStatus_clicked();
    void on_btnSwMode_clicked();
    void on_btnMasterStatus_clicked();
    void on_btnCalFormatVer_clicked();
    void on_btnCalDataVersion_clicked();
    void on_btnDlpc120RtlVersion_clicked();
    void on_btnAsicAppFlashData_clicked();
    void on_btnAsicInitType_clicked();
    void on_btnAsicBistRes_clicked();
    void on_btnI2cClockRate_clicked();
    
    void on_btnSwitchMasterStatus_clicked();
    void on_btnSwitchMode_clicked();

    // 日志
    void on_btnLogClear_clicked();

    // 设备控制结果槽
    void onOpenDone(int result);
    void onCloseDone();
    void onLaunchDone(int result);
    void onStopDone();

    // 业务结果槽
    void onCheetahVersionReady(int result, CheetahVersion version);

    void onSwVersionReady(int result, PiccoloDriver::SwVersion version);
    void onSwStatusReady(int result, PiccoloDriver::SwStatus status);
    void onSwModeReady(int result, PiccoloDriver::SwMode mode);
    void onMasterStatusReady(int result, PiccoloDriver::MasterStatus status);
    void onCalFormatVersionReady(int result, PiccoloDriver::CalibrationFileFormat version);
    void onCalDataVersionReady(int result, PiccoloDriver::CalibrationDataVersion version);
    void onDlpc120RtlVersionReady(int result, PiccoloDriver::Dlpc120RtlVersion version);
    void onAsicAppFlashDataVersionReady(int result, PiccoloDriver::AsicAppFlashVersion version);
    void onAsicBistResultReady(int result, PiccoloDriver::AsicBistResult bist);
    void onAsicInitTypeReady(int result, PiccoloDriver::AsicInitType type);
    void onI2cClockRateReady(int result, PiccoloDriver::I2c_ClockRate clock);

    void onSwitchMasterStatusDone(int result, PiccoloDriver::MasterStatus status);
    void onSwitchSwModeDone(int result, PiccoloDriver::SwMode mode);

    // ---- 状态刷新 ----
    void updateBtnStatus();


private:

    // ---- 成员变量 ----
    Ui::CheetahToolClass ui;

    bool m_isOpen           = false;
    bool m_islaunched       = false;
    bool m_isBootloaderMode = false;
    bool m_masterIsON       = false;
    bool m_busy             = false;

    // ---- 线程 ----
    QThread*    m_spiThread = nullptr;
    SpiWorker*  m_spiWorker = nullptr;

    // ---- 辅助 ----
    void setBusy(bool busy);

    // ---- 日志 ----
    static CheetahTool* s_instance;
    static void messageHandler(QtMsgType type,
        const QMessageLogContext& context, const QString& msg);

};
