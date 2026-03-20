#!/bin/bash
# ui启动运行脚本
# 编译ui文件
pyuic5 -o app_ui.py app.ui

# 编译资源文件
# pyrcc5 -o resources_rc.py resources.qrc

# 运行应用
python3 app.py

