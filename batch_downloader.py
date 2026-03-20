# batch_downloader.py
import asyncio
import yaml
from pathlib import Path
from typing import List, Dict, Optional
from download_m3u8 import M3U8Downloader
from extractor import get_extractor, list_extractors, VideoInfo


class BatchDownloader:
    """批量下载器"""
    
    def __init__(self, config_path: str = "config/tasks.yaml"):
        self.config_path = Path(config_path)
        self.tasks: List[Dict] = []
        self.results: List[Dict] = []
    
    def load_config(self):
        """加载配置文件"""
        if not self.config_path.exists():
            raise Exception(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        self.tasks = config.get('tasks', [])
        print(f"📋 加载了 {len(self.tasks)} 个下载任务")
    
    async def download_single(self, task: Dict) -> Dict:
        """下载单个任务"""
        url = task['url']
        output = task.get('output', None)
        options = task.get('options', {})
        
        result = {
            'url': url,
            'success': False,
            'error': None,
            'output': None
        }
        
        try:
            # 获取提取器
            extractor_class = get_extractor(url)
            if not extractor_class:
                raise Exception(f"不支持的URL: {url}")
            
            # 提取视频信息
            extractor = extractor_class()
            video_infos = await extractor.extract(url)
            
            # 下载每个视频
            for video_info in video_infos:
                m3u8_url = await extractor.get_m3u8_url(video_info)
                
                # 生成输出文件名
                if output:
                    output_path = Path(output)
                else:
                    safe_title = "".join(c for c in video_info.title if c.isalnum() or c in (' ', '-', '_'))
                    output_path = Path("download") / f"{safe_title}.ts"
                
                # 下载
                async with M3U8Downloader(
                    m3u8_url,
                    output_path,
                    no_verify=options.get('no_verify', False),
                    concurrent_tasks=options.get('threads', 8),
                    overwrite=options.get('overwrite', False),
                    strict_mode=options.get('strict', False)
                ) as downloader:
                    await downloader.download()
                
                result['success'] = True
                result['output'] = str(output_path)
                print(f"✅ 下载成功: {output_path}")
        
        except Exception as e:
            result['error'] = str(e)
            print(f"❌ 下载失败: {url} - {e}")
        
        return result
    
    async def download_all(self, max_concurrent: int = 3):
        """批量下载所有任务"""
        if not self.tasks:
            print("⚠️  没有下载任务")
            return
        
        print(f"🚀 开始批量下载（最大并发: {max_concurrent}）")
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def limited_download(task):
            async with semaphore:
                return await self.download_single(task)
        
        tasks = [limited_download(task) for task in self.tasks]
        self.results = await asyncio.gather(*tasks)
        
        # 统计结果
        success_count = sum(1 for r in self.results if r['success'])
        fail_count = len(self.results) - success_count
        
        print(f"\n📊 批量下载完成:")
        print(f"   成功: {success_count}")
        print(f"   失败: {fail_count}")
        
        # 输出失败的任务
        if fail_count > 0:
            print(f"\n❌ 失败的任务:")
            for result in self.results:
                if not result['success']:
                    print(f"   - {result['url']}: {result['error']}")
    
    def save_report(self, output_path: str = "download/report.yaml"):
        """保存下载报告"""
        report = {
            'total': len(self.results),
            'success': sum(1 for r in self.results if r['success']),
            'failed': sum(1 for r in self.results if not r['success']),
            'results': self.results
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            yaml.dump(report, f, allow_unicode=True)
        
        print(f"📄 下载报告已保存: {output_path}")


async def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="M3U8批量下载器")
    parser.add_argument("--config", default="config/tasks.yaml", help="配置文件路径")
    parser.add_argument("--max-concurrent", type=int, default=3, help="最大并发数")
    parser.add_argument("--list-extractors", action="store_true", help="列出所有支持的站点")
    
    args = parser.parse_args()
    
    if args.list_extractors:
        print("📋 支持的站点:")
        for extractor in list_extractors():
            print(f"   - {extractor['name']}: {', '.join(extractor['domains'])}")
        return
    
    downloader = BatchDownloader(args.config)
    
    try:
        downloader.load_config()
        await downloader.download_all(args.max_concurrent)
        downloader.save_report()
    except Exception as e:
        print(f"❌ 批量下载失败: {e}")


if __name__ == "__main__":
    asyncio.run(main())
