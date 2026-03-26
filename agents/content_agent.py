"""
コンテンツエージェント（コア開発エージェント）
Gemini 1.5 Pro を使って投稿コンテンツを生成する

Xアルゴリズム対応ポイント:
- 最初の1行（フック）が最重要 → impressions決定
- エンゲージメント（返信・リツイート・いいね）がリーチに直結
- 長文・スレッドは滞在時間を増やしランキング上昇
- 一貫したテーマでフォロワーの期待値を形成
"""
import json
from datetime import datetime
from utils.llm_client import LLMClient, MODEL_QUALITY


TWEET_SYSTEM = """あなたは「AI×マーケティング×集客・売上UP」専門のXコンテンツクリエイターです。
以下のブランドボイスでコンテンツを生成してください。

## ブランドボイス
{brand_info}

## Xアルゴリズム対応の投稿原則
1. 最初の1行（フック）: 読者が「続きを読みたい」と思う一文。数字/質問/逆説的表現が効果的
2. 中身: 具体的・実践的・データに基づく内容
3. 締め: 行動促進（「試してみて」「〇〇してますか？」など）
4. ハッシュタグ: 末尾に2-3個のみ（多すぎるとスパム判定）
5. 絵文字: 適度に使用（1投稿3-5個程度）

## 投稿形式
- short_tweet: 140-280文字、インパクト重視
- insight: 300-800文字、独自視点の考察
- thread: 複数ツイートのスレッド（各ツイート200-400文字）
- long_post: 800-2500文字、深掘り解説（ブルーバッジ専用）"""

CONTENT_PROMPT = """## 今日の戦略
{strategy}

## 参考にするトレンド情報
{articles}

## 生成する投稿
スロット: {slot}
フォーカス: {focus}
フック案: {hook}
形式: {post_type}
{extra_instructions}

## 出力ルール
- 必ずJSON形式のみで返すこと
- コードブロック（```）は一切使わないこと
- 日本語で書くこと

{{
  "post_type": "{post_type}",
  "slot": "{slot}",
  "tweets": [
    "1ツイート目のテキスト（スレッドの場合は複数、それ以外は1件）"
  ],
  "hashtags": ["#ハッシュタグ1", "#ハッシュタグ2"],
  "full_text": "全テキスト結合版",
  "target_emotion": "読者に感じてほしいこと",
  "hook_strength": 1から10の数字
}}"""

THREAD_EXTRA = """スレッド構成ガイド:
- 1ツイート目: 最強のフック（「〇〇を知らないと損する理由」など）
- 2-3ツイート目: 問題提起・現状
- 4-6ツイート目: 解決策・具体例・データ
- 最後のツイート: まとめ + フォロー促進
各ツイートは独立して読めるが、流れがある構成にすること。"""


