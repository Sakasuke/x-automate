"""
X自動化システム - メインオーケストレーター
4エージェントが協調してコンテンツを生成・投稿する

使い方:
  python main.py          # 今すぐ実行（1回）
  python main.py --dry    # ドラフト保存のみ（テスト用）
  python main.py --slot morning  # 特定スロットのみ生成
"""
import os
import sys
import yaml
import argparse
from dotenv import load_dotenv

# .env 読み込み
load_dotenv()

# プロジェクトルートをパスに追加
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.storage import Storage
from agents.pm_agent import PMAgent
from agents.data_agent import DataAgent
from agents.content_agent import ContentAgent
from agents.qa_agent import QAAgent
from agents.poster_agent import PosterAgent


def load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_workflow(config: dict, target_slot: str = None):
    """
    メインワークフローを実行する

    Args:
        config: 設定辞書
        target_slot: 特定スロットのみ実行する場合（morning/noon/evening）
    """
    print("\n🚀 X自動化システム 起動")
    print("=" * 60)

    # ストレージ初期化
    db_path = config.get("storage", {}).get("db_path", "output/x_automation.db")
    storage = Storage(db_path)

    # 1. データエージェント: ニュース収集
    print("\n📡 [STEP 1/4] データ収集...")
    data_agent = DataAgent(config, storage)
    raw_articles = data_agent.collect_trending_topics()
    filtered_articles = data_agent.filter_relevant_articles(raw_articles)

    if not filtered_articles:
        print("⚠️  関連記事が見つかりませんでした。デフォルトテーマで続行します。")

    # 2. PMエージェント: 戦略策定
    print("\n🧠 [STEP 2/4] 今日の戦略策定...")
    pm_agent = PMAgent(config)
    strategy = pm_agent.plan_daily_strategy(filtered_articles)

    # target_slot が指定されている場合はフィルタリング
    if target_slot:
        strategy["post_directions"] = [
            d for d in strategy.get("post_directions", [])
            if d.get("slot") == target_slot
        ]
        print(f"📌 スロット '{target_slot}' のみ処理します")

    # 3. コンテンツエージェント: 投稿生成
    print("\n✍️  [STEP 3/4] コンテンツ生成...")
    content_agent = ContentAgent(config)
    posts = content_agent.generate_all_posts(filtered_articles, strategy)

    if not posts:
        print("❌ コンテンツ生成に失敗しました")
        return

    # 4. QAエージェント: 品質チェック
    print("\n🔍 [STEP 4/4] QAレビュー...")
    qa_agent = QAAgent(config)
    reviewed_posts = qa_agent.review_all_posts(posts)

    # 5. ポスターエージェント: 投稿 or ドラフト保存
    print("\n📤 [最終] 投稿処理...")
    poster_agent = PosterAgent(config, storage)
    results = poster_agent.process_posts(reviewed_posts)

    # サマリー表示
    poster_agent.print_summary(results, strategy)

    # クリーンアップ
    retention = config.get("storage", {}).get("retention_days", 30)
    storage.cleanup_old_records(retention)

    return results


def main():
    parser = argparse.ArgumentParser(description="X自動化システム")
    parser.add_argument("--dry", action="store_true",
                        help="ドラフト保存モードで強制実行（自動投稿しない）")
    parser.add_argument("--slot", choices=["morning", "noon", "evening"],
                        help="特定のスロットのみ実行")
    args = parser.parse_args()

    # 設定読み込み
    config = load_config()

    # --dry フラグが指定された場合はdraftモードに強制変更
    if args.dry:
        config["posting_mode"] = "draft"
        print("🔧 ドラフトモードで実行します")

    # 実行
    run_workflow(config, target_slot=args.slot)


if __name__ == "__main__":
    main()
