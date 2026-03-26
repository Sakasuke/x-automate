"""
データエージェント（データ収集・リサーチエンジニア）
RSSフィードから最新情報を収集・整形する
"""
import json
import os
from utils.llm_client import LLMClient
from utils.rss_collector import collect_from_rss, collect_from_newsapi
from utils.storage import Storage


class DataAgent:
    def __init__(self, config: dict, storage: Storage):
        self.config = config
        self.storage = storage
        self.client = LLMClient()

    def collect_trending_topics(self) -> list:
        """RSS・NewsAPIからトピックを収集しDBに保存する"""
        print("[DATA] トレンド情報を収集中...")

        rss_feeds = self.config.get("rss_feeds", [])
        articles = collect_from_rss(rss_feeds)

        news_api_key = os.environ.get("NEWS_API_KEY", "")
        if news_api_key:
            articles += collect_from_newsapi(
                news_api_key,
                ["AI marketing automation", "ChatGPT business ROI"]
            )

        print(f"[DATA] {len(articles)}件の記事を収集")

        saved = 0
        for a in articles:
            if self.storage.save_article(
                title=a["title"],
                url=a["url"],
                summary=a.get("summary", ""),
                source=a["source"]
            ):
                saved += 1

        print(f"[DATA] {saved}件の新規記事を保存")
        return self.storage.get_unused_articles(limit=15)

    def filter_relevant_articles(self, articles: list) -> list:
        """Gemini を使って関連度の高い記事をフィルタリングする"""
        if not articles:
            return []

        topics = self.config.get("topics", {}).get("primary", [])
        articles_text = "\n".join([
            f"{i+1}. {a['title']} ({a['source']})"
            for i, a in enumerate(articles)
        ])

        prompt = f"""以下の記事リストから「{', '.join(topics)}」に最も関連する記事を選び、
関連度スコア（0-10）とともにJSON配列で返してください。
コードブロック（```）は使わず、JSONのみ返してください。

記事リスト:
{articles_text}

形式:
[
  {{"index": 1, "score": 9, "reason": "関連理由"}},
  {{"index": 3, "score": 7, "reason": "関連理由"}}
]
スコア6以上の記事のみ含めてください。"""

        try:
            text = self.client.complete(prompt, max_tokens=800, temperature=0.3)
            text = text.strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            ranked = json.loads(text)
            ranked.sort(key=lambda x: x.get("score", 0), reverse=True)

            filtered = []
            for item in ranked[:8]:
                idx = item["index"] - 1
                if 0 <= idx < len(articles):
                    a = dict(articles[idx])
                    a["relevance_score"] = item["score"]
                    a["relevance_reason"] = item.get("reason", "")
                    filtered.append(a)

            print(f"[DATA] 関連記事 {len(filtered)}件をフィルタリング")
            return filtered

        except Exception as e:
            print(f"[DATA] フィルタリングエラー: {e}")
            return articles[:8]
