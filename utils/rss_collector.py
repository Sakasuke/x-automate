"""
RSSフィード収集モジュール
複数のRSSソースから最新AI×マーケティング記事を収集する
"""
import feedparser
import requests
import os
from datetime import datetime
from typing import Optional


def _safe_summary(entry) -> str:
    """エントリからサマリを安全に取得"""
    for attr in ("summary", "description", "content"):
        val = getattr(entry, attr, None)
        if isinstance(val, list) and val:
            return str(val[0].get("value", ""))[:600]
        if isinstance(val, str) and val:
            return val[:600]
    return ""


def collect_from_rss(feeds: list) -> list:
    """
    RSS フィードから記事を収集する

    Args:
        feeds: [{"url": "...", "label": "..."}, ...]

    Returns:
        [{"title": ..., "url": ..., "summary": ..., "source": ...}, ...]
    """
    articles = []
    seen_urls = set()

    for feed_config in feeds:
        url = feed_config["url"]
        label = feed_config.get("label", url)

        try:
            parsed = feedparser.parse(url, request_headers={
                "User-Agent": "Mozilla/5.0 (compatible; XAutoBot/1.0)"
            })

            for entry in parsed.entries[:8]:  # 各ソースから最大8件
                entry_url = getattr(entry, "link", "")
                title = getattr(entry, "title", "").strip()

                if not title or not entry_url or entry_url in seen_urls:
                    continue

                seen_urls.add(entry_url)
                summary = _safe_summary(entry)

                articles.append({
                    "title": title,
                    "url": entry_url,
                    "summary": summary,
                    "source": label,
                })

        except Exception as e:
            print(f"[RSS] {label} 取得失敗: {e}")
            continue

    return articles


def collect_from_newsapi(api_key: str, queries: list) -> list:
    """
    NewsAPI から記事を収集する（オプション）

    Args:
        api_key: NewsAPI キー
        queries: 検索クエリのリスト

    Returns:
        記事リスト
    """
    if not api_key:
        return []

    articles = []
    seen_urls = set()
    base_url = "https://newsapi.org/v2/everything"

    for query in queries[:3]:  # APIコスト節約のため最大3クエリ
        try:
            resp = requests.get(base_url, params={
                "q": query,
                "sortBy": "publishedAt",
                "language": "en",
                "pageSize": 5,
                "apiKey": api_key,
            }, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            for art in data.get("articles", []):
                url = art.get("url", "")
                title = art.get("title", "").strip()
                if not title or not url or url in seen_urls or "[Removed]" in title:
                    continue
                seen_urls.add(url)
                articles.append({
                    "title": title,
                    "url": url,
                    "summary": (art.get("description") or art.get("content") or "")[:600],
                    "source": art.get("source", {}).get("name", "NewsAPI"),
                })

        except Exception as e:
            print(f"[NewsAPI] クエリ '{query}' 失敗: {e}")

    return articles
