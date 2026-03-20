# app.py
import sys
import os
import asyncio
from pathlib import Path
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtCore import QThread, pyqtSignal
from app_ui import Ui_MainWindow
from smart_downloader import SmartDownloader


def get_resource_path(relative_path):
    """获取资源文件的绝对路径
    
    支持三种环境:
    1. 开发环境: 使用相对路径
    2. PyInstaller 单文件打包: 使用 sys._MEIPASS
    3. macOS .app 打包: 使用 Resources/assets/
    
    Args:
        relative_path: 相对于项目根目录的路径
        
    Returns:
        资源文件的绝对路径
    """
     # 检测是否在 .app 环境中
    if hasattr(sys, 'frozen') and hasattr(sys, '_MEIPASS'):
        # PyInstaller 打包环境
        
        # 检查是否在 .app 包中
        app_path = os.path.dirname(os.path.abspath(sys.executable))
        if '.app' in app_path:
            # .app 环境: 资源文件在 Resources/assets/ 中
            # 例如: /path/to/M3U8 Downloader.app/Contents/MacOS/M3U8 Downloader
            # 资源路径: /path/to/M3U8 Downloader.app/Contents/Resources/assets/
            contents_dir = os.path.dirname(app_path)  # Contents
            resources_dir = os.path.join(contents_dir, 'Resources', 'assets')
            full_path = os.path.join(resources_dir, os.path.basename(relative_path))
            print(f"[资源路径] .app 环境: {full_path}")
        else:
            # 单文件打包: 资源文件在 sys._MEIPASS 中
            base_path = sys._MEIPASS
            full_path = os.path.join(base_path, relative_path)
            print(f"[资源路径] PyInstaller 单文件: {full_path}")
    else:
        # 开发环境
        base_path = os.path.abspath(".")
        full_path = os.path.join(base_path, relative_path)
        print(f"[资源路径] 开发环境: {full_path}")
    
    print(f"[资源路径] 完整路径: {full_path}")
    print(f"[资源路径] 文件存在: {os.path.exists(full_path)}")
    
    return full_path


