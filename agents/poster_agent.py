"""
ポスターエージェント（投稿・スケジューリング）
X API への投稿 or ドラフトファイル保存を担当する
"""
import json
import os
from datetime import datetime
from utils.x_client import XClient
from utils.storage import Storage


class PosterAgent:
    def __init__(self, config: dict, storage: Storage):
        self.config = config
        self.storage = storage
        self.posting_mode = config.get("posting_mode", "draft")
        self.x_client = XClient(config)
        self.drafts_dir = config.get("storage", {}).get("drafts_dir", "output/drafts")
        os.makedirs(self.drafts_dir, exist_ok=True)

    def save_as_draft(self, post_data: dict, post_id: int) -> str:
        """
        投稿をドラフトファイルに保存する（手動投稿用）

        Returns:
            保存ファイルパス
        """
        slot = post_data.get("slot", "unknown")
        post_type = post_data.get("post_type", "tweet")
        today = datetime.now().strftime("%Y%m%d")
        filename = f"{today}_{slot}_{post_type}_{post_id}.txt"
        filepath = os.path.join(self.drafts_dir, filename)

        qa = post_data.get("qa_result", {})
        tweets = post_data.get("tweets", [])

        lines = [
            "=" * 60,
            f"📅 生成日時: {datetime.now().strftime('%Y/%m/%d %H:%M')}",
            f"📌 スロット: {slot}  |  形式: {post_type}",
            f"✅ QAスコア: {qa.get('overall_score', '-')}/10  "
            f"リスク: {qa.get('risk_score', '-')}/10",
            f"📝 QA総評: {qa.get('qa_summary', '')}",
            "=" * 60,
            "",
        ]

        if post_type == "thread":
            lines.append(f"【スレッド投稿 - {len(tweets)}ツイート】")
            lines.append("※ 1ツイート目から順番に投稿してください")
            lines.append("")
            for i, tweet in enumerate(tweets, 1):
                lines.append(f"--- ツイート {i}/{len(tweets)} ---")
                lines.append(tweet)
                lines.append("")
        else:
            lines.append("【投稿テキスト】")
            lines.append("")
            for tweet in tweets:
                lines.append(tweet)
                lines.append("")

        # 投稿手順を追記
        scheduled_times = self.config.get("post_schedule", [])
        slot_times = {"morning": scheduled_times[0] if scheduled_times else "07:00",
                      "noon": scheduled_times[1] if len(scheduled_times) > 1 else "12:30",
                      "evening": scheduled_times[2] if len(scheduled_times) > 2 else "21:00"}
        suggested_time = slot_times.get(slot, "07:00")

        lines += [
            "=" * 60,
            f"⏰ 推奨投稿時間: {suggested_time}",
            "💡 X の予約投稿機能で上記時間に予約してください",
            "=" * 60,
        ]

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return filepath

    def post_to_x(self, post_data: dict, post_id: int) -> list:
        """
        X API で実際に投稿する

        Returns:
            投稿したツイートIDのリスト
        """
        post_type = post_data.get("post_type", "insight")
        tweets = post_data.get("tweets", [])

        if not tweets:
            print(f"[POSTER] 投稿テキストなし (id={post_id})")
            return []

        if post_type == "thread" and len(tweets) > 1:
            tweet_ids = self.x_client.post_thread(tweets)
        else:
            tweet_id = self.x_client.post_tweet(tweets[0])
            tweet_ids = [tweet_id] if tweet_id else []

        if tweet_ids:
            self.storage.mark_post_posted(post_id, tweet_ids)
            print(f"[POSTER] 投稿成功: {len(tweet_ids)}ツイート")
        else:
            print(f"[POSTER] 投稿失敗 (id={post_id})")

        return tweet_ids

    def process_posts(self, posts: list) -> dict:
        """
        全投稿を処理する（auto: X投稿 / draft: ファイル保存）

        Returns:
            {"posted": [...], "drafts": [...], "failed": [...]}
        """
        results = {"posted": [], "drafts": [], "failed": []}

        for post_data in posts:
            slot = post_data.get("slot", "unknown")
            post_type = post_data.get("post_type", "insight")
            tweets = post_data.get("tweets", [])
            qa = post_data.get("qa_result", {})
            source_ids = post_data.get("source_article_ids", [])

            # DBに保存
            post_id = self.storage.save_post(
                post_type=post_type,
                content=post_data.get("full_text", ""),
                content_json=post_data,
                source_article_ids=source_ids,
            )
            self.storage.update_post_qa(
                post_id,
                score=qa.get("overall_score", 5),
                notes=qa.get("qa_summary", ""),
                status=post_data.get("status", "approved"),
            )

            if self.posting_mode == "auto" and self.x_client.is_connected():
                # 自動投稿モード
                tweet_ids = self.post_to_x(post_data, post_id)
                if tweet_ids:
                    results["posted"].append({"slot": slot, "tweet_ids": tweet_ids})
                else:
                    results["failed"].append({"slot": slot, "post_id": post_id})
            else:
                # ドラフト保存モード
                filepath = self.save_as_draft(post_data, post_id)
                results["drafts"].append({"slot": slot, "filepath": filepath})
                print(f"[POSTER] ドラフト保存: {filepath}")

            # 使用した記事をマーク
            if source_ids:
                self.storage.mark_articles_used(source_ids)

        return results

    def print_summary(self, results: dict, strategy: dict):
        """実行結果サマリーを表示する"""
        print("\n" + "=" * 60)
        print("📊 本日の投稿サマリー")
        print("=" * 60)
        print(f"📌 今日のテーマ: {strategy.get('today_theme', '-')}")
        print(f"🎯 切り口: {strategy.get('angle', '-')}")
        print()

        if results["posted"]:
            print(f"✅ 自動投稿: {len(results['posted'])}件")
            for r in results["posted"]:
                print(f"   - {r['slot']}: {r['tweet_ids']}")

        if results["drafts"]:
            print(f"📝 ドラフト保存: {len(results['drafts'])}件")
            for r in results["drafts"]:
                print(f"   - {r['slot']}: {r['filepath']}")

        if results["failed"]:
            print(f"❌ 失敗: {len(results['failed'])}件")

        print()
        print(f"📁 ドラフトフォルダ: {os.path.abspath(self.drafts_dir)}")
        print("=" * 60)
