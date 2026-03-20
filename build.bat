@echo off
REM M3U8 Downloader Windows 打包脚本

echo 🚀 开始打包 M3U8 Downloader...

REM 激活虚拟环境
if exist ".venv\Scripts\activate.bat" (
    echo 📦 激活虚拟环境...
    call .venv\Scripts\activate.bat
)

REM 安装 PyInstaller
echo 📥 安装 PyInstaller...
pip install pyinstaller

REM 清理之前的构建
echo 🧹 清理旧的构建文件...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

REM 使用 spec 文件打包
echo 🔨 开始打包...
pyinstaller m3u8_downloader.spec --clean

REM 检查打包结果
if exist "dist\M3U8 Downloader.exe" (
    echo ✅ 打包成功！
    echo 📁 可执行文件位置: dist\M3U8 Downloader.exe
) else (
    echo ❌ 打包失败！
    exit /b 1
)

echo 🎉 打包完成！
pause