#include "CheetahTool.h"
#include <QtWidgets/QApplication>

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    CheetahTool window;
    window.show();
    return app.exec();
}
