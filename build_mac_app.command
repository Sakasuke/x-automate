#!/bin/bash
# X自動化システム - .app バンドル作成スクリプト
# 実行すると dist/ フォルダに X自動化システム.app が生成されます

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "=========================================="
echo "  X自動化システム .app ビルド"
echo "=========================================="

# PyInstaller インストール
echo "📦 PyInstaller をインストール中..."
python3 -m pip install pyinstaller -q

# ビルド実行
echo "🔨 ビルド中（2〜3分かかります）..."
python3 -m PyInstaller \
    --windowed \
    --name "X自動化システム" \
    --icon NONE \
    --add-data "config.yaml:." \
    --add-data "agents:agents" \
    --add-data "utils:utils" \
    --hidden-import "anthropic" \
    --hidden-import "tweepy" \
    --hidden-import "feedparser" \
    --hidden-import "yaml" \
    --hidden-import "schedule" \
    --hidden-import "dotenv" \
    --onedir \
    app_gui.py

if [ -d "dist/X自動化システム.app" ]; then
    echo ""
    echo "✅ ビルド完了！"
    echo "📁 場所: dist/X自動化システム.app"
    echo ""
    echo "Applications フォルダに移動して使用できます:"
    echo "  cp -r dist/X自動化システム.app /Applications/"
    echo ""
    open dist/
else
    echo "❌ ビルド失敗。エラーを確認してください。"
fi
