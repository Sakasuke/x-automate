# X自動化システム — AI×マーケティング×集客・売上UP

4エージェント構成でXの投稿を自動生成・管理するシステムです。

## チーム構成

| エージェント | 役割 | 使用モデル |
|---|---|---|
| **PMエージェント** | 今日の投稿戦略・テーマを策定 | Claude Haiku 4.5 |
| **データエージェント** | RSS/NewsAPIからトレンド収集・整形 | Claude Haiku 4.5 |
| **コンテンツエージェント** | 投稿本文をブランドボイスで生成 | Claude **Opus 4.6** (Adaptive Thinking) |
| **QAエージェント** | リスク・品質・ブランド一致度チェック | Claude Haiku 4.5 |

---

## 必要なもの（APIキー）

### 必須
| サービス | 用途 | 取得先 |
|---|---|---|
| **Anthropic API Key** | Claude によるコンテンツ生成 | https://console.anthropic.com/settings/keys |

### 自動投稿する場合（オプション）
| サービス | 用途 | 取得先 | 費用 |
|---|---|---|---|
| **X Developer Account** | 自動投稿 | https://developer.x.com/ | Basic プラン: $100/月 |
| X Bearer Token | X API 認証 | Developer Portal | |
| X API Key / Secret | X API 認証 | Developer Portal | |
| X Access Token / Secret | X API 認証 | Developer Portal | |

### オプション
| サービス | 用途 | 取得先 | 費用 |
|---|---|---|---|
| **NewsAPI Key** | より多くのニュースソース | https://newsapi.org/ | 無料プランあり |

> **Note**: 自動投稿なしでも、ドラフト保存 → Xの予約投稿機能で完全に運用できます。

---

## セットアップ

```bash
# 1. 依存パッケージをインストール
cd x-automation
pip install -r requirements.txt

# 2. 環境変数を設定
cp .env.example .env
# .env をエディタで開いてAPIキーを入力

# 3. config.yaml で設定を調整
# - posting_mode: "draft" (手動) or "auto" (X API自動投稿)
# - brand_voice.name: あなたの名前に変更
# - brand_voice.persona: あなたのキャラクター設定に変更
```

---

## 使い方

### 今すぐテスト実行（ドラフト保存）
```bash
python main.py --dry
```

### 特定スロットのみ生成
```bash
python main.py --slot morning   # 朝投稿のみ
python main.py --slot noon      # 昼投稿のみ
python main.py --slot evening   # 夜投稿のみ
```

### 毎日の定期実行（スケジューラー起動）
```bash
python scheduler.py          # スケジューラー常駐起動
python scheduler.py --now    # 今すぐ実行 + スケジューラー起動
```

---

## 投稿モード

### 📝 ドラフトモード（推奨スタート）
```yaml
# config.yaml
posting_mode: draft
```
- `output/drafts/` にテキストファイルで保存
- Xの予約投稿機能（ブルーバッジ有り）でそのまま貼り付け可能
- 推奨投稿時刻も記載されます

### 🚀 自動投稿モード
```yaml
# config.yaml
posting_mode: auto
```
- X API（Basic プラン: $100/月）が必要
- `.env` に全X API認証情報を設定
- QAを通過したコンテンツを自動投稿

---

## 投稿スケジュール（Xアルゴリズム対応）

| 時刻 | スロット | 狙い |
|---|---|---|
| 07:00 | 朝 (morning) | 通勤時間帯の情報収集層を狙う |
| 12:30 | 昼 (noon) | 昼休みのスクロールタイム |
| 21:00 | 夜 (evening) | 最高エンゲージメント時間帯 |

---

## 投稿形式

| 形式 | 文字数 | 特徴 |
|---|---|---|
| `insight` | 300-800文字 | 独自視点の考察・ブルーバッジ長文 |
| `thread` | 各200-400文字 × 4-6枚 | スレッド投稿・深掘り型 |
| `long_post` | 800-2500文字 | 詳細解説・ブルーバッジ専用 |
| `short_tweet` | 140-280文字 | 拡散狙いの短文 |

---

## ファイル構成

```
x-automation/
├── main.py              # メイン実行スクリプト
├── scheduler.py         # 定期実行スケジューラー
├── config.yaml          # 設定ファイル（カスタマイズはここ）
├── .env                 # APIキー（要作成）
├── requirements.txt     # Python依存パッケージ
│
├── agents/              # 4エージェント
│   ├── pm_agent.py      # PM・戦略策定
│   ├── data_agent.py    # データ収集
│   ├── content_agent.py # コンテンツ生成（Opus 4.6）
│   ├── qa_agent.py      # QAレビュー
│   └── poster_agent.py  # 投稿処理
│
├── utils/               # ユーティリティ
│   ├── storage.py       # SQLiteストレージ
│   ├── rss_collector.py # RSS収集
│   └── x_client.py      # X API クライアント
│
└── output/
    ├── x_automation.db  # データベース（自動生成）
    └── drafts/          # ドラフトファイル保存先
```
