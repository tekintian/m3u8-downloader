# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('assets/mpqr.jpg', 'assets'),  # 二维码图片
        ('assets/app.png', 'assets'),  # 应用图片
        ('assets/app.icns', 'assets'),  # macOS 图标
        ('assets/app.ico', 'assets'),  # Windows 图标
    ],
    hiddenimports=[
        'PyQt5.QtCore',
        'PyQt5.QtGui',
        'PyQt5.QtWidgets',
        'PyQt5.uic',
        'PyQt5.QtPrintSupport',
        'app_ui',
        'aiohttp',
        'm3u8',
        'Crypto.Cipher.AES',
        'Crypto.Util.Padding',
        'urllib3',
        'extractor',
        'extractor.base',
        'extractor.sdtlsc',
        'extractor.huyall',
        'extractor.zjdy1',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'pandas',
        'numpy',
        'scipy',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # 关键：排除二进制文件
    name='M3U8 Downloader',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='assets/app.icns',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='M3U8 Downloader',
)

app = BUNDLE(
    coll,
    name='M3U8 Downloader.app',
    icon='assets/app.icns',
    bundle_identifier='com.m3u8.downloader',
)
