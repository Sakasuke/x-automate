"""
スケジューラー
毎日指定時刻に main.py を実行する

使い方:
  python scheduler.py         # スケジューラー起動（常駐）
  python scheduler.py --now   # 今すぐ実行してスケジューラー開始

Windows Task Scheduler や cron でも代替可能:
  cron設定例: 0 6 * * * cd /path/to/x-automation && python main.py
"""
import os
import sys
import time
import schedule
import yaml
import argparse
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import run_workflow, load_config


def run_daily():
    """毎日実行するタスク"""
    print(f"\n⏰ [{datetime.now().strftime('%Y-%m-%d %H:%M')}] 定期実行開始")
    try:
        config = load_config()
        run_workflow(config)
    except Exception as e:
        print(f"❌ 実行エラー: {e}")


def setup_schedule(config: dict):
    """設定ファイルからスケジュールを設定する"""
    post_schedule = config.get("post_schedule", ["07:00", "12:30", "21:00"])
    posting_mode = config.get("posting_mode", "draft")

    if posting_mode == "auto":
        # 自動投稿モード: 各スロット時刻に投稿
        slots = ["morning", "noon", "evening"]
        for i, time_str in enumerate(post_schedule[:3]):
            slot = slots[i] if i < len(slots) else f"slot{i}"
            print(f"  📅 {time_str} → {slot}スロット投稿")

        # 朝に全コンテンツを生成（一括生成 → 時刻に投稿）
        # シンプルな実装: 1日1回の実行
        daily_time = post_schedule[0] if post_schedule else "06:30"
        # 投稿時刻の30分前に生成
        h, m = map(int, daily_time.split(":"))
        gen_m = m - 30
        gen_h = h
        if gen_m < 0:
            gen_m += 60
            gen_h -= 1
        gen_time = f"{gen_h:02d}:{gen_m:02d}"

        schedule.every().day.at(gen_time).do(run_daily)
        print(f"\n⏰ スケジュール設定完了 (自動投稿モード)")
        print(f"  📝 コンテンツ生成: 毎日 {gen_time}")
    else:
        # ドラフトモード: 毎朝6:30に生成
        gen_time = "06:30"
        schedule.every().day.at(gen_time).do(run_daily)
        print(f"\n⏰ スケジュール設定完了 (ドラフトモード)")
        print(f"  📝 毎日 {gen_time} にコンテンツ生成 → output/drafts/ に保存")
        print(f"  👉 保存されたドラフトをXの予約投稿機能で設定してください")
        print(f"     推奨投稿時刻: {', '.join(post_schedule)}")


def main():
    parser = argparse.ArgumentParser(description="X自動化スケジューラー")
    parser.add_argument("--now", action="store_true",
                        help="今すぐ1回実行してからスケジューラーを開始する")
    args = parser.parse_args()

    config = load_config()
    posting_mode = config.get("posting_mode", "draft")

    print("=" * 60)
    print("🤖 X自動化システム - スケジューラー")
    print("=" * 60)
    print(f"  投稿モード: {'🚀 自動投稿' if posting_mode == 'auto' else '📝 ドラフト保存'}")
    print(f"  ドラフト保存先: {os.path.abspath(config.get('storage', {}).get('drafts_dir', 'output/drafts'))}")

    # スケジュール設定
    setup_schedule(config)

    # --now オプション: 今すぐ1回実行
    if args.now:
        print("\n▶️  今すぐ実行します...")
        run_daily()

    print("\n✅ スケジューラー稼働中（Ctrl+C で停止）")

    # メインループ
    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    main()