class DownloadThread(QThread):
    """下载线程"""
    log_signal = pyqtSignal(str)  # 日志信号
    progress_signal = pyqtSignal(int, int, int, int, float, int)  # 进度信号：当前, 总数, 成功数, 失败数, 速度, 剩余时间
    episode_info_signal = pyqtSignal(int, int)  # 集数信息信号：总集数, 当前集数
    finished_signal = pyqtSignal(bool, str)  # 完成信号：是否成功, 消息
    
    def __init__(self, url: str, output_dir: str = "download", 
                 threads: int = 8, no_verify: bool = False,
                 overwrite: bool = False, strict: bool = False,
                 keep_temp_files: bool = False, split_encrypted: bool = False):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.threads = threads
        self.no_verify = no_verify
        self.overwrite = overwrite
        self.strict = strict
        self.keep_temp_files = keep_temp_files
        self.split_encrypted = split_encrypted
        self.is_running = True
        
        # 进度统计
        self.start_time = None
        self.last_update_time = None
        self.last_current = 0
        self.total_episodes = 1
        self.current_episode = 1
    
    def run(self):
        """运行下载任务"""
        import time
        self.start_time = time.time()
        self.last_update_time = self.start_time
        
        try:
            # 创建事件循环
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # 创建下载器
            downloader = SmartDownloader(
                self.url,
                output_dir=self.output_dir,
                threads=self.threads,
                no_verify=self.no_verify,
                overwrite=self.overwrite,
                strict=self.strict,
                keep_temp_files=self.keep_temp_files,
                split_encrypted=self.split_encrypted
            )
            
            # 重定向输出到信号
            self._redirect_output(downloader)
            
            # 运行下载
            loop.run_until_complete(downloader.download())
            
            self.finished_signal.emit(True, "下载完成")
            
        except Exception as e:
            self.log_signal.emit(f"❌ 下载失败: {str(e)}")
            self.finished_signal.emit(False, str(e))
        finally:
            loop.close()
    
    def _redirect_output(self, downloader):
        """重定向输出到信号"""
        import builtins
        import time
        import re
        
        original_print = builtins.print
        
        def custom_print(*args, **kwargs):
            message = ' '.join(str(arg) for arg in args)
            self.log_signal.emit(message)
            original_print(*args, **kwargs)
            
            # 解析进度信息
            # 示例: "📺 共 24 集" 或 "📺 [1/24] 下载: 第1集"
            if '共' in message and '集' in message:
                match = re.search(r'共\s*(\d+)\s*集', message)
                if match:
                    self.total_episodes = int(match.group(1))
                    self.episode_info_signal.emit(self.total_episodes, 1)
            
            # 解析当前集数
            # 示例: "📺 [1/24] 下载: 第1集"
            if '[' in message and ']' in message:
                match = re.search(r'\[(\d+)/(\d+)\]', message)
                if match:
                    self.current_episode = int(match.group(1))
                    self.episode_info_signal.emit(self.total_episodes, self.current_episode)
            
            # 解析分片进度
            # 示例: "📊 进度: 58/9421 (1%) | 成功: 196 | 失败: 0 | 速度: 3.1 分片/秒 | 剩余: 3028秒"
            if '进度:' in message and '/' in message and '%' in message:
                # 匹配 "进度: 58/9421 (1%)" 格式
                match = re.search(r'进度:\s*(\d+)/(\d+)\s*\((\d+)%\)', message)
                if match:
                    current = int(match.group(1))
                    total = int(match.group(2))
                    progress = int(match.group(3))
                    
                    # 提取成功数和失败数
                    success_match = re.search(r'成功:\s*(\d+)', message)
                    failed_match = re.search(r'失败:\s*(\d+)', message)
                    success = int(success_match.group(1)) if success_match else 0
                    failed = int(failed_match.group(1)) if failed_match else 0
                    
                    # 提取速度
                    speed_match = re.search(r'速度:\s*([\d.]+)\s*分片', message)
                    speed = float(speed_match.group(1)) if speed_match else 0
                    
                    # 提取剩余时间
                    remaining_match = re.search(r'剩余:\s*(\d+)\s*秒', message)
                    remaining = int(remaining_match.group(1)) if remaining_match else 0
                    
                    # 计算速度和剩余时间
                    now = time.time()
                    elapsed = now - self.last_update_time
                    
                    if elapsed > 0.5:  # 每0.5秒更新一次
                        self.progress_signal.emit(current, total, success, failed, speed, int(remaining))
                        
                        self.last_update_time = now
                        self.last_current = current
        
        builtins.print = custom_print
    
    def stop(self):
        """停止下载"""
        self.is_running = False
        
        # 优雅地停止事件循环
        try:
            loop = asyncio.get_event_loop()
            if loop and loop.is_running():
                # 取消所有任务
                for task in asyncio.all_tasks(loop):
                    if not task.done():
                        task.cancel()
                
                # 使用 call_soon_threadsafe 安全地停止事件循环
                loop.call_soon_threadsafe(loop.stop)
        except Exception:
            pass


