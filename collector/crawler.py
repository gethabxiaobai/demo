"""
数据要素资讯采集主模块
系统性多源采集：政策法规 / 行业资讯 / 市场实践 / 深度观点
核心策略：Bing 搜索为主力 + 直接网站爬取为补充
"""
import json
import time
import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import urljoin, quote

import requests
from bs4 import BeautifulSoup
from loguru import logger

import sys
sys.path.append(str(Path(__file__).parent.parent))
from config import CRAWLER_CONFIG, KEYWORDS, DATA_SOURCES, DATA_DIR


class DataElementCrawler:
    """
    数据要素资讯采集器
    按 4 大类别系统性采集，每类用多组关键词通过 Bing 搜索确保覆盖面
    """

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or DATA_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": CRAWLER_CONFIG["user_agent"]
        })

        self.delay = CRAWLER_CONFIG["request_delay"]
        self.timeout = CRAWLER_CONFIG["timeout"]
        self.max_retries = CRAWLER_CONFIG["max_retries"]

        # 黑名单域名（这些站点的结果将被跳过）
        self.blacklist_domains = {"zhihu.com"}

        self.stats = {
            "total": 0,
            "unique": 0,
            "success": 0,
            "failed": 0,
            "by_category": {}
        }

        logger.add(
            self.output_dir / "crawler.log",
            rotation="1 day",
            retention="7 days",
            level="INFO"
        )

    # ── 工具方法 ──────────────────────────────────────────

    def _generate_id(self, title: str, url: str) -> str:
        content = f"{title}_{url}"
        return hashlib.md5(content.encode()).hexdigest()[:12]

    def _make_request(self, url: str, retry_count: int = 0) -> Optional[requests.Response]:
        try:
            logger.info(f"请求: {url}")
            response = self.session.get(url, timeout=(10, self.timeout))
            return response
        except (requests.ConnectionError, requests.Timeout, requests.RequestException) as e:
            if retry_count < self.max_retries:
                time.sleep(self.delay * 2)
                return self._make_request(url, retry_count + 1)
            logger.warning(f"请求失败: {url}, {e}")
            return None

    def _parse_html(self, html: str, url: str) -> BeautifulSoup:
        return BeautifulSoup(html, "lxml")

    def _deduplicate(self, articles: List[Dict]) -> List[Dict]:
        seen_ids = set()
        unique = []
        for a in articles:
            if a["id"] not in seen_ids:
                seen_ids.add(a["id"])
                unique.append(a)
        return unique

    def _extract_source_name(self, url: str) -> str:
        """从 URL 中提取可读的来源名称"""
        for source_group in DATA_SOURCES.values():
            for s in source_group:
                if s["url"].rstrip("/") in url or s["url"].rstrip("/") in url[:50]:
                    return s["name"]
        # 从域名提取
        match = re.search(r'//([^/]+)', url)
        if match:
            domain = match.group(1)
            return domain.replace("www.", "")
        return "网络"

    def _is_blacklisted(self, url: str) -> bool:
        return any(domain in url for domain in self.blacklist_domains)

    # ── Bing 搜索（主力采集方式） ──────────────────────────

    def _search_bing(self, keywords: List[str], site_restrict: str = "", category: str = "news") -> List[Dict]:
        """
        通过 Bing 搜索采集
        keywords: 全部关键词（不限量，逐次搜索）
        site_restrict: 站点限制，如 "gov.cn"、"mp.weixin.qq.com"
        """
        logger.info(f"Bing 搜索: category={category}, site='{site_restrict or '-'}', keywords={len(keywords)}个")
        articles = []
        seen_urls = set()

        for keyword in keywords:
            try:
                query = f"site:{site_restrict} {keyword}" if site_restrict else keyword
                url = f"https://www.bing.com/search?q={quote(query)}&count=20"
                response = self._make_request(url)
                if not response or response.status_code != 200:
                    continue

                soup = self._parse_html(response.text, url)
                results = soup.find_all("li", class_="b_algo")

                for result in results:
                    try:
                        title_elem = result.find("h2").find("a") if result.find("h2") else None
                        if not title_elem:
                            continue
                        title = title_elem.get_text(strip=True)
                        link = title_elem.get("href", "")
                        if not link or not title or link in seen_urls or self._is_blacklisted(link):
                            continue
                        seen_urls.add(link)

                        summary_elem = result.find("p", class_="b_lineclamp2") or result.find("p")
                        summary = summary_elem.get_text(strip=True) if summary_elem else ""

                        # 判断网站来源
                        source_name = self._extract_source_name(link)
                        cite_elem = result.find("cite")
                        if cite_elem:
                            source_name = cite_elem.get_text(strip=True).split(" /")[0]

                        articles.append({
                            "id": self._generate_id(title, link),
                            "title": title,
                            "url": link,
                            "category": category,
                            "source": source_name,
                            "keyword": keyword,
                            "summary": summary,
                            "content": "",
                            "crawl_time": datetime.now().isoformat()
                        })
                    except Exception:
                        continue

                logger.info(f"  [{category}] '{keyword}' → {len(results)} 条")
                time.sleep(self.delay * 2)  # 控制频率

            except Exception as e:
                logger.error(f"Bing 搜索失败: {keyword}, {e}")

        return articles

    # ── 直接网页爬取（辅助方式） ──────────────────────────

    def _extract_articles(self, soup: BeautifulSoup, base_url: str, category: str) -> List[Dict]:
        """
        从网页中提取含关键词的文章链接
        适用于政府门户、新闻网站首页
        """
        articles = []
        seen_urls = set()

        all_keywords = (
            KEYWORDS["core_concepts"] +
            KEYWORDS["policy_related"] +
            KEYWORDS["market_related"]
        )

        # 找所有链接，匹配关键词
        links = soup.find_all("a", href=True)
        for link in links:
            title = link.get_text(strip=True)
            href = link["href"]
            if len(title) >= 8 and any(kw in title for kw in all_keywords):
                full_url = urljoin(base_url, href)
                if full_url not in seen_urls and not self._is_blacklisted(full_url):
                    seen_urls.add(full_url)
                    articles.append({
                        "id": self._generate_id(title, full_url),
                        "title": title,
                        "url": full_url,
                        "category": category,
                        "source": self._extract_source_name(base_url),
                        "crawl_time": datetime.now().isoformat(),
                        "content": ""
                    })

        return articles

    def fetch_article_content(self, url: str) -> str:
        """获取文章详细内容"""
        response = self._make_request(url)
        if not response:
            return ""

        soup = self._parse_html(response.text, url)
        for tag in soup.find_all(["script", "style", "nav", "header", "footer", "aside"]):
            tag.decompose()

        # 尝试常见正文容器
        for selector in ["article", ".article-content", ".post-content", ".content",
                         "#content", "#article", ".detail", ".main-content"]:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(separator="\n", strip=True)
                if len(text) > 100:
                    return text

        # 后备：取所有段落
        paras = soup.find_all("p")
        texts = [p.get_text(strip=True) for p in paras if len(p.get_text(strip=True)) > 30]
        return "\n".join(texts) if texts else ""

    # ── 四大类别采集 ──────────────────────────────────────

    def crawl_policy_sources(self) -> List[Dict]:
        """
        政策法规：国家/地方数据要素相关政策文件
        来源：国家数据局、各省大数据局官网
        策略：直接爬取政府网站 + Bing site:gov.cn 系统性搜索
        """
        logger.info("=" * 40)
        logger.info("【政策法规】采集开始")
        articles = []

        # 1. 直接爬取政府网站首页
        for source in DATA_SOURCES["policy"]:
            try:
                response = self._make_request(source["url"])
                if response:
                    soup = self._parse_html(response.text, source["url"])
                    found = self._extract_articles(soup, source["url"], "policy")
                    articles.extend(found)
                    logger.info(f"  √ 直爬 {source['name']} → {len(found)} 条")
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"  直爬 {source['name']} 失败: {e}")

        # 2. Bing site:gov.cn 搜索全部政策关键词
        policy_kws = (
            KEYWORDS["policy_related"] +
            KEYWORDS["hot_keywords"] +
            KEYWORDS["core_concepts"][:6]
        )
        articles.extend(
            self._search_bing(policy_kws, site_restrict="gov.cn", category="policy")
        )

        # 3. 去重
        articles = self._deduplicate(articles)
        logger.info(f"【政策法规】采集完成，共 {len(articles)} 条")
        return articles

    def crawl_news_sources(self) -> List[Dict]:
        """
        行业资讯：数据交易、数据入表、数据资产化动态
        来源：数据交易网、21世纪经济报道、36氪等
        策略：直接爬新闻网站 + Bing 搜索不限站
        """
        logger.info("=" * 40)
        logger.info("【行业资讯】采集开始")
        articles = []

        # 1. 直接爬取新闻网站
        for source in DATA_SOURCES["news"]:
            try:
                response = self._make_request(source["url"])
                if response:
                    soup = self._parse_html(response.text, source["url"])
                    found = self._extract_articles(soup, source["url"], "news")
                    articles.extend(found)
                    logger.info(f"  √ 直爬 {source['name']} → {len(found)} 条")
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"  直爬 {source['name']} 失败: {e}")

        # 2. Bing 搜索行业关键词（不限站点）
        news_kws = (
            KEYWORDS["core_concepts"] +
            KEYWORDS["market_related"] +
            KEYWORDS["hot_keywords"]
        )
        articles.extend(
            self._search_bing(news_kws, category="news")
        )

        # 3. 去重
        articles = self._deduplicate(articles)
        logger.info(f"【行业资讯】采集完成，共 {len(articles)} 条")
        return articles

    def crawl_exchange_sources(self) -> List[Dict]:
        """
        市场实践：企业数据资产化案例、数据产品上架
        来源：各数据交易所公告
        策略：Bing 搜索交易所名称 + 市场关键词
        """
        logger.info("=" * 40)
        logger.info("【市场实践】采集开始")
        articles = []

        # 1. 直接爬取交易所网站
        for source in DATA_SOURCES["exchange"]:
            try:
                response = self._make_request(source["url"])
                if response:
                    soup = self._parse_html(response.text, source["url"])
                    found = self._extract_articles(soup, source["url"], "exchange")
                    articles.extend(found)
                    logger.info(f"  √ 直爬 {source['name']} → {len(found)} 条")
                time.sleep(self.delay)
            except Exception as e:
                logger.warning(f"  直爬 {source['name']} 失败: {e}")

        # 2. Bing 搜索各交易所 + 市场关键词
        exchange_kws = []
        for inst in KEYWORDS["institutions"]:
            exchange_kws.append(inst)
            exchange_kws.append(f"{inst} 数据产品")
            exchange_kws.append(f"{inst} 交易")
        exchange_kws += [
            "数据资产化 案例", "企业数据资产 入表 案例",
            "数据产品 挂牌", "数据交易 案例",
            "数据资产 融资 案例", "数据产品 上架"
        ]
        articles.extend(
            self._search_bing(exchange_kws, category="exchange")
        )

        # 3. 去重
        articles = self._deduplicate(articles)
        logger.info(f"【市场实践】采集完成，共 {len(articles)} 条")
        return articles

    def crawl_insight_sources(self) -> List[Dict]:
        """
        深度观点：KOL分析文章、行业研究报告
        来源：微信公众号、雪球、36氪
        策略：Bing 搜索 site:mp.weixin.qq.com + site:xueqiu.com
        """
        logger.info("=" * 40)
        logger.info("【深度观点】采集开始")
        articles = []

        # 用全量关键词不限站搜索（Bing 的 site: 限制无效，纯关键词覆盖面更广）
        insight_kws = (
            KEYWORDS["insight_keywords"] +
            KEYWORDS["hot_keywords"] +
            KEYWORDS["core_concepts"]
        )
        articles.extend(
            self._search_bing(insight_kws, category="insight")
        )

        # 去重
        articles = self._deduplicate(articles)
        logger.info(f"【深度观点】采集完成，共 {len(articles)} 条")
        return articles

    # ── 主流程 ────────────────────────────────────────────

    def run(self, fetch_content: bool = False) -> Dict:
        """
        执行完整采集流程
        4 个类别依次采集，每类完成后保存
        """
        logger.info("=" * 50)
        logger.info("数据要素资讯采集任务启动")
        logger.info(f"时间: {datetime.now().isoformat()}")
        logger.info("=" * 50)

        all_articles = []

        # 1. 政策法规
        policy_articles = self.crawl_policy_sources()
        all_articles.extend(policy_articles)
        self.stats["by_category"]["policy"] = len(policy_articles)
        self._save_intermediate(all_articles)

        # 2. 行业资讯
        news_articles = self.crawl_news_sources()
        all_articles.extend(news_articles)
        self.stats["by_category"]["news"] = len(news_articles)
        self._save_intermediate(all_articles)

        # 3. 市场实践
        exchange_articles = self.crawl_exchange_sources()
        all_articles.extend(exchange_articles)
        self.stats["by_category"]["exchange"] = len(exchange_articles)
        self._save_intermediate(all_articles)

        # 4. 深度观点
        insight_articles = self.crawl_insight_sources()
        all_articles.extend(insight_articles)
        self.stats["by_category"]["insight"] = len(insight_articles)
        self._save_intermediate(all_articles)

        # 全局去重
        unique_articles = self._deduplicate(all_articles)

        # 可选：获取文章详细内容
        if fetch_content:
            logger.info("开始获取文章详细内容...")
            for i, article in enumerate(unique_articles):
                if article.get("content"):
                    continue
                try:
                    content = self.fetch_article_content(article["url"])
                    if content:
                        article["content"] = content
                    logger.info(f"  [{i+1}/{len(unique_articles)}] 已获取内容")
                    time.sleep(self.delay)
                except Exception as e:
                    logger.error(f"  获取内容失败: {article['url']}, {e}")

        self._save_data(unique_articles)

        self.stats["total"] = len(all_articles)
        self.stats["unique"] = len(unique_articles)
        self.stats["success"] = len(unique_articles)

        logger.info("=" * 50)
        logger.info("采集任务完成")
        logger.info(f"总计（去重前）: {self.stats['total']} 条")
        logger.info(f"去重后: {self.stats['unique']} 条")
        logger.info(f"分类统计: {self.stats['by_category']}")
        logger.info("=" * 50)

        return self.stats

    # ── 存储 ──────────────────────────────────────────────

    def _save_intermediate(self, articles: List[Dict]):
        """每类采集后增量保存"""
        self._save_data(articles)

    def _save_data(self, articles: Optional[List[Dict]] = None):
        """保存采集数据到 JSON"""
        if not articles:
            return

        output_file = self.output_dir / "news_data.json"

        existing_data = []
        if output_file.exists():
            with open(output_file, "r", encoding="utf-8") as f:
                try:
                    existing_data = json.load(f)
                except json.JSONDecodeError:
                    existing_data = []

        existing_ids = {item["id"] for item in existing_data}
        new_data = [item for item in articles if item["id"] not in existing_ids]
        merged_data = existing_data + new_data

        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(merged_data, f, ensure_ascii=False, indent=2)

        logger.info(f"数据保存: {output_file} (新增 {len(new_data)} 条, 总计 {len(merged_data)} 条)")


def run_crawler(fetch_content: bool = False):
    """运行采集器的便捷函数"""
    crawler = DataElementCrawler()
    return crawler.run(fetch_content=fetch_content)


if __name__ == "__main__":
    stats = run_crawler(fetch_content=False)
    print(f"\n采集完成！统计：{json.dumps(stats, ensure_ascii=False, indent=2)}")
