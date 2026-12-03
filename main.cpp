#include "CheetahTool.h"
#include "doSpiWorker.h"

#include <QtWidgets/QApplication>
#include <QMetaType>


int main(int argc, char *argv[])
{
    QApplication app(argc, argv);

    qRegisterMetaType<CheetahVersion>("CheetahVersion");

    qRegisterMetaType<PiccoloDriver::SwVersion>("PiccoloDriver::SwVersion");
    qRegisterMetaType<PiccoloDriver::SwStatus>("PiccoloDriver::SwStatus");
    qRegisterMetaType<PiccoloDriver::SwMode>("PiccoloDriver::SwMode");
    qRegisterMetaType<PiccoloDriver::MasterStatus>("PiccoloDriver::MasterStatus");
    qRegisterMetaType<PiccoloDriver::Dlpc120RtlVersion>("PiccoloDriver::Dlpc120RtlVersion");
    qRegisterMetaType<PiccoloDriver::CalibrationFileFormat>("PiccoloDriver::CalibrationFileFormat");
    qRegisterMetaType<PiccoloDriver::AsicAppFlashVersion>("PiccoloDriver::AsicAppFlashVersion");
    qRegisterMetaType<PiccoloDriver::AsicBistResult>("PiccoloDriver::AsicBistResult");
    qRegisterMetaType<PiccoloDriver::AsicInitType>("PiccoloDriver::AsicInitType");
    qRegisterMetaType<PiccoloDriver::CalibrationDataVersion>("PiccoloDriver::CalibrationDataVersion");
    qRegisterMetaType<PiccoloDriver::I2c_ClockRate>("PiccoloDriver::I2c_ClockRate");

    CheetahTool window;
    window.show();
    return app.exec();
}