class MainWindow(QtWidgets.QMainWindow, Ui_MainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        self.download_thread = None
        self.is_downloading = False

        # 下载设置（默认值）
        self.download_settings = {
            'threads': 8,
            'no_verify': False,
            'overwrite': False,
            'strict': False,
            'keep_temp_files': False,
            'split_encrypted': False
        }

        # 设置默认下载目录到用户目录
        self._set_default_output_dir()

        # 设置样式
        self._setup_ui()
        self._connect_signals()
    
    def closeEvent(self, event):
        """窗口关闭事件处理"""
        print("[M3U8 Downloader] 窗口关闭事件触发")

        # 如果正在下载，询问用户
        if self.is_downloading and self.download_thread and self.download_thread.isRunning():
            reply = QtWidgets.QMessageBox.question(
                self,
                '确认退出',
                '正在下载中，确定要退出吗？',
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No
            )

            if reply == QtWidgets.QMessageBox.Yes:
                # 停止下载
                print("[M3U8 Downloader] 停止下载线程...")
                self.stop_download()
                self._cleanup_and_exit(event)
            else:
                event.ignore()
        else:
            # 直接关闭
            print("[M3U8 Downloader] 关闭应用")
            self._cleanup_and_exit(event)

    def _cleanup_and_exit(self, event):
        """清理资源并退出"""
        # 停止任何仍在运行的线程
        if self.download_thread and self.download_thread.isRunning():
            self.download_thread.stop()
            self.download_thread.wait(1000)

        # 关闭事件循环并退出
        QtWidgets.QApplication.instance().quit()
        event.accept()
    
    def _setup_ui(self):
        """设置UI"""
        # 设置日志样式
        self.downLog.setStyleSheet("""
            QTextBrowser {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                font-family: 'Courier New', monospace;
                font-size: 12px;
            }
        """)
        
        # 设置按钮样式
        self.downloadBtn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        
        self.stopBtn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:pressed {
                background-color: #b71c1c;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        
        self.browseBtn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 16px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        
        # 设置输入框样式
        self.urlInput.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #4CAF50;
            }
        """)
        
        self.outputDir.setStyleSheet("""
            QLineEdit {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #2196F3;
            }
        """)
        
        # 设置progressLabel样式
        self.progressLabel.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                color: #333;
                padding: 5px;
            }
        """)
        
        # 默认隐藏progressLabel
        self.progressLabel.setVisible(False)
        
        # 默认隐藏日志
        self.downLog.setVisible(True)
        
        # 设置logoLabel的图片和点击事件
        self._setup_logo_image()
        self.logoLabel.setCursor(QtCore.Qt.PointingHandCursor)
        self.logoLabel.mousePressEvent = lambda event: self.open_website("https://ai.tekin.cn/?ref=logo&app=m3u8-download")
        
        # 设置二维码图片
        self._setup_mpqr_image()
        
        # 设置mytoolBtn的点击事件
        self.mytoolBtn.setToolTip("点击联系我们")
        self.mytoolBtn.setCursor(QtCore.Qt.PointingHandCursor)
        self.mytoolBtn.clicked.connect(lambda: self.open_website("https://ai.tekin.cn/contactus.html?ref=m3u8-download"))

    def _set_default_output_dir(self):
        """设置默认下载目录到用户目录"""
        import os
        # 获取用户主目录
        home_dir = Path.home()
        # 使用 Downloads/M3U8 作为默认目录
        default_dir = home_dir / "Downloads" / "M3U8"
        try:
            # 尝试创建目录（如果不存在）
            default_dir.mkdir(parents=True, exist_ok=True)
            self.outputDir.setText(str(default_dir))
            print(f"[默认目录] 设置成功: {default_dir}")
        except Exception as e:
            print(f"[默认目录] 创建失败，使用备选方案: {e}")
            # 如果创建失败，使用临时目录
            import tempfile
            temp_dir = Path(tempfile.gettempdir()) / "M3U8"
            try:
                temp_dir.mkdir(parents=True, exist_ok=True)
                self.outputDir.setText(str(temp_dir))
                print(f"[默认目录] 使用临时目录: {temp_dir}")
            except Exception:
                # 最后的备选：使用当前目录
                self.outputDir.setText(os.path.abspath("download"))
                print(f"[默认目录] 使用当前目录: {os.path.abspath('download')}")
    
    def _setup_logo_image(self):
        """设置Logo图片"""
        logo_image_path = get_resource_path("assets/app.png")
        if os.path.exists(logo_image_path):
            pixmap = QtGui.QPixmap(logo_image_path)
            if not pixmap.isNull():
                scaled_pixmap = pixmap.scaled(
                    self.logoLabel.size(),
                    QtCore.Qt.KeepAspectRatio,
                    QtCore.Qt.SmoothTransformation
                )
                self.logoLabel.setPixmap(scaled_pixmap)
                self.logoLabel.setAlignment(QtCore.Qt.AlignCenter)
                print(f"[Logo] 图片加载成功: {logo_image_path}")
            else:
                self.logoLabel.setText("Logo图片加载失败")
                print(f"[Logo] 图片加载失败: {logo_image_path}")
        else:
            self.logoLabel.setText("Logo图片不存在")
            print(f"[Logo] 图片不存在: {logo_image_path}")
    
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
                self.mpQrLabel.setAlignment(QtCore.Qt.AlignCenter)
                # 点击二维码打开 自定义网站 （例如：https://www.baidu.com）
                self.mpQrLabel.setCursor(QtCore.Qt.PointingHandCursor)
                self.mpQrLabel.mousePressEvent = lambda event: self.open_website("https://ai.tekin.cn/?ref=mpqr&app=m3u8-download")
                print(f"[二维码] 图片加载成功: {qr_image_path}")
                
            else:
                self.mpQrLabel.setText("二维码图片加载失败")
                print(f"[二维码] 图片加载失败: {qr_image_path}")
        else:
            self.mpQrLabel.setText("二维码图片不存在")
    
    def _connect_signals(self):
        """连接信号"""
        self.downloadBtn.clicked.connect(self.start_download)
        self.browseBtn.clicked.connect(self.browse_directory)
        self.stopBtn.clicked.connect(self.stop_download)
        self.actionAbout.triggered.connect(self.show_about)
        self.actionDownloadSetting.triggered.connect(self.show_settings)
        self.actionOfficial_Website.triggered.connect(self.open_website)
        self.actionUsage.triggered.connect(self.do_usage)

    def start_download(self):
        """开始下载"""
        if self.is_downloading:
            return
        
        url = self.urlInput.text().strip()
        if not url:
            self.log_message("❌ 请输入视频网址")
            return
        
        output_dir = self.outputDir.text().strip()
        if not output_dir:
            output_dir = "download"
        
        # 创建下载线程
        self.download_thread = DownloadThread(
            url=url,
            output_dir=output_dir,
            threads=self.download_settings['threads'],
            no_verify=self.download_settings['no_verify'],
            overwrite=self.download_settings['overwrite'],
            strict=self.download_settings['strict'],
            keep_temp_files=self.download_settings['keep_temp_files'],
            split_encrypted=self.download_settings['split_encrypted']
        )
        
        # 连接信号
        self.download_thread.log_signal.connect(self.log_message)
        self.download_thread.progress_signal.connect(self.update_progress)
        self.download_thread.episode_info_signal.connect(self.update_episode_info)
        self.download_thread.finished_signal.connect(self.download_finished)
        
        # 开始下载
        self.is_downloading = True
        self.downloadBtn.setEnabled(False)
        self.stopBtn.setEnabled(True)
        self.downloadBtn.setText("下载中...")
        self.progressLabel.setVisible(True)
        self.progressLabel.setText("准备下载...")
        self.log_message(f"🚀 开始下载: {url}")
        self.download_thread.start()
    
    def stop_download(self):
        """停止下载"""
        if not self.is_downloading or not self.download_thread:
            return
        
        self.log_message("⏸️ 正在停止下载...")
        
        # 设置停止标志
        self.download_thread.stop()
        
        # 等待线程自然结束（最多5秒）
        if self.download_thread.wait(5000):
            self.log_message("⏹️ 下载已停止")
        else:
            self.log_message("⚠️ 下载线程超时，已强制终止")
            # 只有在超时后才强制终止
            self.download_thread.terminate()
            self.download_thread.wait(1000)
        
        # 重置状态
        self.is_downloading = False
        self.downloadBtn.setEnabled(True)
        self.stopBtn.setEnabled(False)
        self.downloadBtn.setText("开始下载")
        self.progressLabel.setVisible(False)
        self.statusbar.showMessage("下载已停止")
    
    def browse_directory(self):
        """浏览目录"""
        directory = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "选择输出目录",
            self.outputDir.text()
        )
        if directory:
            self.outputDir.setText(directory)
    
    def log_message(self, message: str):
        """记录日志"""
        self.downLog.append(message)
        # 自动滚动到底部
        scrollbar = self.downLog.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def update_progress(self, current: int, total: int, success: int, failed: int, speed: float, remaining: int):
        """更新进度"""
        if total > 0:
            progress = int((current / total) * 100)
            
            # 格式化速度
            if speed >= 1:
                speed_str = f"{speed:.1f} 分片/秒"
            else:
                speed_str = f"{speed * 60:.1f} 分片/分"
            
            # 格式化剩余时间
            if remaining >= 60:
                remaining_str = f"{remaining // 60}分{remaining % 60}秒"
            else:
                remaining_str = f"{remaining}秒"
            
            # 更新状态栏
            status_text = f"当前进度: {current}/{total} ({progress}%) | 成功: {success} | 失败: {failed} | 速度: {speed_str} | 剩余: {remaining_str}"
            self.statusbar.showMessage(status_text)
        else:
            self.statusbar.showMessage(f"进度: {current} | 成功: {success} | 失败: {failed}")
    
    def update_episode_info(self, total: int, current: int):
        """更新集数信息"""
        self.progressLabel.setText(f"本次下载 共 {total} 集，当前正在下载第 {current} 集")
    
    def download_finished(self, success: bool, message: str):
        """下载完成"""
        self.is_downloading = False
        self.downloadBtn.setEnabled(True)
        self.stopBtn.setEnabled(False)
        self.downloadBtn.setText("开始下载")
        
        # 隐藏progressLabel
        self.progressLabel.setVisible(False)
        
        if success:
            self.log_message(f"✅ {message}")
            self.statusbar.showMessage("下载完成")
        else:
            self.log_message(f"❌ {message}")
            self.statusbar.showMessage("下载失败")
    
    def show_settings(self):
        """显示设置对话框"""
        dialog = QtWidgets.QDialog(self)
        dialog.setWindowTitle("下载设置")
        dialog.setModal(True)
        dialog.setMinimumWidth(400)
        
        layout = QtWidgets.QVBoxLayout()
        
        # 并发数设置
        threads_layout = QtWidgets.QHBoxLayout()
        threads_layout.addWidget(QtWidgets.QLabel("并发数："))
        threads_spin = QtWidgets.QSpinBox()
        threads_spin.setMinimum(1)
        threads_spin.setMaximum(32)
        threads_spin.setValue(self.download_settings['threads'])
        threads_layout.addWidget(threads_spin)
        layout.addLayout(threads_layout)
        
        # 选项
        no_verify_check = QtWidgets.QCheckBox("禁用SSL验证")
        no_verify_check.setChecked(self.download_settings['no_verify'])
        layout.addWidget(no_verify_check)
        
        overwrite_check = QtWidgets.QCheckBox("强制覆盖输出文件")
        overwrite_check.setChecked(self.download_settings['overwrite'])
        layout.addWidget(overwrite_check)
        
        strict_check = QtWidgets.QCheckBox("严格模式（所有分片必须成功）")
        strict_check.setChecked(self.download_settings['strict'])
        layout.addWidget(strict_check)
        
        keep_temp_check = QtWidgets.QCheckBox("保留临时ts分片文件")
        keep_temp_check.setChecked(self.download_settings['keep_temp_files'])
        layout.addWidget(keep_temp_check)
        
        split_encrypted_check = QtWidgets.QCheckBox("按加密状态分开保存分片")
        split_encrypted_check.setChecked(self.download_settings['split_encrypted'])
        layout.addWidget(split_encrypted_check)
        
        # 日志显示选项
        log_visible_check = QtWidgets.QCheckBox("默认显示日志")
        log_visible_check.setChecked(self.downLog.isVisible())
        layout.addWidget(log_visible_check)
        
        layout.addStretch()
        
        # 按钮
        button_layout = QtWidgets.QHBoxLayout()
        ok_btn = QtWidgets.QPushButton("确定")
        ok_btn.clicked.connect(dialog.accept)
        cancel_btn = QtWidgets.QPushButton("取消")
        cancel_btn.clicked.connect(dialog.reject)
        button_layout.addWidget(ok_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)
        
        dialog.setLayout(layout)
        
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            # 保存设置
            self.download_settings['threads'] = threads_spin.value()
            self.download_settings['no_verify'] = no_verify_check.isChecked()
            self.download_settings['overwrite'] = overwrite_check.isChecked()
            self.download_settings['strict'] = strict_check.isChecked()
            self.download_settings['keep_temp_files'] = keep_temp_check.isChecked()
            self.download_settings['split_encrypted'] = split_encrypted_check.isChecked()
            self.downLog.setVisible(log_visible_check.isChecked())
            self.log_message("✅ 设置已保存")
   
    def show_about(self):
        """显示关于（自定义弹窗）"""
        # 1. 创建自定义弹窗窗口（替代原生QMessageBox）
        about_window = QtWidgets.QDialog(self)
        about_window.setWindowTitle("关于 M3U8 Downloader")
        about_window.setModal(True)  # 模态窗口（和QMessageBox一致）
        about_window.setFixedSize(520, 410)  # 直接设置固定宽高，绝对生效
        
        # 2. 创建布局
        main_layout = QtWidgets.QVBoxLayout(about_window)
        main_layout.setContentsMargins(10, 10, 10, 10)  # 内边距
        
        # 3. 创建文本显示控件（支持HTML）
        text_browser = QtWidgets.QTextBrowser()
        text_browser.setReadOnly(True)
        text_browser.setOpenExternalLinks(False)  # 禁止打开外部链接

        # 4. 设置链接点击事件处理 这个是处理自定义链接点击事件
        text_browser.anchorClicked.connect(self.handle_link_clicked)
        
        # 5. HTML内容（样式正常生效）
        about_html = """
        <style>
            .about-container { font-family: sans-serif; }
            .about-title { margin: 0 0 12px 0; font-size: 20px; text-align: center; color: green; }
            .about-desc { margin: 0 0 5px 0; font-size: 16px; color: #555; text-align: center; }
            .feature-label { margin: 0 0 8px 0; font-weight: bold; font-size: 14px; }
            .feature-list { margin: 0; padding-left: 15px; font-size: 13px; }
            .feature-list li { line-height: 1.3; margin: 2px 0; }
            /* 自定义链接样式 */
            .custom-link { color: #2980b9; text-decoration: none; }
            .custom-link:hover { color: #3498db; text-decoration: underline; }
        </style>
        <div class="about-container">
            <h2 class="about-title">M3U8 Downloader</h2>
            <p class="about-desc">高性能的 M3U8 视频下载器</p>
            <p class="feature-label">功能特性：</p>
            <ul class="feature-list">
                <li>🚀 高性能异步下载：基于异步IO并发请求，下载速度大幅提升</li>
                <li>🎯 智能识别URL类型：自动区分网络m3u8链接、本地m3u8文件</li>
                <li>🔄 断点续传支持：记录已下载分片，中断后可继续下载无需重新开始</li>
                <li>🌐 多站点支持：适配主流视频平台m3u8格式解析规则</li>
                <li>📦 批量下载：支持多任务队列管理，批量添加下载链接</li>
                <li>🔐 加密视频支持：支持AES-128等常见m3u8加密算法解密</li>
                <li>💾 本地m3u8文件支持：可解析本地已保存的m3u8文件进行下载</li>
            </ul>
            <p style="margin: 10px 15px 5px; font-size: 13px; text-align: center; line-height: 1.3;">
                <a href="#myapp:show_settings" class="custom-link">App下载配置</a> | 
                <a href="#myapp:usage" class="custom-link">📖 使用帮助</a> | 
                <a href="#https://ai.tekin.cn" class="custom-link">🌐 技术服务</a>
            </p>
        </div>
        """
        text_browser.setHtml(about_html)
        
        # 5. 添加关闭按钮
        btn_layout = QtWidgets.QHBoxLayout()
        close_btn = QtWidgets.QPushButton("关闭")
        close_btn.clicked.connect(about_window.close)
        btn_layout.addStretch()
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()
        
        # 6. 添加控件到布局
        main_layout.addWidget(text_browser)
        main_layout.addLayout(btn_layout)
        
        # 7. 显示窗口
        about_window.exec_()
        
    def handle_link_clicked(self, url: QtCore.QUrl):
        """处理HTML链接点击事件（核心方法）"""
        # 解析自定义协议链接
        link_path = url.toString().replace("#", "")
        url = QtCore.QUrl(link_path)
        
        # 1. 匹配"查看帮助"链接
        if link_path == "myapp:usage":
            self.do_usage()
        elif link_path == "myapp:show_settings":
            self.show_settings()
        # 2.普通外部链接
        elif link_path.startswith("http"):
            QtGui.QDesktopServices.openUrl(url)
            
    def open_website(self, url: str):
        """打开网站, 默认打开官网
        
        Args:
            url: 要打开的网站URL，如果为空或无效则打开默认官网
        """
        # 检查URL是否为空或无效 
        if isinstance(url, bool) or not url.startswith("http"):
            url = "https://ai.tekin.cn/ref=m3u8-download"
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(url))
    
    def do_usage(self):
        """打开使用帮助"""
        QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://github.com/tekintian/m3u8-downloader/"))


