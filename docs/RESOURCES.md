# M3U8 Downloader 资源文件打包指南

## 📋 资源文件列表

| 文件 | 用途 | 格式 | 必需 |
|------|------|------|------|
| `assets/mpqr.jpg` | 二维码图片 | JPG | ✅ 是 |
| `assets/app.png` | 应用图片 | PNG | ✅ 是 |
| `assets/app.icns` | macOS 图标 | ICNS | ✅ 是 |
| `assets/app.ico` | Windows 图标 | ICO | ✅ 是 |

## 🔧 打包配置

### 1. PyInstaller 配置 (m3u8_downloader.spec)

```python
datas=[
    ('app.ui', '.'),  # UI 文件
    ('assets/mpqr.jpg', 'assets'),  # 二维码图片
    ('assets/app.png', 'assets'),  # 应用图片
    ('assets/app.icns', 'assets'),  # macOS 图标
    ('assets/app.ico', 'assets'),  # Windows 图标
],
```

### 2. 资源路径处理 (app.py)

```python
import os
import sys

def get_resource_path(relative_path):
    """获取资源文件的绝对路径"""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(".")
    
    return os.path.join(base_path, relative_path)

# 使用示例
qr_image_path = get_resource_path("assets/mpqr.jpg")
pixmap = QtGui.QPixmap(qr_image_path)
```

### 3. macOS 应用包配置

打包脚本会自动复制资源文件到：
```
M3U8 Downloader.app/Contents/Resources/assets/
├── mpqr.jpg
├── app.png
├── app.icns
└── app.ico
```

## 📦 打包流程

### 1. 验证资源文件
```bash
chmod +x verify_resources.sh
./verify_resources.sh
```

### 2. 打包应用
```bash
# macOS
./build_macos.sh

# Windows
build_windows.bat

# 跨平台
./build.sh
```

### 3. 测试打包结果
```bash
# macOS
open "dist/M3U8 Downloader.app"

# 检查资源文件
ls -lh "dist/M3U8 Downloader.app/Contents/Resources/assets/"
```

## 🔍 资源文件使用

### 在代码中使用资源文件

```python
# 正确方式 - 使用 get_resource_path
qr_image_path = get_resource_path("assets/mpqr.jpg")
pixmap = QtGui.QPixmap(qr_image_path)

# 错误方式 - 直接使用相对路径（打包后会失败）
qr_image_path = "assets/mpqr.jpg"  # ❌ 打包后找不到
```

### 加载图片资源

```python
def _setup_mpqr_image(self):
    """设置二维码图片"""
    qr_image_path = get_resource_path("assets/mpqr.jpg")
    if os.path.exists(qr_image_path):
        pixmap = QtGui.QPixmap(qr_image_path)
        if not pixmap.isNull():
            scaled_pixmap = pixmap.scaled(
                self.mpQrLabel.size(),
                QtCore.Qt.KeepAspectRatio,
                QtCore.Qt.SmoothTransformation
            )
            self.mpQrLabel.setPixmap(scaled_pixmap)
```

## ⚠️ 常见问题

### 1. 资源文件找不到

**问题**: 打包后应用无法加载图片

**解决方案**:
- 确保在 `m3u8_downloader.spec` 中配置了 `datas`
- 使用 `get_resource_path()` 函数获取路径
- 检查资源文件是否在正确的目录

### 2. 图片不显示

**问题**: 应用运行但图片不显示

**解决方案**:
```python
# 添加调试信息
qr_image_path = get_resource_path("assets/mpqr.jpg")
print(f"图片路径: {qr_image_path}")
print(f"文件存在: {os.path.exists(qr_image_path)}")

pixmap = QtGui.QPixmap(qr_image_path)
print(f"图片加载: {'成功' if not pixmap.isNull() else '失败'}")
```

### 3. 打包后文件过大

**问题**: 打包后的应用体积过大

**解决方案**:
- 压缩图片文件
- 使用适当的图片格式
- 移除不必要的资源文件

### 4. 资源文件路径错误

**问题**: 开发环境正常，打包后失败

**解决方案**:
```python
# 使用 get_resource_path 处理所有资源文件
qr_image_path = get_resource_path("assets/mpqr.jpg")
app_image_path = get_resource_path("assets/app.png")
```

## 📊 资源文件最佳实践

### 1. 目录结构
```
project/
├── assets/
│   ├── mpqr.jpg
│   ├── app.png
│   ├── app.icns
│   └── app.ico
├── app.py
├── m3u8_downloader.spec
└── build_macos.sh
```

### 2. 文件命名规范
- 使用小写字母
- 使用下划线分隔
- 包含文件扩展名
- 避免特殊字符

### 3. 图片优化
- 压缩图片大小
- 使用合适的格式
- 提供多种尺寸
- 优化透明度

### 4. 版本控制
- 提交资源文件到 Git
- 使用 `.gitignore` 排除临时文件
- 记录资源文件变更

## 🧪 测试检查清单

- [ ] 资源文件存在于 `assets/` 目录
- [ ] 资源文件在 `m3u8_downloader.spec` 中配置
- [ ] 代码中使用 `get_resource_path()` 获取路径
- [ ] 开发环境能正常加载资源
- [ ] 打包后资源文件在正确位置
- [ ] 打包后应用能正常显示资源
- [ ] 图片显示清晰且无变形
- [ ] 点击事件正常工作

## 📚 参考资料

- [PyInstaller Data Files](https://pyinstaller.org/en/stable/spec-files.html#adding-data-files)
- [PyQt5 QPixmap Documentation](https://doc.qt.io/qt-5/qpixmap.html)
- [macOS App Bundle Structure](https://developer.apple.com/library/archive/documentation/CoreFoundation/Conceptual/CFBundles/)
```

## 📝 总结

现在你的资源文件已经配置好了！主要改动包括：

### ✅ 已完成的配置

1. **PyInstaller 配置** - 在 `datas` 中添加了所有资源文件
2. **资源路径处理** - 添加了 `get_resource_path()` 函数
3. **代码更新** - 使用正确的资源路径加载图片
4. **macOS 打包** - 自动复制资源文件到应用包
5. **验证脚本** - 检查资源文件是否正确打包

### 🎯 使用方法

```bash
# 1. 验证资源文件
./verify_resources.sh

# 2. 打包应用
./build_macos.sh

# 3. 测试应用
open "dist/M3U8 Downloader.app"
```

### 📋 关键点

- ✅ 资源文件必须在 `m3u8_downloader.spec` 的 `datas` 中配置
- ✅ 代码中使用 `get_resource_path()` 获取路径
- ✅ 打包后资源文件在 `M3U8 Downloader.app/Contents/Resources/assets/`
- ✅ 开发环境和打包环境都能正常工作

现在打包后的应用会包含所有资源文件，图片可以正常显示！🎉
        