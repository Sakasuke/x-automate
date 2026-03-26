"""
X (Twitter) API クライアント
tweepy を使って投稿・スレッド・メディアをハンドリングする
"""
import tweepy
import time
import os
from typing import Optional


class XClient:
    def __init__(self, config: dict):
        self.config = config
        self._client = None
        self._api = None
        self._init_client()

    def _init_client(self):
        """tweepy クライアントを初期化"""
        bearer = os.environ.get("X_BEARER_TOKEN")
        api_key = os.environ.get("X_API_KEY")
        api_secret = os.environ.get("X_API_SECRET")
        access_token = os.environ.get("X_ACCESS_TOKEN")
        access_secret = os.environ.get("X_ACCESS_TOKEN_SECRET")

        if not all([api_key, api_secret, access_token, access_secret]):
            print("[XClient] 警告: X API 認証情報が未設定です。draft モードで動作します。")
            return

        try:
            # v2 クライアント（投稿用）
            self._client = tweepy.Client(
                bearer_token=bearer,
                consumer_key=api_key,
                consumer_secret=api_secret,
                access_token=access_token,
                access_token_secret=access_secret,
                wait_on_rate_limit=True,
            )
            # v1.1 API（メディアアップロード用）
            auth = tweepy.OAuth1UserHandler(api_key, api_secret, access_token, access_secret)
            self._api = tweepy.API(auth)
            print("[XClient] X API 接続成功")
        except Exception as e:
            print(f"[XClient] 接続エラー: {e}")

    def is_connected(self) -> bool:
        return self._client is not None

    def post_tweet(self, text: str, reply_to_id: str = None) -> Optional[str]:
        """
        単体ツイートを投稿する

        Returns:
            tweet_id (str) or None
        """
        if not self._client:
            print(f"[XClient] [DRY RUN] ツイート投稿:\n{text[:100]}...")
            return "dry_run_id"

        min_wait = self.config.get("rate_limits", {}).get("min_wait_between_posts", 30)
        max_retries = self.config.get("rate_limits", {}).get("max_retries", 3)

        for attempt in range(max_retries):
            try:
                kwargs = {"text": text}
                if reply_to_id:
                    kwargs["in_reply_to_tweet_id"] = reply_to_id

                response = self._client.create_tweet(**kwargs)
                tweet_id = str(response.data["id"])
                print(f"[XClient] ツイート投稿成功: {tweet_id}")
                time.sleep(min_wait)
                return tweet_id

            except tweepy.TooManyRequests:
                wait = 60 * (attempt + 1)
                print(f"[XClient] レート制限。{wait}秒待機...")
                time.sleep(wait)
            except Exception as e:
                print(f"[XClient] 投稿エラー (試行{attempt+1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(15)

        return None

    def post_thread(self, tweets: list) -> list:
        """
        ツリー（スレッド）投稿する

        Args:
            tweets: ツイートテキストのリスト

        Returns:
            投稿済みツイートIDのリスト
        """
        tweet_ids = []
        reply_to = None

        for i, text in enumerate(tweets):
            tweet_id = self.post_tweet(text, reply_to_id=reply_to)
            if tweet_id:
                tweet_ids.append(tweet_id)
                reply_to = tweet_id
            else:
                print(f"[XClient] スレッド {i+1}枚目で失敗")
                break

        return tweet_ids

    def post_long_tweet(self, text: str) -> Optional[str]:
        """
        長文ツイート（ブルーバッジ専用、最大25000文字）
        通常のcreate_tweetで送信するだけ
        """
        return self.post_tweet(text)

    def verify_credentials(self) -> bool:
        """認証情報を検証する"""
        if not self._client:
            return False
        try:
            me = self._client.get_me()
            print(f"[XClient] 認証OK: @{me.data.username}")
            return True
        except Exception as e:
            print(f"[XClient] 認証失敗: {e}")
            return False
