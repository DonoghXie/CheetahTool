#pragma once

#include <QtWidgets/QMainWindow>
#include <QDateTime>
#include <QByteArray>
#include <QString>

#include "ui_CheetahTool.h"
#include "cheetah.h"
#include "PiccoloProtocol.h"
#include "PiccoloDriver.h"

// ============================= 主窗口类 =============================

class CheetahTool : public QMainWindow
{
    Q_OBJECT

public:
    CheetahTool(QWidget* parent = nullptr);
    ~CheetahTool();

private slots:
    // 设备控制
    void on_btnOpen_clicked();
    void on_btnDeviceInfo_clicked();
    void on_btnLaunch_clicked();
    void on_btnStop_clicked();

    // 日志
    void on_btnLogClear_clicked();

    // 系统信息
    void on_btnSwVer_clicked();
    void on_btnSwStatus_clicked();
    void on_btnSwMode_clicked();
    void on_btnMasterOnOffStatus_clicked();
    void on_btnCalFormatVer_clicked();
    void on_btnDLPC120RTLVersion_clicked();
    void on_btnFlashData_clicked();
    void on_btnASICInitType_clicked();
    void on_btnMaster_clicked();
    void on_btnAsicBistRes_clicked();
    void on_btnI2CClockRate_clicked();
    void on_btnCalDataVersion_clicked();
    void on_btnSwitchMode_clicked();

private:
    // ---- 设备开关 ----
    bool onOpenCheetah();
    bool onCloseCheetah();

    // ---- 状态刷新 ----
    void updateBtnStatus();
    void sw_mode_update();
    void master_status_update();

    // ---- 日志 ----
    static void messageHandler(QtMsgType type, const QMessageLogContext& context, const QString& msg);

    // ---- 成员变量 ----
    Ui::CheetahToolClass ui;
    Cheetah m_cheetahHandle = 0;

    static CheetahTool* s_instance;

    bool m_isOpen = false;
    bool m_islaunched = false;
    bool m_isBootloaderMode = false;
    bool m_masterIsON = true;
    bool m_busy = false;
};
