# m3u8 下载器异步版本（无FFmpeg依赖）
# pip install aiohttp m3u8 pycryptodome urllib3
# 基础用法（默认输出到 download 目录）
# python download_m3u8.py "https://example.com/playlist.m3u8"
# 指定输出文件名
# python download_m3u8.py "https://example.com/playlist.m3u8" video.ts
# 自定义并发数 + 禁用 SSL 验证
# python download_m3u8.py "https://example.com/playlist.m3u8" --no-verify --threads 16
# 
import asyncio
import aiohttp
import m3u8
from Crypto.Cipher import AES
from urllib.parse import urljoin
import os
import time
import urllib3
import hashlib
from typing import Optional, List, Tuple, Set
from pathlib import Path
import shutil

# 禁用 SSL 警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 全局配置
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
MAX_RETRIES = 3
CONCURRENT_LIMIT = 10  # 并发下载数
MAX_FAILED_RATIO = 0.05  # 最大失败比例（5%），超过则终止
MIN_FAILED_COUNT = 10    # 最小失败数阈值（避免少量分片时误判）

def get_url_md5(url: str) -> str:
    """生成URL的8位MD5哈希"""
    md5_obj = hashlib.md5(url.encode('utf-8'))
    return md5_obj.hexdigest()[:8]

def get_safe_output_path(
    base_path: Path, 
    url: str,
    overwrite: bool = False,
    use_md5: bool = True
) -> Tuple[Path, bool]:
    """生成安全的输出路径（支持MD5命名+重复检测）"""
    if overwrite:
        return base_path, False
    
    if use_md5:
        md5_str = get_url_md5(url)
        md5_path = base_path.parent / f"{base_path.stem}_{md5_str}{base_path.suffix}"
        if md5_path.exists():
            return md5_path, True
        return md5_path, False
    
    if not base_path.exists():
        return base_path, False
    
    counter = 1
    while True:
        new_path = base_path.parent / f"{base_path.stem}_{counter}{base_path.suffix}"
        if not new_path.exists():
            return new_path, False
        counter += 1
        if counter > 999:
            raise Exception("超过最大文件名序号限制（999）")

