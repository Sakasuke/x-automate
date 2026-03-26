"""
PMエージェント（統括マネージャー＆戦略設計）
今日の投稿戦略・方針を決定する
"""
import json
from datetime import datetime
from utils.llm_client import LLMClient


STRATEGY_PROMPT = """あなたはXのコンテンツ戦略専門家です。
「AI×マーケティング×集客・売上UP」ジャンルの日本語Xアカウントの
今日の投稿戦略を策定してください。

## ブランド情報
{brand_info}

## 今日の日付・曜日
{today}

## 収集された最新ニュース・トレンド
{news_summary}

## 指示
今日の投稿戦略をJSON形式で返してください。
コードブロック（```）は使わず、JSONのみ返してください。

{{
  "today_theme": "今日のメインテーマ（1行）",
  "angle": "切り口・視点",
  "target_emotion": "読者に感じてほしいこと",
  "post_directions": [
    {{
      "slot": "morning",
      "focus": "朝投稿の具体的なフォーカス",
      "hook": "最初の一行のフック案",
      "format_recommendation": "short_tweet/thread/long_post/insight"
    }},
    {{
      "slot": "noon",
      "focus": "昼投稿の具体的なフォーカス",
      "hook": "最初の一行のフック案",
      "format_recommendation": "short_tweet/thread/long_post/insight"
    }},
    {{
      "slot": "evening",
      "focus": "夜投稿の具体的なフォーカス",
      "hook": "最初の一行のフック案",
      "format_recommendation": "short_tweet/thread/long_post/insight"
    }}
  ],
  "key_messages": ["今日伝えたいメッセージ1", "メッセージ2", "メッセージ3"],
  "notes": ""
}}"""


class PMAgent:
    def __init__(self, config: dict):
        self.config = config
        self.client = LLMClient()
        self.brand = config.get("brand_voice", {})

    def plan_daily_strategy(self, articles: list) -> dict:
        """今日の投稿戦略を策定する"""
        print("[PM] 今日の投稿戦略を策定中...")

        today = datetime.now().strftime("%Y年%m月%d日（%A）")

        news_lines = []
        for i, a in enumerate(articles[:10], 1):
            news_lines.append(f"{i}. [{a['source']}] {a['title']}")
            if a.get("summary"):
                news_lines.append(f"   概要: {a['summary'][:150]}")
        news_summary = "\n".join(news_lines) if news_lines else "本日のニュースなし"

        brand_info = f"""名前: {self.brand.get('name', '投稿者')}
ペルソナ: {self.brand.get('persona', '')}
トーン: {', '.join(self.brand.get('tone', []))}
避けること: {', '.join(self.brand.get('avoid', []))}""".strip()

        prompt = STRATEGY_PROMPT.format(
            brand_info=brand_info,
            today=today,
            news_summary=news_summary,
        )

        try:
            text = self.client.complete(prompt, max_tokens=1500, temperature=0.8)
            text = text.strip()
            # JSONブロック除去
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            strategy = json.loads(text)
            print(f"[PM] 今日のテーマ: {strategy.get('today_theme', '')}")
            return strategy

        except Exception as e:
            print(f"[PM] 戦略策定エラー: {e}")
            return {
                "today_theme": "AIを活用した集客・売上UPの最新トレンド",
                "angle": "実践的なAIツール活用術",
                "target_emotion": "すぐに試してみたいと思う",
                "post_directions": [
                    {"slot": "morning", "focus": "今日の注目AIトレンド", "hook": "知らないと損する", "format_recommendation": "insight"},
                    {"slot": "noon",    "focus": "具体的な活用Tips",     "hook": "実は〇〇するだけで", "format_recommendation": "thread"},
                    {"slot": "evening", "focus": "深掘り考察",           "hook": "これが変わると全部変わる", "format_recommendation": "long_post"},
                ],
                "key_messages": ["AIは道具、使い方次第", "小さく始めて大きく育てる", "今日から変われる"],
                "notes": "",
            }
