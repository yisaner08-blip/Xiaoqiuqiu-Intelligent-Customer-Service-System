"""
联网搜索服务：基于 Bing 中国版 HTML 页面的轻量搜索客户端。
不依赖第三方搜索库，直接用 requests 抓取 + 正则解析结果。
"""
import html
import re
from urllib.parse import quote_plus

import requests


class WebSearchService:
    """Bing 网页搜索封装"""

    SEARCH_URL = "https://cn.bing.com/search?q={query}&mkt=zh-CN"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    def __init__(self, timeout: int = 8):
        self.timeout = timeout

    @staticmethod
    def _clean(raw: str) -> str:
        """去掉 HTML 标签、反转义实体，压缩空白"""
        text = re.sub(r"<[^>]+>", "", raw)
        text = html.unescape(text)
        return re.sub(r"\s+", " ", text).strip()

    def search(self, query: str, max_results: int = 3) -> list:
        """
        联网搜索，返回 [{"title":..., "snippet":..., "url":...}, ...]
        任何异常都返回空列表，由调用方降级处理。
        """
        try:
            url = self.SEARCH_URL.format(query=quote_plus(query))
            resp = requests.get(url, headers=self.HEADERS, timeout=self.timeout)
            resp.raise_for_status()

            blocks = re.findall(r'<li class="b_algo".*?</li>', resp.text, re.S)
            results = []
            for block in blocks:
                link = re.search(r"<h2>.*?<a[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", block, re.S)
                if not link:
                    continue
                snippet = re.search(r"<p[^>]*>(.*?)</p>", block, re.S)
                results.append({
                    "title": self._clean(link.group(2)),
                    "url": link.group(1),
                    "snippet": self._clean(snippet.group(1)) if snippet else "",
                })
                if len(results) >= max_results:
                    break
            return results
        except Exception as e:
            print(f"⚠️ 联网搜索失败：{type(e).__name__}: {e}")
            return []