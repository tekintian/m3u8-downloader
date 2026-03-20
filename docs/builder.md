# M3U8 Downloader 打包指南

## 生成 requirements.txt

~~~sh
# 从当前环境生成
pip freeze > requirements.txt

# 只生成项目依赖（推荐）
pip freeze | grep -E "PyQt5|aiohttp|m3u8|pycryptodome|urllib3|PyYAML|pyinstaller" > requirements.txt
~~~

1. **生成 requirements.txt**
   ```bash
   # 从当前环境生成
   pip freeze > requirements.txt
   
   # 只生成项目依赖（推荐）
   pip freeze | grep -E "PyQt5|aiohttp|m3u8|pycryptodome|urllib3|PyYAML|pyinstaller" > requirements.txt
   ```

2. **验证依赖**
   ```bash
   # 检查是否有冲突
   pip check
   
   # 安装到新环境测试
   pip install -r requirements.txt
   ```

3. **版本兼容性检查**
   ```bash
   # 查看依赖关系
   pip show aiohttp
   ```
   
## 📦 使用 PyInstaller 打包

### macOS/Linux

```bash
# 赋予执行权限
chmod +x build.sh

# 执行打包
./build.sh
```

### Windows

```cmd
build.bat
```

## 🎯 打包选项说明

### 单文件模式（推荐）
- **优点**: 只有一个可执行文件，分发方便
- **缺点**: 启动稍慢（需要解压临时文件）
- **配置**: 已在 `.spec` 文件中配置

### 目录模式
- **优点**: 启动快，易于调试
- **缺点**: 多个文件，分发需要打包整个目录
- **配置**: 修改 `.spec` 文件，删除 `exe` 部分的 `a.binaries` 和 `a.datas`

## 🔧 自定义配置

### 修改应用图标

**macOS**:
```spec
icon='assets/icon.icns'
```

**Windows**:
```spec
icon='assets/icon.ico'
```

### 修改应用名称

修改 `.spec` 文件中的 `name` 参数:
```spec
name='你的应用名称',
```

### 显示控制台（调试用）

修改 `.spec` 文件:
```spec
console=True,  # 显示控制台窗口
```

## 📋 打包后测试

1. **基本功能测试**
   - 启动应用
   - 输入 m3u8 链接
   - 测试下载功能

2. **依赖检查**
   - 确保所有功能正常
   - 检查日志输出

3. **跨平台测试**
   - 在目标系统上测试
   - 验证文件路径兼容性

## 🚀 分发建议

### macOS
- 创建 `.app` 包（脚本已自动完成）
- 使用 `codesign` 签名
- 上传到服务器或云存储

### Windows
- 使用 NSIS 或 Inno Setup 创建安装程序
- 添加数字签名
- 打包成 `.zip` 或 `.exe` 安装包

### Linux
- 创建 `.AppImage` 或 `.deb` 包
- 提供源码编译说明

## ⚠️ 常见问题

### 1. 打包后无法启动
- 检查 `hiddenimports` 是否包含所有依赖
- 查看错误日志
- 尝试 `console=True` 查看详细错误

### 2. 文件过大
- 使用 `UPX` 压缩（已启用）
- 排除不必要的库（已在 `excludes` 中配置）
- 考虑使用目录模式

### 3. 找不到资源文件
- 确保资源文件在 `datas` 中正确配置
- 检查路径是否正确

### 4. macOS 无法打开
- 右键点击 -> 打开（绕过 Gatekeeper）
- 使用 `xattr -d com.apple.quarantine` 移除隔离属性
- 进行代码签名

## 📚 参考资料

- [PyInstaller 官方文档](https://pyinstaller.org/)
- [PyQt5 打包指南](https://www.riverbankcomputing.com/static/Docs/PyQt5/)