def main():
    """主函数"""
    # 单例检查 - 使用文件锁防止多实例
    import fcntl
    lock_file = None
    try:
        # 使用文件锁作为单例检查
        lock_file = open('/tmp/m3u8_downloader.lock', 'w')
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            print("[M3U8 Downloader] 单例检查通过")
        except IOError:
            print("[M3U8 Downloader] 文件锁检测到已有实例，退出...")
            return 0
    except Exception as e:
        print(f"[M3U8 Downloader] 单例检查失败: {e}")
        # 继续执行，不阻止启动

    try:
        print("[M3U8 Downloader] 正在启动应用...")
        print(f"[M3U8 Downloader] Python 版本: {sys.version}")
        print(f"[M3U8 Downloader] PyQt5 版本: {QtCore.PYQT_VERSION_STR}")
        print(f"[M3U8 Downloader] Qt 版本: {QtCore.QT_VERSION_STR}")
        print(f"[M3U8 Downloader] 工作目录: {os.getcwd()}")
        print(f"[M3U8 Downloader] 可执行文件: {sys.executable}")
        print(f"[M3U8 Downloader] sys.frozen: {getattr(sys, 'frozen', None)}")
        print(f"[M3U8 Downloader] sys._MEIPASS: {getattr(sys, '_MEIPASS', None)}")
        print(f"[M3U8 Downloader] 命令行参数: {sys.argv}")

        app = QtWidgets.QApplication(sys.argv)
        app.setStyle('Fusion')
        print("[M3U8 Downloader] QApplication 创建成功")

        # 禁用会话管理器（防止自动重启）
        app.setQuitOnLastWindowClosed(True)
        print("[M3U8 Downloader] 退出模式设置完成")

        # 禁用自动保存会话状态
        app.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)
        print("[M3U8 Downloader] 属性设置完成")

        # 设置应用样式
        app.setStyleSheet("""
            QMainWindow {
                background-color: #f0f0f0;
            }
            QWidget {
                background-color: #f0f0f0;
            }
            QMenuBar {
                background-color: #ffffff;
                border-bottom: 1px solid #ddd;
            }
            QStatusBar {
                background-color: #ffffff;
                border-top: 1px solid #ddd;
            }
        """)

        print("[M3U8 Downloader] 创建主窗口...")
        window = MainWindow()
        print("[M3U8 Downloader] 主窗口创建成功")

        print("[M3U8 Downloader] 显示主窗口...")
        window.show()
        print("[M3U8 Downloader] 主窗口显示成功")

        # 确保窗口在最前面
        window.raise_()
        window.activateWindow()
        print("[M3U8 Downloader] 窗口激活完成")

        print("[M3U8 Downloader] 应用启动成功！")
        print("[M3U8 Downloader] 进入事件循环...")

        # 设置错误处理，防止未捕获异常导致崩溃
        sys.excepthook = lambda exc_type, exc_value, exc_tb: print(f"[M3U8 Downloader] 未捕获异常: {exc_type.__name__}: {exc_value}")

        result = app.exec_()
        print(f"[M3U8 Downloader] 应用退出，返回码: {result}")

        # 清理锁文件
        if lock_file:
            fcntl.flock(lock_file, fcntl.LOCK_UN)
            lock_file.close()
            try:
                os.remove('/tmp/m3u8_downloader.lock')
            except:
                pass

        return result

    except SystemExit as e:
        # SystemExit 是正常的退出，不需要打印错误
        print(f"[M3U8 Downloader] 正常退出，退出码: {e.code}")

        # 清理锁文件
        if lock_file:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_UN)
                lock_file.close()
                os.remove('/tmp/m3u8_downloader.lock')
            except:
                pass

        return e.code if e.code is not None else 0
    except Exception as e:
        print(f"[M3U8 Downloader] 启动失败: {str(e)}")
        import traceback
        traceback.print_exc()

        # 清理锁文件
        if lock_file:
            try:
                fcntl.flock(lock_file, fcntl.LOCK_UN)
                lock_file.close()
                os.remove('/tmp/m3u8_downloader.lock')
            except:
                pass

        return 1


if __name__ == "__main__":
    exit_code = main()
    # 自然退出，让Python清理资源后正常结束
    # 不使用任何退出函数，避免触发macOS重启机制
    pass