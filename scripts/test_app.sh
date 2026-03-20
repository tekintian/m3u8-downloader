#!/bin/bash

# M3U8 Downloader 应用测试脚本

set -e

APP_PATH="dist/M3U8 Downloader.app"
EXECUTABLE="$APP_PATH/Contents/MacOS/M3U8 Downloader"

echo "🧪 开始测试 M3U8 Downloader..."
echo ""

# 检查应用是否存在
if [ ! -d "$APP_PATH" ]; then
    echo "❌ 应用不存在: $APP_PATH"
    echo "请先运行 ./build_macos.sh 打包应用"
    exit 1
fi

# 检查可执行文件
if [ ! -f "$EXECUTABLE" ]; then
    echo "❌ 可执行文件不存在: $EXECUTABLE"
    exit 1
fi

# 检查权限
echo "📋 检查文件权限..."
ls -lh "$EXECUTABLE"
echo ""

# 检查 Info.plist
echo "📋 检查 Info.plist..."
PLIST="$APP_PATH/Contents/Info.plist"
if [ -f "$PLIST" ]; then
    echo "✅ Info.plist 存在"
    /usr/libexec/PlistBuddy -c "Print" "$PLIST" | head -20
else
    echo "❌ Info.plist 不存在"
fi
echo ""

# 检查依赖
echo "📋 检查动态库依赖..."
otool -L "$EXECUTABLE" | grep -E "Qt|Python" || echo "未找到 Qt/Python 依赖"
echo ""

# 测试直接运行
echo "🚀 测试直接运行可执行文件（10秒后自动关闭）..."
timeout 10 "$EXECUTABLE" &
APP_PID=$!

# 等待应用启动
sleep 3

# 检查进程是否运行
if ps -p $APP_PID > /dev/null; then
    echo "✅ 应用进程运行中 (PID: $APP_PID)"
    
    # 查看进程信息
    ps -p $APP_PID -o pid,ppid,command
    
    # 等待超时
    wait $APP_PID 2>/dev/null || echo "⏱️  应用运行超时（正常）"
else
    echo "⚠️  应用进程已退出"
fi
echo ""

# 测试通过 open 命令启动
echo "🚀 测试通过 open 命令启动..."
echo "提示: 应用将在 5 秒后启动"
sleep 5
open "$APP_PATH"

echo ""
echo "✅ 测试完成！"
echo ""
echo "📝 查看应用日志:"
echo "   log stream --predicate 'process == \"M3U8 Downloader\"' --level debug"
echo ""
echo "🔍 查看进程:"
echo "   ps aux | grep 'M3U8 Downloader'"
echo ""
echo "🛑 停止应用:"
echo "   killall 'M3U8 Downloader'"
