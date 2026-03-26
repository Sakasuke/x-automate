#!/bin/bash
# X自動化システム - Macダブルクリック起動スクリプト
# このファイルをダブルクリックするだけで起動します

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Python3 確認
if ! command -v python3 &> /dev/null; then
    osascript -e 'display dialog "Python 3 が必要です。\nhttps://www.python.org からインストールしてください。" buttons {"OK"} default button "OK" with icon stop with title "X自動化システム"'
    exit 1
fi

# 依存パッケージの確認・インストール
echo "📦 パッケージ確認中..."
python3 -m pip install -r requirements.txt -q 2>/dev/null

# アプリ起動
echo "🚀 X自動化システム 起動..."
python3 app_gui.py