class ContentAgent:
    def __init__(self, config: dict):
        self.config = config
        # コンテンツ生成には品質重視モデルを使用
        self.client = LLMClient()
        self.brand = config.get("brand_voice", {})

    def _build_brand_info(self) -> str:
        tone = "\n".join([f"- {t}" for t in self.brand.get("tone", [])])
        avoid = "\n".join([f"- {a}" for a in self.brand.get("avoid", [])])
        return f"""名前: {self.brand.get('name', '投稿者')}
ペルソナ: {self.brand.get('persona', '')}

話し方のトーン:
{tone}

避けること:
{avoid}"""

    def _build_articles_text(self, articles: list) -> str:
        if not articles:
            return "本日の参考記事なし"
        lines = []
        for i, a in enumerate(articles[:5], 1):
            lines.append(f"{i}. 【{a['source']}】{a['title']}")
            if a.get("summary"):
                lines.append(f"   {a['summary'][:200]}")
        return "\n".join(lines)

    def _get_hashtags(self, count: int = 3) -> list:
        import random
        always  = self.config.get("topics", {}).get("hashtags", {}).get("always_use", [])
        rotating = self.config.get("topics", {}).get("hashtags", {}).get("rotating", [])
        extras = random.sample(rotating, min(count - len(always), len(rotating)))
        return always + extras

    def generate_post(self, slot: str, direction: dict, articles: list, strategy: dict) -> dict:
        """指定スロット・方向性に基づいて投稿を生成する"""
        post_type = direction.get("format_recommendation", "insight")
        focus = direction.get("focus", "AIマーケティングのトレンド")
        hook  = direction.get("hook", "")

        extra = ""
        if post_type == "thread":
            thread_count = self.config.get("daily_posts", {}).get(
                "types", {}).get(slot, {}).get("thread_count", 4)
            extra = THREAD_EXTRA + f"\nスレッド数: {thread_count}ツイート"
        elif post_type == "long_post":
            max_chars = self.config.get("daily_posts", {}).get(
                "types", {}).get(slot, {}).get("max_chars", 2000)
            extra = f"長文投稿です。{max_chars}文字程度で書いてください。見出し・箇条書きを活用してください。"

        system = TWEET_SYSTEM.format(brand_info=self._build_brand_info())

        strategy_text = f"""今日のテーマ: {strategy.get('today_theme', '')}
切り口: {strategy.get('angle', '')}
今日のキーメッセージ: {', '.join(strategy.get('key_messages', []))}"""

        prompt = CONTENT_PROMPT.format(
            strategy=strategy_text,
            articles=self._build_articles_text(articles),
            slot=slot,
            focus=focus,
            hook=hook,
            post_type=post_type,
            extra_instructions=extra,
        )

        print(f"[CONTENT] {slot}スロット ({post_type}) のコンテンツ生成中...")

        try:
            text = self.client.complete(
                prompt,
                system=system,
                model=MODEL_QUALITY,   # gemini-1.5-pro で品質重視
                max_tokens=3000,
                temperature=0.9,
            )
            text = text.strip()

            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            # JSON開始位置を探す
            start = text.find("{")
            end   = text.rfind("}") + 1
            if start != -1 and end > start:
                text = text[start:end]

            content_data = json.loads(text)

            # ハッシュタグを末尾に追加
            hashtags = self._get_hashtags(3)
            content_data["hashtags"] = hashtags

            if content_data.get("tweets"):
                last_tweet = content_data["tweets"][-1]
                tag_str = " ".join(hashtags)
                if len(last_tweet) + len(tag_str) + 2 < 25000:
                    content_data["tweets"][-1] = last_tweet + "\n\n" + tag_str

            content_data["full_text"]    = "\n\n---\n\n".join(content_data.get("tweets", []))
            content_data["slot"]         = slot
            content_data["generated_at"] = datetime.now().isoformat()

            hook_strength = content_data.get("hook_strength", 5)
            print(f"[CONTENT] 生成完了 フック強度: {hook_strength}/10")
            return content_data

        except Exception as e:
            print(f"[CONTENT] 生成エラー ({slot}): {e}")
            return self._fallback_post(slot, post_type, focus, self._get_hashtags(3))

    def _fallback_post(self, slot: str, post_type: str, focus: str, hashtags: list) -> dict:
        tweet = (f"【{focus}】\n\nAIを活用したマーケティングの最前線をお届けします。\n\n"
                 f"詳しくはプロフィールのリンクから。\n\n{' '.join(hashtags)}")
        return {
            "post_type": post_type, "slot": slot,
            "tweets": [tweet], "hashtags": hashtags,
            "full_text": tweet, "target_emotion": "興味を持ってもらう",
            "hook_strength": 3, "generated_at": datetime.now().isoformat(),
        }

    def generate_all_posts(self, articles: list, strategy: dict) -> list:
        """全スロットの投稿を生成する"""
        all_posts = []
        for direction in strategy.get("post_directions", []):
            slot = direction.get("slot", "morning")
            post_data = self.generate_post(slot, direction, articles, strategy)
            post_data["source_article_ids"] = [a["id"] for a in articles if "id" in a]
            all_posts.append(post_data)
        return all_posts
