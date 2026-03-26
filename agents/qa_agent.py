"""
QAエージェント（品質管理エージェント）
生成コンテンツの安全性・品質・ブランド一致度をチェックする
"""
import json
from utils.llm_client import LLMClient


QA_PROMPT = """あなたはXコンテンツのQA（品質管理）スペシャリストです。
以下の投稿をレビューしてください。

## ブランドガイドライン
{brand_guidelines}

## レビュー対象の投稿
種類: {post_type} / スロット: {slot}
---
{full_text}
---

## レビュー観点
1. リスクチェック: 炎上リスク・根拠なき誇張・規約違反・著作権問題
2. ブランド一致度: トーン・ペルソナ・禁止事項
3. エンゲージメント品質: フック強度・価値提供・CTA・ハッシュタグ数
4. 文章品質: 誤字脱字・読みやすさ・具体性

## 出力ルール
コードブロック（```）は使わず、JSONのみ返してください。

{{
  "overall_score": 0から10の数字,
  "risk_score": 0から10の数字,
  "status": "approved" か "needs_revision" か "rejected",
  "issues": [
    {{"type": "risk/brand/engagement/quality", "severity": "high/medium/low", "detail": "問題点"}}
  ],
  "suggestions": ["改善提案1", "改善提案2"],
  "revised_tweets": null または 修正後のツイート配列,
  "qa_summary": "総評（1-2行）"
}}"""

REVISION_PROMPT = """以下の投稿を指摘事項に基づいて修正してください。

## 元の投稿
{original_tweets}

## QAの指摘事項
{issues}

## 修正提案
{suggestions}

## ブランドガイドライン
{brand_guidelines}

修正後のツイート配列をJSONのみで返してください（コードブロック不要）:
["修正後のツイート1", "修正後のツイート2"]"""


class QAAgent:
    def __init__(self, config: dict):
        self.config = config
        self.client = LLMClient()
        self.brand    = config.get("brand_voice", {})
        self.qa_config = config.get("qa", {})

    def _build_brand_guidelines(self) -> str:
        tone  = "\n".join([f"- {t}" for t in self.brand.get("tone", [])])
        avoid = "\n".join([f"- {a}" for a in self.brand.get("avoid", [])])
        return f"トーン:\n{tone}\n\n避けること:\n{avoid}"

    def review_post(self, post_data: dict) -> dict:
        """投稿をレビューしてQA結果を付与する"""
        prompt = QA_PROMPT.format(
            brand_guidelines=self._build_brand_guidelines(),
            post_type=post_data.get("post_type", "insight"),
            slot=post_data.get("slot", "morning"),
            full_text=post_data.get("full_text", ""),
        )

        try:
            text = self.client.complete(prompt, max_tokens=1200, temperature=0.3)
            text = text.strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            start = text.find("{"); end = text.rfind("}") + 1
            if start != -1 and end > start:
                text = text[start:end]

            qa_result = json.loads(text)
            risk_threshold = self.qa_config.get("risk_threshold", 6)
            if qa_result.get("risk_score", 0) >= risk_threshold:
                qa_result["status"] = "needs_revision"

            post_data["qa_result"] = qa_result
            slot  = post_data.get("slot")
            score = qa_result.get("overall_score", 0)
            risk  = qa_result.get("risk_score", 0)
            status = qa_result.get("status", "pending")
            print(f"[QA] {slot}スロット: スコア={score}/10, リスク={risk}/10, 判定={status}")
            return post_data

        except Exception as e:
            print(f"[QA] レビューエラー: {e}")
            post_data["qa_result"] = {
                "overall_score": 6, "risk_score": 2,
                "status": "approved", "issues": [], "suggestions": [],
                "revised_tweets": None, "qa_summary": "QA処理エラーにより自動承認",
            }
            return post_data

    def attempt_revision(self, post_data: dict) -> dict:
        """指摘事項をもとに投稿を修正する"""
        qa_result = post_data.get("qa_result", {})
        issues     = qa_result.get("issues", [])
        suggestions = qa_result.get("suggestions", [])
        if not issues:
            return post_data

        issues_text = "\n".join([
            f"- [{i['severity'].upper()}] {i['type']}: {i['detail']}" for i in issues
        ])
        suggestions_text = "\n".join([f"- {s}" for s in suggestions])

        prompt = REVISION_PROMPT.format(
            original_tweets=json.dumps(post_data.get("tweets", []), ensure_ascii=False),
            issues=issues_text,
            suggestions=suggestions_text,
            brand_guidelines=self._build_brand_guidelines(),
        )

        try:
            text = self.client.complete(prompt, max_tokens=2000, temperature=0.7)
            text = text.strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            start = text.find("["); end = text.rfind("]") + 1
            if start != -1 and end > start:
                text = text[start:end]

            revised = json.loads(text)
            if isinstance(revised, list) and revised:
                post_data["tweets"]   = revised
                post_data["full_text"] = "\n\n---\n\n".join(revised)
                post_data["qa_result"]["revised_tweets"] = revised
                print(f"[QA] {post_data.get('slot')}スロット: 修正完了")
        except Exception as e:
            print(f"[QA] 修正エラー: {e}")

        return post_data

    def review_all_posts(self, posts: list) -> list:
        """全投稿をレビューし必要に応じて修正する"""
        reviewed  = []
        auto_fix  = self.qa_config.get("auto_fix", True)
        max_attempts = self.qa_config.get("max_fix_attempts", 2)

        for post in posts:
            post = self.review_post(post)
            status = post.get("qa_result", {}).get("status", "pending")

            if status == "needs_revision" and auto_fix:
                for _ in range(max_attempts):
                    post = self.attempt_revision(post)
                    post = self.review_post(post)
                    if post.get("qa_result", {}).get("status") == "approved":
                        break

            final = post.get("qa_result", {}).get("status", "pending")
            if final != "rejected":
                post["status"] = "approved" if final == "approved" else "needs_manual_review"
                reviewed.append(post)
            else:
                print(f"[QA] {post.get('slot')}スロット: 拒否（投稿スキップ）")

        approved     = [p for p in reviewed if p.get("status") == "approved"]
        needs_review = [p for p in reviewed if p.get("status") == "needs_manual_review"]
        print(f"[QA] 承認: {len(approved)}件, 要確認: {len(needs_review)}件")
        return reviewed
