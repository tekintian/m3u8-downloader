#!/bin/bash

# M3U8 Downloader 打包脚本
# 使用 PyInstaller 打包 PyQt5 应用（目录模式）

set -e

echo "🚀 开始打包 M3U8 Downloader..."
echo ""

# 激活虚拟环境
if [ -d ".venv" ]; then
    echo "📦 激活虚拟环境..."
    source .venv/bin/activate
fi

# 安装 PyInstaller
echo "📥 检查 PyInstaller..."
pip install pyinstaller > /dev/null 2>&1
echo "✅ PyInstaller 已就绪"
echo ""

# 清理之前的构建
echo "🧹 清理旧的构建文件..."
rm -rf build/ dist/
echo "✅ 清理完成"
echo ""

# 使用 spec 文件打包（COLLECT + BUNDLE 模式）
echo "🔨 开始打包（目录模式）..."
pyinstaller m3u8_downloader.spec --clean --log-level WARN
echo "✅ 打包完成"
echo ""

# 检查打包结果
if [ ! -d "dist/M3U8 Downloader.app" ]; then
    echo "❌ 打包失败！.app 未生成"
    exit 1
fi

echo "✅ 打包成功！"
echo ""
echo "📋 打包信息:"
echo "   - 应用包: dist/M3U8 Downloader.app"
echo "   - 可执行文件: dist/M3U8 Downloader.app/Contents/MacOS/M3U8 Downloader"
echo "   - 应用大小: $(du -sh 'dist/M3U8 Downloader.app' | cut -f1)"
echo "   - 资源目录: dist/M3U8 Downloader.app/Contents/MacOS/M3U8 Downloader/"
echo ""

# 验证关键文件
echo "🔍 验证文件完整性..."
if [ -f "dist/M3U8 Downloader.app/Contents/MacOS/M3U8 Downloader" ]; then
    echo "✅ 可执行文件存在"
else
    echo "❌ 可执行文件缺失"
    exit 1
fi

if [ -f "dist/M3U8 Downloader.app/Contents/Info.plist" ]; then
    echo "✅ Info.plist 存在"
else
    echo "❌ Info.plist 缺失"
    exit 1
fi

if [ -d "dist/M3U8 Downloader.app/Contents/MacOS/M3U8 Downloader/assets" ]; then
    echo "✅ 资源目录存在"
else
    echo "⚠️  资源目录可能缺失"
fi
echo ""

# 移除隔离属性（解决 Gatekeeper 问题）
echo "🔓 移除隔离属性..."
xattr -cr "dist/M3U8 Downloader.app" 2>/dev/null || echo "⚠️  无法移除隔离属性（可能已经移除）"
echo "✅ 完成"
echo ""

echo "=========================================="
echo "🎉 打包完成！"
echo "=========================================="
echo ""
echo "🚀 启动应用:"
echo "   open 'dist/M3U8 Downloader.app'"
echo ""
echo "📝 查看实时日志:"
echo "   log stream --predicate 'process == \"M3U8 Downloader\"' --level debug"
echo ""
echo "🔍 查看历史日志:"
echo "   log show --predicate 'process == \"M3U8 Downloader\"' --last 5m"
echo ""