class M3U8Downloader:
    def __init__(self, m3u8_url: str, output_path: Path, no_verify: bool = False, 
                 concurrent_tasks: int = CONCURRENT_LIMIT, overwrite: bool = False,
                 strict_mode: bool = False, keep_temp_files: bool = False,
                 split_encrypted: bool = False):
        self.m3u8_url = m3u8_url
        self.original_output_path = output_path
        self.output_path, self.file_exist = get_safe_output_path(
            output_path, m3u8_url, overwrite
        )
        self.no_verify = no_verify
        self.concurrent_tasks = concurrent_tasks
        self.overwrite = overwrite
        self.strict_mode = strict_mode  # 严格模式：所有分片必须成功
        self.keep_temp_files = keep_temp_files  # 是否保留临时ts分片文件
        self.split_encrypted = split_encrypted  # 是否按加密状态分开保存
        self.session: Optional[aiohttp.ClientSession] = None
        self.key: Optional[bytes] = None
        self.iv: bytes = b''  # 初始化为空，将在解密时从分片索引计算
        self.playlist: Optional[m3u8.M3U8] = None
        self.base_url: str = ""
        
        # 断点续传：基于URL的MD5创建固定临时目录
        md5_str = get_url_md5(m3u8_url)
        self.temp_dir = Path(
            self.output_path.parent, 
            f".tmp_{self.output_path.stem}_{md5_str}"
        )
        self.total_segments = 0
        self.downloaded_segments: Set[int] = set()  # 已下载的分片索引
        self.failed_segments: List[int] = []        # 失败的分片索引
        
        # 分片加密状态映射：index -> is_encrypted
        self.segment_encryption: Dict[int, bool] = {}

    async def __aenter__(self):
        """初始化：检测已下载分片"""
        if self.file_exist and not self.overwrite:
            print(f"✅ 检测到文件已存在（MD5匹配）: {self.output_path}")
            print("🔄 跳过下载")
            return self
        
        # 创建会话
        timeout = aiohttp.ClientTimeout(total=30)
        connector = aiohttp.TCPConnector(
            verify_ssl=not self.no_verify, 
            limit=self.concurrent_tasks,
            ttl_dns_cache=300  # DNS缓存，提升性能
        )
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={
                "User-Agent": USER_AGENT,
                "Referer": self.m3u8_url.rsplit('/', 1)[0] + '/'  # 添加Referer，避免403
            }
        )
        
        # 初始化临时目录
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # 解析M3U8
        await self._load_playlist()
        
        # 断点续传：检测已下载的分片
        self._check_existing_segments()
        
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """清理资源"""
        if self.session:
            await self.session.close()
        
        # 判断是否需要保留临时文件
        # 1. 有分片下载失败：强制保留（忽略配置参数）
        # 2. 用户配置保留：保留临时文件
        # 3. 严格模式失败且无可用分片：清理临时文件
        # 4. 其他情况（合并成功）：根据配置决定是否保留
        
        should_keep = False
        
        if self.failed_segments:
            # 有分片下载失败，强制保留临时文件
            should_keep = True
            print(f"\n⚠️  检测到 {len(self.failed_segments)} 个分片下载失败，强制保留临时文件")
        elif self.keep_temp_files:
            # 用户配置保留临时文件
            should_keep = True
            print(f"\n💾 保留临时文件: {self.temp_dir}")
        elif (exc_type and self.strict_mode) or (not self.downloaded_segments and self.failed_segments):
            # 严格模式失败且无可用分片：清理临时文件
            should_keep = False
            self._cleanup_temp_files(force=True)
        else:
            # 合并成功，根据配置决定是否保留
            if not self.keep_temp_files:
                self._cleanup_temp_files(force=True)
            else:
                should_keep = True
                print(f"\n💾 保留临时文件: {self.temp_dir}")
        
        if should_keep and not self.keep_temp_files:
            print(f"\n⚠️  临时文件已保留在: {self.temp_dir}")

    def _check_existing_segments(self):
        """检测已下载的分片（断点续传核心）"""
        if not self.playlist or not self.playlist.segments:
            return
        
        self.total_segments = len(self.playlist.segments)
        self.downloaded_segments.clear()
        
        # 遍历临时目录，检查已下载的分片
        for i in range(self.total_segments):
            seg_file = self.temp_dir / f"segment_{i:06d}.ts"
            if seg_file.exists() and seg_file.stat().st_size > 0:
                self.downloaded_segments.add(i)
        
        if self.downloaded_segments:
            print(f"🔄 断点续传：已下载 {len(self.downloaded_segments)}/{self.total_segments} 个分片")

    def _cleanup_temp_files(self, force: bool = False):
        """清理临时文件（可选保留断点）"""
        if not force and self.downloaded_segments:
            return
        
        if self.temp_dir.exists():
            try:
                shutil.rmtree(self.temp_dir)
                print(f"✅ 清理临时目录: {self.temp_dir}")
            except Exception as e:
                print(f"⚠️  清理临时目录失败: {e}")

    async def _load_playlist(self):
        """加载M3U8播放列表（支持本地文件和网络URL）"""
        async def _load(url: str) -> Tuple[m3u8.M3U8, str]:
            # 检测是否是本地文件
            if url.startswith('file://') or Path(url).exists():
                # 本地文件
                file_path = url.replace('file://', '')
                print(f"📄 读取本地m3u8文件: {file_path}")
                
                with open(file_path, 'r', encoding='utf-8') as f:
                    playlist_content = f.read()
                
                # 使用文件路径作为URI
                playlist = m3u8.loads(playlist_content, uri=f'file://{Path(file_path).absolute()}')
                
                if playlist.is_variant:
                    if not playlist.playlists:
                        raise Exception("Master playlist 未找到变体")
                    variant_uri = playlist.playlists[0].uri
                    # 处理相对路径
                    if not variant_uri.startswith(('http://', 'https://', 'file://')):
                        variant_path = Path(file_path).parent / variant_uri
                        variant_url = f'file://{variant_path.absolute()}'
                    else:
                        variant_url = variant_uri
                    print(f"📺 切换到变体播放列表: {variant_url}")
                    return await _load(variant_url)
                return playlist, url
            else:
                # 网络URL
                async with self.session.get(url) as resp:
                    resp.raise_for_status()
                    playlist_content = await resp.text()
                
                playlist = m3u8.loads(playlist_content, uri=url)
                
                if playlist.is_variant:
                    if not playlist.playlists:
                        raise Exception("Master playlist 未找到变体")
                    variant_uri = playlist.playlists[0].uri
                    variant_url = urljoin(url, variant_uri)
                    print(f"📺 切换到变体播放列表: {variant_url}")
                    return await _load(variant_url)
                return playlist, url

        self.playlist, playlist_url = await _load(self.m3u8_url)
        self.base_url = playlist_url.rsplit('/', 1)[0] + '/' if '/' in playlist_url else ''
        
        # 检测加密信息（支持混合加密）
        self.key_cache: Dict[str, bytes] = {}  # 密钥缓存：key_uri -> key_bytes
        self.iv_cache: Dict[str, bytes] = {}   # IV缓存：key_uri -> iv_bytes
        
        if self.playlist.keys:
            print(f"🔐 检测到 {len(self.playlist.keys)} 个加密key")
            for i, key_obj in enumerate(self.playlist.keys):
                if key_obj is None:
                    print(f"   Key {i}: 未加密（METHOD=NONE）")
                    continue
                
                if key_obj.method and key_obj.method.upper() != "NONE":
                    if not key_obj.uri:
                        raise Exception("检测到加密但未找到密钥URI")
                    
                    key_url = urljoin(self.base_url, key_obj.uri)
                    print(f"   Key {i}: {key_obj.method}, URI={key_obj.uri}")
                    
                    # 下载密钥（延迟到需要时再下载）
                    self.key_cache[key_obj.uri] = None  # 标记需要下载
                    
                    # 缓存IV
                    if key_obj.iv:
                        iv_hex = key_obj.iv.lstrip("0x")
                        self.iv_cache[key_obj.uri] = bytes.fromhex(iv_hex)
                else:
                    print(f"   Key {i}: 未加密（METHOD=NONE）")

    async def _get_key(self, key_uri: str) -> bytes:
        """获取解密密钥（带缓存，支持本地文件和网络URL）
        
        Args:
            key_uri: 密钥URI
        
        Returns:
            16字节的解密密钥
        """
        if key_uri in self.key_cache and self.key_cache[key_uri] is not None:
            return self.key_cache[key_uri]
        
        # 构建密钥URL（处理相对路径）
        key_url = urljoin(self.base_url, key_uri)
        
        # 检测是否是本地文件
        is_local = key_url.startswith('file://') or Path(key_url).exists()
        
        if is_local:
            # 本地文件：直接读取
            file_path = key_url.replace('file://', '')
            if not Path(file_path).exists():
                # 处理相对路径
                m3u8_file_path = self.m3u8_url.replace('file://', '')
                file_path = Path(m3u8_file_path).parent / key_uri
            
            print(f"🔑 读取本地密钥文件: {file_path}")
            with open(file_path, 'rb') as f:
                key = f.read()
        else:
            # 网络URL：HTTP下载
            print(f"🔑 下载加密密钥: {key_url}")
            async with self.session.get(key_url) as resp:
                resp.raise_for_status()
                key = await resp.read()
        
        if len(key) != 16:
            raise ValueError(f"密钥长度必须为16字节，当前: {len(key)}")
        
        # 缓存密钥
        self.key_cache[key_uri] = key
        return key

    async def _decrypt_aes(self, data: bytes, segment: m3u8.Segment, segment_index: int = 0) -> bytes:
        """AES-128-CBC解密（支持混合加密）
        
        Args:
            data: 加密的数据
            segment: 分片对象（包含key信息）
            segment_index: 分片索引，用于计算IV
        
        Returns:
            解密后的数据（如果未加密则返回原始数据）
        """
        # 检查分片是否需要解密
        if not segment.key or segment.key.method.upper() == "NONE":
            # 未加密，直接返回原始数据
            return data
        
        # 获取密钥
        key = await self._get_key(segment.key.uri)
        
        # 计算IV
        iv = self.iv_cache.get(segment.key.uri, b'')
        if len(iv) != 16:
            # 从分片索引计算IV（16字节大端序）
            iv = segment_index.to_bytes(16, byteorder='big')
        
        # PKCS7填充处理
        padding_length = 16 - (len(data) % 16)
        if padding_length != 16:
            data += bytes([padding_length]) * padding_length
        
        cipher = AES.new(key, AES.MODE_CBC, iv)
        decrypted = cipher.decrypt(data)
        
        # 移除填充
        padding_length = decrypted[-1]
        if padding_length > 0 and padding_length <= 16:
            decrypted = decrypted[:-padding_length]
        
        return decrypted

    async def _download_segment(self, index: int, segment: m3u8.Segment) -> Tuple[int, bool, Optional[str]]:
        """下载单个分片（断点续传+重试，支持本地文件和网络URL）"""
        # 跳过已下载的分片
        if index in self.downloaded_segments:
            return index, True, None
        
        # 构建分片URL（处理相对路径）
        ts_url = urljoin(self.base_url, segment.uri)
        temp_file = self.temp_dir / f"segment_{index:06d}.ts"
        
        # 检测是否是本地文件
        is_local = ts_url.startswith('file://') or Path(ts_url).exists()
        
        # 自定义重试策略（仅对网络URL重试）
        max_retries = MAX_RETRIES if not is_local else 1
        
        for attempt in range(max_retries):
            try:
                if is_local:
                    # 本地文件：直接读取
                    file_path = ts_url.replace('file://', '')
                    if not Path(file_path).exists():
                        # 处理相对路径
                        m3u8_file_path = self.m3u8_url.replace('file://', '')
                        file_path = Path(m3u8_file_path).parent / segment.uri
                    
                    print(f"📄 读取本地分片: {file_path}")
                    with open(file_path, 'rb') as f:
                        data = f.read()
                else:
                    # 网络URL：HTTP下载
                    await asyncio.sleep(0.1 * attempt)
                    
                    async with self.session.get(
                        ts_url, 
                        timeout=aiohttp.ClientTimeout(total=20),
                        raise_for_status=True
                    ) as resp:
                        data = await resp.read()
                
                # 解密（支持混合加密：根据segment的key属性动态判断）
                is_encrypted = segment.key and segment.key.method.upper() != "NONE"
                decrypted_data = await self._decrypt_aes(data, segment, index)
                
                # 记录加密状态
                self.segment_encryption[index] = is_encrypted
                
                # 写入文件（确保数据完整）
                with open(temp_file, 'wb') as f:
                    f.write(decrypted_data)
                
                return index, True, None
                
            except Exception as e:
                error_msg = f"分片 {index} 下载失败（{attempt+1}/{max_retries}）: {str(e)[:50]}..."
                if attempt == max_retries - 1:
                    return index, False, error_msg
        
        return index, False, f"分片 {index} 下载失败（达到最大重试次数）"

    async def _download_all_segments(self):
        """并发下载分片（容错+断点续传）"""
        if not self.playlist or not self.playlist.segments:
            raise Exception("播放列表中无分片数据")
        
        # 计算需要下载的分片
        need_download = [
            i for i in range(self.total_segments) 
            if i not in self.downloaded_segments
        ]
        
        if not need_download:
            print("✅ 所有分片已下载完成")
            return
        
        print(f"🚀 开始下载 {len(need_download)}/{self.total_segments} 个分片（并发数: {self.concurrent_tasks}）")
        print(f"📁 临时目录: {self.temp_dir}")
        print(f"📤 输出文件: {self.output_path}")
        
        # 创建下载任务
        tasks = []
        for i in need_download:
            task = self._download_segment(i, self.playlist.segments[i])
            tasks.append(task)
        
        # 限制并发数
        semaphore = asyncio.Semaphore(self.concurrent_tasks)
        
        async def limited_download(task):
            async with semaphore:
                return await task
        
        limited_tasks = [limited_download(task) for task in tasks]
        
        # 处理下载结果
        completed = 0
        start_time = time.time()
        
        for future in asyncio.as_completed(limited_tasks):
            index, success, error = await future
            completed += 1
            
            if success:
                self.downloaded_segments.add(index)
            else:
                self.failed_segments.append(index)
                print(f"\n❌ {error}")
            
            # 进度显示
            total_need = len(need_download)
            elapsed = time.time() - start_time
            speed = completed / elapsed if elapsed > 0 else 0
            eta = (total_need - completed) / speed if speed > 0 else 0
            
            success_count = len(self.downloaded_segments)
            fail_count = len(self.failed_segments)
            progress = (completed / total_need) * 100
            
            print(
                f"\r📊 进度: {completed}/{total_need} ({progress:.0f}%) | "
                f"成功: {success_count} | 失败: {fail_count} | "
                f"速度: {speed:.1f} 分片/秒 | 剩余: {eta:.0f}秒",
                end=""
            )
        
        print()  # 换行
        
        # 检查失败比例
        fail_ratio = len(self.failed_segments) / self.total_segments
        fail_count = len(self.failed_segments)
        
        # 严格模式：任何失败都终止
        if self.strict_mode and fail_count > 0:
            raise Exception(f"严格模式：{fail_count} 个分片下载失败，终止任务")
        
        # 失败比例过高：终止任务
        if fail_ratio > MAX_FAILED_RATIO and fail_count > MIN_FAILED_COUNT:
            raise Exception(
                f"失败分片比例过高（{fail_ratio:.1%} > {MAX_FAILED_RATIO:.1%}），"
                f"{fail_count} 个分片下载失败，终止任务"
            )
        
        # 少量失败：提示用户
        if fail_count > 0:
            warn_msg = (
                f"\n⚠️  警告：{fail_count} 个分片下载失败 "
                f"({fail_count/self.total_segments:.1%})"
            )
            if fail_count <= 10:
                warn_msg += f"：{self.failed_segments}"
            else:
                warn_msg += f"：前10个 {self.failed_segments[:10]}..."
            print(warn_msg)
            print("⚠️  继续合并可用分片，视频可能会有短暂卡顿")

    def _merge_segments(self):
        """合并TS文件（支持按加密状态分开保存）"""
        print("\n🔗 合并TS分片...")
        
        # 获取所有分片文件（按顺序）
        segment_files = [
            (i, self.temp_dir / f"segment_{i:06d}.ts")
            for i in sorted(self.downloaded_segments)
        ]
        
        # 检查是否需要按加密状态分开保存
        if self.split_encrypted:
            # 统计加密状态
            encrypted_segments = []
            unencrypted_segments = []
            
            for index, seg_file in segment_files:
                if seg_file.exists():
                    is_encrypted = self.segment_encryption.get(index, False)
                    if is_encrypted:
                        encrypted_segments.append((index, seg_file))
                    else:
                        unencrypted_segments.append((index, seg_file))
            
            # 生成输出文件名
            base_name = self.output_path.stem
            ext = self.output_path.suffix
            parent_dir = self.output_path.parent
            
            # 分别保存加密和未加密的分片
            if unencrypted_segments:
                unencrypted_path = parent_dir / f"{base_name}_unencrypted{ext}"
                self._write_segments(unencrypted_segments, unencrypted_path)
                print(f"✅ 未加密分片: {unencrypted_path.name} ({len(unencrypted_segments)} 个分片)")
            
            if encrypted_segments:
                encrypted_path = parent_dir / f"{base_name}_encrypted{ext}"
                self._write_segments(encrypted_segments, encrypted_path)
                print(f"✅ 加密分片: {encrypted_path.name} ({len(encrypted_segments)} 个分片)")
            
            # 合并所有分片（保持连续性）
            self._write_segments(segment_files, self.output_path)
            print(f"✅ 完整文件: {self.output_path.name} ({len(segment_files)} 个分片)")
            
        else:
            # 直接合并所有分片
            self._write_segments(segment_files, self.output_path)
        
        # 验证输出文件
        if not self.output_path.exists():
            raise Exception("TS文件合并失败，未生成输出文件")
        
        file_size = self.output_path.stat().st_size / (1024 * 1024)
        print(f"📦 文件大小: {file_size:.2f} MB")
        print(f"✅ TS文件合并完成: {self.output_path}")
    
    def _write_segments(self, segments: List[Tuple[int, Path]], output_path: Path):
        """写入分片到文件"""
        try:
            with open(output_path, 'wb') as outfile:
                for index, seg_file in segments:
                    if seg_file.exists():
                        with open(seg_file, 'rb') as infile:
                            outfile.write(infile.read())
        except Exception as e:
            raise Exception(f"写入文件失败: {str(e)}")

    async def download(self):
        """主下载流程"""
        if self.file_exist and not self.overwrite:
            return
        
        start_time = time.time()
        
        try:
            # 下载并解密分片
            await self._download_all_segments()
            
            # 合并分片
            if self.downloaded_segments:
                self._merge_segments()
            else:
                raise Exception("无可用分片，无法合并")
            
            # 统计结果
            total_time = time.time() - start_time
            success_count = len(self.downloaded_segments)
            fail_count = len(self.failed_segments)
            
            print(f"\n🎉 下载完成！")
            print(f"📁 最终文件: {self.output_path.absolute()}")
            print(f"📊 结果统计：成功 {success_count} | 失败 {fail_count} | 总耗时 {total_time:.1f} 秒")
            
            if fail_count > 0:
                print(f"⚠️  提示：视频可能在 {fail_count} 个时间段出现卡顿，可重新运行脚本进行断点续传")
        
        except Exception as e:
            print(f"\n❌ 下载失败: {str(e)}")
            # 保留临时文件以便重试
            if self.downloaded_segments:
                print(f"🔄 已下载的分片已保留在: {self.temp_dir}")
                print(f"🔄 重新运行相同命令可继续下载未完成的分片")
            raise

