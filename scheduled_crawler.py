"""
定时采集任务脚本
可通过cron或Windows任务计划程序定时执行
"""
import schedule
import time
from datetime import datetime
from loguru import logger

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from collector.crawler import run_crawler


def scheduled_crawl():
    """
    定时采集任务
    """
    logger.info(f"开始定时采集任务 - {datetime.now()}")
    
    try:
        stats = run_crawler(fetch_content=False)
        logger.info(f"采集完成 - 统计: {stats}")
    except Exception as e:
        logger.error(f"采集任务失败: {e}")


def main():
    """
    主函数 - 设置定时任务
    """
    logger.info("启动定时采集服务...")
    
    # 每天早上9点执行采集
    schedule.every().day.at("09:00").do(scheduled_crawl)
    
    # 也可以设置多个时间点
    # schedule.every().day.at("18:00").do(scheduled_crawl)
    
    # 每小时执行一次（测试用）
    # schedule.every().hour.do(scheduled_crawl)
    
    logger.info("定时任务已设置:")
    logger.info("- 每天 09:00 执行采集")
    
    # 立即执行一次
    logger.info("执行首次采集...")
    scheduled_crawl()
    
    # 持续运行
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
