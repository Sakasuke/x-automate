"""
SQLiteストレージ管理
収集記事・生成投稿・投稿履歴を管理する
"""
import sqlite3
import json
import os
from datetime import datetime, timedelta
from typing import Optional


class Storage:
    def __init__(self, db_path: str):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS collected_articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    url TEXT UNIQUE,
                    summary TEXT,
                    source TEXT,
                    collected_at TEXT DEFAULT (datetime('now', 'localtime')),
                    used INTEGER DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS generated_posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_json TEXT,
                    status TEXT DEFAULT 'pending',
                    qa_score REAL,
                    qa_notes TEXT,
                    source_article_ids TEXT,
                    scheduled_time TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    posted_at TEXT
                );

                CREATE TABLE IF NOT EXISTS posted_content (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_id INTEGER,
                    tweet_ids TEXT,
                    post_type TEXT,
                    content_preview TEXT,
                    posted_at TEXT DEFAULT (datetime('now', 'localtime')),
                    FOREIGN KEY (post_id) REFERENCES generated_posts(id)
                );
            """)

    # --- Articles ---
    def save_article(self, title: str, url: str, summary: str, source: str) -> Optional[int]:
        try:
            with self._get_conn() as conn:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO collected_articles (title, url, summary, source) VALUES (?,?,?,?)",
                    (title, url, summary, source)
                )
                return cur.lastrowid
        except Exception:
            return None

    def get_unused_articles(self, limit: int = 10) -> list:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM collected_articles WHERE used=0 ORDER BY collected_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_articles_used(self, article_ids: list):
        if not article_ids:
            return
        placeholders = ",".join("?" * len(article_ids))
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE collected_articles SET used=1 WHERE id IN ({placeholders})",
                article_ids
            )

    # --- Generated Posts ---
    def save_post(self, post_type: str, content: str, content_json: dict,
                  source_article_ids: list, scheduled_time: str = None) -> int:
        with self._get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO generated_posts
                   (post_type, content, content_json, source_article_ids, scheduled_time)
                   VALUES (?,?,?,?,?)""",
                (
                    post_type,
                    content,
                    json.dumps(content_json, ensure_ascii=False),
                    json.dumps(source_article_ids),
                    scheduled_time
                )
            )
            return cur.lastrowid

    def update_post_qa(self, post_id: int, score: float, notes: str, status: str):
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE generated_posts SET qa_score=?, qa_notes=?, status=? WHERE id=?",
                (score, notes, status, post_id)
            )

    def update_post_content(self, post_id: int, content: str, content_json: dict):
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE generated_posts SET content=?, content_json=? WHERE id=?",
                (content, json.dumps(content_json, ensure_ascii=False), post_id)
            )

    def get_approved_posts(self) -> list:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM generated_posts WHERE status='approved' ORDER BY scheduled_time ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def mark_post_posted(self, post_id: int, tweet_ids: list):
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE generated_posts SET status='posted', posted_at=datetime('now','localtime') WHERE id=?",
                (post_id,)
            )
            conn.execute(
                """INSERT INTO posted_content (post_id, tweet_ids, post_type, content_preview)
                   SELECT ?, ?, post_type, substr(content, 1, 100)
                   FROM generated_posts WHERE id=?""",
                (post_id, json.dumps(tweet_ids), post_id)
            )

    def cleanup_old_records(self, retention_days: int = 30):
        cutoff = (datetime.now() - timedelta(days=retention_days)).strftime("%Y-%m-%d")
        with self._get_conn() as conn:
            conn.execute(
                "DELETE FROM collected_articles WHERE collected_at < ? AND used=1",
                (cutoff,)
            )
            conn.execute(
                "DELETE FROM posted_content WHERE posted_at < ?",
                (cutoff,)
            )

    def get_today_post_count(self) -> int:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) as cnt FROM posted_content WHERE date(posted_at)=date('now','localtime')"
            ).fetchone()
        return row["cnt"] if row else 0
