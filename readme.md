# M3U8 下载器

高性能的 M3U8 视频下载器，支持多站点、批量下载、断点续传、智能识别等功能。

## ✨ 功能特性

- 🚀 **高性能下载** - 异步并发下载，支持自定义并发数
- 🎯 **智能识别** - 自动识别 URL 类型（单个视频/播放列表/m3u8地址）
- 🔄 **断点续传** - 支持中断后继续下载
- 🌐 **多站点支持** - 插件化架构，轻松添加新站点
- 📦 **批量下载** - 支持批量下载播放列表
- 🔐 **加密支持** - 自动处理 AES-128-CBC 加密视频
- 📁 **智能命名** - 自动生成规范的文件名
- ⚡ **零 FFmpeg 依赖** - 纯 Python 实现，无需安装 FFmpeg
- 💾 **临时文件管理** - 可选保留临时分片文件

## 📦 安装

### 依赖安装

```bash
pip install aiohttp m3u8 pycryptodome urllib3
```

### 依赖说明

- `aiohttp` - 异步 HTTP 客户端
- `m3u8` - M3U8 播放列表解析
- `pycryptodome` - AES 解密
- `urllib3` - SSL 验证

## 🚀 使用方法

### 1. 智能下载器

智能下载器会自动识别 URL 类型并选择合适的下载模式。

#### 直接下载 m3u8

```bash
python download_m3u8.py "https://1080p.huyall.com/play/egJLLEGd/index.m3u8"
```

#### 命令行参数

```bash
python download_m3u8.py <URL> [选项]

选项:
  --output-dir DIR      输出目录（默认：download）
  --threads N           并发下载数（默认：8）
  --no-verify          禁用 SSL 验证
  --overwrite           强制覆盖输出文件
  --strict              严格模式：所有分片必须成功
  --keep-temp-files     保留临时 ts 分片文件
```

### 2. 基础下载器

直接下载 m3u8 播放列表。

```bash
python download_m3u8.py "https://example.com/playlist.m3u8" [output.ts] [选项]

选项:
  --no-verify          禁用 SSL 验证
  --threads N           并发下载数（默认：8）
  --overwrite           强制覆盖输出文件
  --strict              严格模式：所有分片必须成功
```

### 3. 批量下载器

使用配置文件批量下载多个视频。

```bash
python batch_downloader.py --config config/tasks.yaml --max-concurrent 3

选项:
  --config PATH        配置文件路径（默认：config/tasks.yaml）
  --max-concurrent N   最大并发下载数（默认：3）
  --list-extractors   列出所有支持的站点
```

## 📁 文件命名规则

### 批量下载（播放列表）

```
download/剧名/
├── 第01集.ts
├── 第02集.ts
├── 第03集.ts
└── ...
```

### 单个下载

```
download/剧名_第01集.ts
```

### m3u8 直接下载

```
download/output_9c7cfeb6.ts  # 使用 URL 的 MD5 命名
```

## ⚙️ 配置说明

### 批量下载配置文件

创建 `config/tasks.yaml`：

```yaml
tasks:
  - url: "https://1080p.huyall.com/play/egJLLEGd/index.m3u8"
    options:
      threads: 8
```

### 临时文件管理

- **默认行为**：合并成功后自动删除临时分片文件
- **保留临时文件**：使用 `--keep-temp-files` 参数
- **失败时强制保留**：有分片下载失败时，自动保留临时文件便于断点续传

## 🏗️ 项目架构

```
m3u8-download/
├── download_m3u8.py          # M3u8下载器
├── batch_downloader.py         # 批量下载器
├── config/                     # 配置目录
│   └── tasks.yaml            # 批量任务配置
└── download/                   # 下载目录（自动创建）
```

### 核心模块

- **M3U8Downloader** - 基础下载器，支持加密、断点续传

- **BatchDownloader** - 批量下载器，支持配置文件

  

## 📄 许可证

MIT License

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📮 联系方式

网址：https://ai.tekin.cn

EMail: tekintian@gmail.com  QQ:932256355



如有问题或建议，请提交 Issue。