async def main(m3u8_url: str, output_path: str, no_verify: bool = False, 
               threads: int = 8, overwrite: bool = False, strict_mode: bool = False):
    """主函数"""
    # 创建 download 目录
    download_dir = Path("download").resolve()
    download_dir.mkdir(parents=True, exist_ok=True)
    
    # 如果输出路径不是绝对路径，则放到 download 目录下
    output_path = Path(output_path)
    if not output_path.is_absolute():
        output_path = download_dir / output_path
    else:
        output_path = output_path.resolve()
    
    async with M3U8Downloader(
        m3u8_url, output_path, no_verify, threads, overwrite, strict_mode
    ) as downloader:
        await downloader.download()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="高性能M3U8下载器（容错+断点续传）")
    parser.add_argument("url", help="M3U8播放列表URL")
    parser.add_argument("output", nargs="?", default="output.ts", help="输出文件名（默认保存到 download 目录）")
    parser.add_argument("--no-verify", action="store_true", help="禁用SSL验证")
    parser.add_argument("--threads", type=int, default=8, help="并发下载数")
    parser.add_argument("--overwrite", action="store_true", help="强制覆盖输出文件")
    parser.add_argument("--strict", action="store_true", help="严格模式：所有分片必须成功")
    
    args = parser.parse_args()
    
    try:
        asyncio.run(main(
            args.url, args.output, args.no_verify, 
            args.threads, args.overwrite, args.strict
        ))
    except KeyboardInterrupt:
        print("\n⚠️  用户中断操作，已保留临时文件")
    except Exception as e:
        print(f"\n❌ 程序异常: {str(e)}")
        exit(1)

        

# # 普通容错模式（推荐）
# python download_m3u8.py https://xxx/index.m3u8 video.ts --threads 16

# # 严格模式（要求所有分片成功）
# python download_m3u8.py https://xxx/index.m3u8 video.ts --strict

# # 指定绝对路径（不使用 download 目录）
# python download_m3u8.py https://xxx/index.m3u8 /path/to/video.ts

# # 断点续传（重新运行相同命令即可）
# python download_m3u8.py https://xxx/index.m3u8 3.mp4

# # 强制覆盖输出文件
# python download_m3u8.py https://xxx/index.m3u8 3.mp4 --overwrite