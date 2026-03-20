#!/bin/bash

# M3U8 Downloader 调试脚本

APP_PATH="dist/M3U8 Downloader.app"
EXECUTABLE="$APP_PATH/Contents/MacOS/M3U8 Downloader"

echo "🐛 启动调试模式..."
echo ""

# 检查应用是否存在
if [ ! -f "$EXECUTABLE" ]; then
    echo "❌ 可执行文件不存在: $EXECUTABLE"
    exit 1
fi

# 设置调试环境变量
export QT_DEBUG_PLUGINS=1
export QT_LOGGING_RULES="*.debug=true"
export PYTHONVERBOSE=1

# 启动应用并显示输出
echo "📝 应用输出:"
echo "----------------------------------------"
"$EXECUTABLE" 2>&1
echo "----------------------------------------"
