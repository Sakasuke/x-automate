#!/usr/bin/env python3
"""
X自動化システム - GUI アプリ (Mac / Windows 共通)
ダブルクリックで起動。ターミナル不要。
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import os
import sys
import subprocess
import queue
import io
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
ENV_FILE = BASE_DIR / ".env"
CONFIG_FILE = BASE_DIR / "config.yaml"

sys.path.insert(0, str(BASE_DIR))

# ─────────────────────────────────────────
# カラーパレット（ダークモード対応）
# ─────────────────────────────────────────
BG = "#1e1e2e"
BG2 = "#2a2a3e"
ACCENT = "#7c6af7"
ACCENT2 = "#5dd0c8"
TEXT = "#e0e0f0"
TEXT2 = "#9090b0"
GREEN = "#4ec97e"
RED = "#f47067"
YELLOW = "#e5c07b"
BORDER = "#3a3a5c"


class StdoutRedirector:
    """print() の出力をキューにリダイレクトする"""
    def __init__(self, q: queue.Queue):
        self.queue = q

    def write(self, text):
        if text and text.strip():
            self.queue.put(text)

    def flush(self):
        pass


# ─────────────────────────────────────────
# メインアプリクラス
# ─────────────────────────────────────────
class XAutomationApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.log_queue: queue.Queue = queue.Queue()
        self.running = False

        self._setup_window()
        self._setup_styles()
        self._setup_header()
        self._setup_notebook()
        self._setup_statusbar()

        self._load_env()
        self._load_config()
        self._populate_settings()
        self._refresh_drafts()
        self._start_log_reader()
        self._check_api_key_on_start()

    # ─── ウィンドウ基本設定 ────────────────
    def _setup_window(self):
        self.root.title("X 自動化システム")
        self.root.geometry("920x680")
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        self.root.minsize(700, 500)
        # Dock アイコン（Mac）
        try:
            self.root.iconphoto(True, tk.PhotoImage(data=""))
        except Exception:
            pass

    def _setup_styles(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(".", background=BG, foreground=TEXT, font=("Helvetica Neue", 13))
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab",
                         background=BG2, foreground=TEXT2,
                         padding=[18, 8], font=("Helvetica Neue", 12))
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", "#ffffff")])
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("TEntry", fieldbackground=BG2, foreground=TEXT, insertcolor=TEXT)
        style.configure("TButton",
                         background=ACCENT, foreground="#ffffff",
                         font=("Helvetica Neue", 13, "bold"), padding=[14, 8])
        style.map("TButton",
                  background=[("active", "#9a89ff"), ("disabled", BORDER)])
        style.configure("Small.TButton",
                         font=("Helvetica Neue", 11), padding=[10, 5])
        style.configure("TCheckbutton", background=BG, foreground=TEXT)
        style.configure("TCombobox", fieldbackground=BG2, foreground=TEXT)
        style.configure("TScrollbar", background=BG2, troughcolor=BG)
        style.configure("TSeparator", background=BORDER)
        style.configure("Header.TLabel",
                         font=("Helvetica Neue", 22, "bold"),
                         foreground=ACCENT, background=BG)
        style.configure("Sub.TLabel",
                         font=("Helvetica Neue", 12),
                         foreground=TEXT2, background=BG)
        style.configure("Status.TLabel",
                         font=("Helvetica Neue", 11),
                         foreground=TEXT2, background=BG2)
        style.configure("SectionTitle.TLabel",
                         font=("Helvetica Neue", 12, "bold"),
                         foreground=ACCENT2, background=BG)

    def _setup_header(self):
        hdr = tk.Frame(self.root, bg=BG, pady=10)
        hdr.pack(fill="x", padx=20)
        ttk.Label(hdr, text="🤖  X 自動化システム", style="Header.TLabel").pack(side="left")
        ttk.Label(hdr, text="AI×マーケティング×集客・売上UP", style="Sub.TLabel").pack(side="left", padx=16)

    def _setup_statusbar(self):
        sb = tk.Frame(self.root, bg=BG2, height=28)
        sb.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="待機中")
        self.status_lbl = ttk.Label(sb, textvariable=self.status_var, style="Status.TLabel")
        self.status_lbl.pack(side="left", padx=12, pady=4)

    # ─── タブ構築 ──────────────────────────
    def _setup_notebook(self):
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(0, 4))

        self.tab_run = ttk.Frame(self.nb)
        self.tab_settings = ttk.Frame(self.nb)
        self.tab_drafts = ttk.Frame(self.nb)

        self.nb.add(self.tab_run,      text="  ▶  実行  ")
        self.nb.add(self.tab_settings, text="  ⚙  設定  ")
        self.nb.add(self.tab_drafts,   text="  📝  ドラフト  ")

        self._build_run_tab()
        self._build_settings_tab()
        self._build_drafts_tab()

    # ─────────────────────────────────────────
    # タブ① 実行
    # ─────────────────────────────────────────
    def _build_run_tab(self):
        f = self.tab_run
        f.configure(style="TFrame")

        # ボタン行
        btn_row = tk.Frame(f, bg=BG, pady=14)
        btn_row.pack(fill="x", padx=20)

        self.btn_all = ttk.Button(btn_row, text="⚡ 今すぐ全部生成",
                                   command=lambda: self._run(slot=None))
        self.btn_all.pack(side="left", padx=(0, 10))

        ttk.Button(btn_row, text="🌅 朝", style="Small.TButton",
                   command=lambda: self._run("morning")).pack(side="left", padx=4)
        ttk.Button(btn_row, text="☀️ 昼", style="Small.TButton",
                   command=lambda: self._run("noon")).pack(side="left", padx=4)
        ttk.Button(btn_row, text="🌙 夜", style="Small.TButton",
                   command=lambda: self._run("evening")).pack(side="left", padx=4)

        # ドラフトモード表示
        self.mode_var = tk.StringVar(value="")
        self.mode_lbl = ttk.Label(btn_row, textvariable=self.mode_var, style="Sub.TLabel")
        self.mode_lbl.pack(side="right", padx=8)

        ttk.Separator(f, orient="horizontal").pack(fill="x", padx=20)

        # ログエリア
        log_frame = tk.Frame(f, bg=BG)
        log_frame.pack(fill="both", expand=True, padx=20, pady=10)
        ttk.Label(log_frame, text="実行ログ", style="SectionTitle.TLabel").pack(anchor="w", pady=(0, 4))

        self.log_text = tk.Text(
            log_frame, bg=BG2, fg=TEXT, insertbackground=TEXT,
            font=("Menlo", 11) if sys.platform == "darwin" else ("Consolas", 11),
            relief="flat", bd=0, wrap="word", state="disabled"
        )
        sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log_text.pack(side="left", fill="both", expand=True)

        # ログカラーリング
        self.log_text.tag_configure("ok",    foreground=GREEN)
        self.log_text.tag_configure("err",   foreground=RED)
        self.log_text.tag_configure("warn",  foreground=YELLOW)
        self.log_text.tag_configure("step",  foreground=ACCENT2, font=("Menlo", 11, "bold") if sys.platform=="darwin" else ("Consolas", 11, "bold"))
        self.log_text.tag_configure("normal", foreground=TEXT)

        # ログクリアボタン
        ttk.Button(f, text="ログをクリア", style="Small.TButton",
                   command=self._clear_log).pack(anchor="e", padx=20, pady=(0, 8))

    # ─────────────────────────────────────────
    # タブ② 設定
    # ─────────────────────────────────────────
    def _build_settings_tab(self):
        f = self.tab_settings

        canvas = tk.Canvas(f, bg=BG, highlightthickness=0)
        vsb = ttk.Scrollbar(f, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=BG)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))

        pad = {"padx": 24, "pady": 6}

        # ── APIキー ──────────────────────────
        self._section(inner, "🔑  API キー設定", pad)

        self.var_gemini = self._field(inner, "Google Gemini API Key *", show="*", **pad)
        self._hint(inner, "🆓 無料｜https://aistudio.google.com/app/apikey で取得", pad)

        self._section(inner, "🐦  X (Twitter) API（自動投稿する場合のみ）", pad)
        self.var_x_bearer     = self._field(inner, "Bearer Token",        show="*", **pad)
        self.var_x_api_key    = self._field(inner, "API Key",             show="*", **pad)
        self.var_x_api_secret = self._field(inner, "API Secret",          show="*", **pad)
        self.var_x_access     = self._field(inner, "Access Token",        show="*", **pad)
        self.var_x_acc_secret = self._field(inner, "Access Token Secret", show="*", **pad)
        self._hint(inner, "X Developer Portal (Basic $100/月) が必要。不要なら空欄でOK", pad)

        self._section(inner, "📋  投稿設定", pad)
        mode_row = tk.Frame(inner, bg=BG)
        mode_row.pack(anchor="w", **pad)
        ttk.Label(mode_row, text="投稿モード:", width=22).pack(side="left")
        self.var_mode = tk.StringVar(value="draft")
        for val, lbl in [("draft", "📝 ドラフト保存（手動投稿）"),
                          ("auto",  "🚀 X API 自動投稿")]:
            tk.Radiobutton(mode_row, text=lbl, variable=self.var_mode, value=val,
                           bg=BG, fg=TEXT, selectcolor=ACCENT,
                           activebackground=BG, activeforeground=TEXT).pack(side="left", padx=10)

        self._section(inner, "🎙  ブランドボイス", pad)
        self.var_name = self._field(inner, "あなたの名前・ハンドルネーム", **pad)

        ttk.Label(inner, text="ペルソナ設定:", style="TLabel").pack(anchor="w", **pad)
        self.persona_text = tk.Text(inner, height=5, bg=BG2, fg=TEXT,
                                     insertbackground=TEXT, font=("Helvetica Neue", 12),
                                     relief="flat", bd=2, wrap="word")
        self.persona_text.pack(fill="x", padx=pad["padx"], pady=pad["pady"])

        # 保存ボタン
        tk.Frame(inner, bg=BG, height=10).pack()
        ttk.Button(inner, text="💾  設定を保存", command=self._save_settings).pack(pady=16)
        tk.Frame(inner, bg=BG, height=20).pack()

    def _section(self, parent, title, pad):
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=pad["padx"], pady=(16, 4))
        ttk.Label(parent, text=title, style="SectionTitle.TLabel").pack(anchor="w", **pad)

    def _field(self, parent, label, show=None, **pack_opts):
        row = tk.Frame(parent, bg=BG)
        row.pack(anchor="w", fill="x", **pack_opts)
        ttk.Label(row, text=label + ":", width=26).pack(side="left")
        var = tk.StringVar()
        e = ttk.Entry(row, textvariable=var, width=52, show=show if show else "")
        e.pack(side="left", padx=6)
        return var

    def _hint(self, parent, text, pad):
        ttk.Label(parent, text="  ℹ  " + text, style="Sub.TLabel",
                  foreground=TEXT2).pack(anchor="w", padx=pad["padx"])

    # ─────────────────────────────────────────
    # タブ③ ドラフト
    # ─────────────────────────────────────────
    def _build_drafts_tab(self):
        f = self.tab_drafts

        top = tk.Frame(f, bg=BG, pady=10)
        top.pack(fill="x", padx=20)
        ttk.Label(top, text="生成された投稿ドラフト", style="SectionTitle.TLabel").pack(side="left")
        ttk.Button(top, text="🔄 更新", style="Small.TButton",
                   command=self._refresh_drafts).pack(side="right", padx=4)
        ttk.Button(top, text="📁 フォルダを開く", style="Small.TButton",
                   command=self._open_drafts_folder).pack(side="right", padx=4)

        pane = tk.PanedWindow(f, orient="horizontal", bg=BORDER,
                               sashwidth=4, sashrelief="flat")
        pane.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        # 左ペイン: ファイルリスト
        list_frame = tk.Frame(pane, bg=BG2)
        self.draft_listbox = tk.Listbox(
            list_frame, bg=BG2, fg=TEXT,
            selectbackground=ACCENT, selectforeground="#fff",
            font=("Helvetica Neue", 12), relief="flat", bd=0,
            activestyle="none"
        )
        list_sb = ttk.Scrollbar(list_frame, orient="vertical",
                                  command=self.draft_listbox.yview)
        self.draft_listbox.configure(yscrollcommand=list_sb.set)
        self.draft_listbox.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        list_sb.pack(side="right", fill="y")
        self.draft_listbox.bind("<<ListboxSelect>>", self._preview_draft)
        pane.add(list_frame, minsize=200)

        # 右ペイン: プレビュー
        preview_frame = tk.Frame(pane, bg=BG)
        self.preview_text = tk.Text(
            preview_frame, bg=BG, fg=TEXT,
            font=("Menlo", 12) if sys.platform == "darwin" else ("Consolas", 12),
            relief="flat", bd=0, wrap="word", state="disabled",
            padx=12, pady=8
        )
        prev_sb = ttk.Scrollbar(preview_frame, orient="vertical",
                                  command=self.preview_text.yview)
        self.preview_text.configure(yscrollcommand=prev_sb.set)
        prev_sb.pack(side="right", fill="y")
        self.preview_text.pack(side="left", fill="both", expand=True)
        pane.add(preview_frame, minsize=400)

        # コピーボタン
        ttk.Button(f, text="📋 クリップボードにコピー", style="Small.TButton",
                   command=self._copy_draft).pack(anchor="e", padx=20, pady=(0, 8))

    # ─────────────────────────────────────────
    # データ読み書き
    # ─────────────────────────────────────────
    def _load_env(self):
        self.env_vars = {}
        if ENV_FILE.exists():
            with open(ENV_FILE, "r", encoding="utf-8") as fp:
                for line in fp:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, _, v = line.partition("=")
                        self.env_vars[k.strip()] = v.strip()
        # OS環境変数も優先
        for key in ["GEMINI_API_KEY", "X_BEARER_TOKEN", "X_API_KEY",
                    "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET",
                    "NEWS_API_KEY"]:
            if os.environ.get(key):
                self.env_vars[key] = os.environ[key]

    def _load_config(self):
        try:
            import yaml
            with open(CONFIG_FILE, "r", encoding="utf-8") as fp:
                self.config = yaml.safe_load(fp)
        except Exception:
            self.config = {}

    def _populate_settings(self):
        self.var_gemini.set(self.env_vars.get("GEMINI_API_KEY", ""))
        self.var_x_bearer.set(self.env_vars.get("X_BEARER_TOKEN", ""))
        self.var_x_api_key.set(self.env_vars.get("X_API_KEY", ""))
        self.var_x_api_secret.set(self.env_vars.get("X_API_SECRET", ""))
        self.var_x_access.set(self.env_vars.get("X_ACCESS_TOKEN", ""))
        self.var_x_acc_secret.set(self.env_vars.get("X_ACCESS_TOKEN_SECRET", ""))

        mode = self.config.get("posting_mode", "draft")
        self.var_mode.set(mode)
        self._update_mode_label(mode)

        brand = self.config.get("brand_voice", {})
        self.var_name.set(brand.get("name", ""))
        self.persona_text.delete("1.0", "end")
        self.persona_text.insert("1.0", brand.get("persona", ""))

    def _save_settings(self):
        # .env を書き込み
        lines = [
            "# Google Gemini API (無料)",
            f"GEMINI_API_KEY={self.var_gemini.get().strip()}",
            "",
            "# X (Twitter) API",
            f"X_BEARER_TOKEN={self.var_x_bearer.get().strip()}",
            f"X_API_KEY={self.var_x_api_key.get().strip()}",
            f"X_API_SECRET={self.var_x_api_secret.get().strip()}",
            f"X_ACCESS_TOKEN={self.var_x_access.get().strip()}",
            f"X_ACCESS_TOKEN_SECRET={self.var_x_acc_secret.get().strip()}",
            "",
            "# NewsAPI (optional)",
            "NEWS_API_KEY=",
        ]
        with open(ENV_FILE, "w", encoding="utf-8") as fp:
            fp.write("\n".join(lines))

        # 環境変数を即時反映
        os.environ["GEMINI_API_KEY"] = self.var_gemini.get().strip()

        # config.yaml を更新
        try:
            import yaml
            self.config["posting_mode"] = self.var_mode.get()
            if "brand_voice" not in self.config:
                self.config["brand_voice"] = {}
            self.config["brand_voice"]["name"] = self.var_name.get().strip()
            self.config["brand_voice"]["persona"] = self.persona_text.get("1.0", "end-1c").strip()
            with open(CONFIG_FILE, "w", encoding="utf-8") as fp:
                yaml.dump(self.config, fp, allow_unicode=True, default_flow_style=False)
        except Exception as e:
            pass

        self._update_mode_label(self.var_mode.get())
        messagebox.showinfo("保存完了", "設定を保存しました ✅")
        self._log("⚙️  設定を保存しました", "ok")

    def _update_mode_label(self, mode):
        if mode == "auto":
            self.mode_var.set("モード: 🚀 自動投稿")
        else:
            self.mode_var.set("モード: 📝 ドラフト保存")

    # ─────────────────────────────────────────
    # ワークフロー実行
    # ─────────────────────────────────────────
    def _run(self, slot=None):
        if self.running:
            messagebox.showwarning("実行中", "現在実行中です。完了をお待ちください。")
            return

        api_key = self.var_gemini.get().strip() or os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            messagebox.showerror("APIキー未設定",
                                  "「設定」タブで Google Gemini API Key を入力・保存してください。\n"
                                  "https://aistudio.google.com/app/apikey で無料取得できます。")
            self.nb.select(1)
            return

        os.environ["GEMINI_API_KEY"] = api_key

        self.running = True
        self.btn_all.configure(state="disabled", text="⏳ 実行中...")
        self.status_var.set("⏳ 実行中...")
        self._clear_log()
        self._log(f"🚀 実行開始: {datetime.now().strftime('%H:%M:%S')}", "step")

        def _worker():
            old_stdout = sys.stdout
            old_stderr = sys.stderr
            redirector = StdoutRedirector(self.log_queue)
            sys.stdout = redirector
            sys.stderr = redirector

            try:
                from dotenv import load_dotenv
                load_dotenv(dotenv_path=str(ENV_FILE), override=True)

                import importlib
                import main as main_mod
                importlib.reload(main_mod)  # モジュールキャッシュをリセット

                import yaml
                with open(CONFIG_FILE, "r", encoding="utf-8") as fp:
                    cfg = yaml.safe_load(fp)
                # GUIのモード設定を優先
                cfg["posting_mode"] = self.var_mode.get()

                main_mod.run_workflow(cfg, target_slot=slot)
                self.log_queue.put("__DONE__")
            except Exception as e:
                self.log_queue.put(f"❌ エラー: {e}\n")
                self.log_queue.put("__DONE__")
            finally:
                sys.stdout = old_stdout
                sys.stderr = old_stderr

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()

    def _on_run_complete(self):
        self.running = False
        self.btn_all.configure(state="normal", text="⚡ 今すぐ全部生成")
        self.status_var.set("✅ 完了")
        self._refresh_drafts()
        # macOS 通知
        if sys.platform == "darwin":
            try:
                subprocess.run([
                    "osascript", "-e",
                    'display notification "投稿コンテンツの生成が完了しました" with title "X自動化システム"'
                ], check=False)
            except Exception:
                pass

    # ─────────────────────────────────────────
    # ログ処理
    # ─────────────────────────────────────────
    def _start_log_reader(self):
        def _reader():
            while True:
                try:
                    msg = self.log_queue.get(timeout=0.1)
                    if msg == "__DONE__":
                        self.root.after(0, self._on_run_complete)
                    else:
                        self.root.after(0, lambda m=msg: self._log(m))
                except queue.Empty:
                    pass
        threading.Thread(target=_reader, daemon=True).start()

    def _log(self, text: str, tag="normal"):
        self.log_text.configure(state="normal")
        # 自動タグ判定
        if tag == "normal":
            low = text.lower()
            if any(x in low for x in ["エラー", "error", "失敗", "❌"]):
                tag = "err"
            elif any(x in low for x in ["成功", "完了", "保存", "✅", "ok", "🎉"]):
                tag = "ok"
            elif any(x in low for x in ["警告", "warn", "⚠", "注意"]):
                tag = "warn"
            elif any(x in low for x in ["step", "====", "----", "📡", "🧠", "✍️", "🔍", "📤", "🚀"]):
                tag = "step"

        self.log_text.insert("end", text.rstrip("\n") + "\n", tag)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    # ─────────────────────────────────────────
    # ドラフト管理
    # ─────────────────────────────────────────
    def _refresh_drafts(self):
        drafts_dir = BASE_DIR / "output" / "drafts"
        self.draft_listbox.delete(0, "end")
        self._draft_files = []
        if drafts_dir.exists():
            files = sorted(drafts_dir.glob("*.txt"), reverse=True)
            for f in files:
                self.draft_listbox.insert("end", f.name)
                self._draft_files.append(f)
        if not self._draft_files:
            self.draft_listbox.insert("end", "（まだドラフトがありません）")

    def _preview_draft(self, _=None):
        sel = self.draft_listbox.curselection()
        if not sel or sel[0] >= len(self._draft_files):
            return
        filepath = self._draft_files[sel[0]]
        try:
            content = filepath.read_text(encoding="utf-8")
            self.preview_text.configure(state="normal")
            self.preview_text.delete("1.0", "end")
            self.preview_text.insert("1.0", content)
            self.preview_text.configure(state="disabled")
        except Exception as e:
            pass

    def _copy_draft(self):
        content = self.preview_text.get("1.0", "end-1c")
        if content.strip():
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            self.status_var.set("✅ クリップボードにコピーしました")

    def _open_drafts_folder(self):
        folder = BASE_DIR / "output" / "drafts"
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "darwin":
            subprocess.run(["open", str(folder)])
        elif sys.platform == "win32":
            subprocess.run(["explorer", str(folder)])
        else:
            subprocess.run(["xdg-open", str(folder)])

    # ─────────────────────────────────────────
    # 起動時チェック
    # ─────────────────────────────────────────
    def _check_api_key_on_start(self):
        api_key = self.var_gemini.get().strip()
        if not api_key:
            self.nb.select(1)  # 設定タブを開く
            self.status_var.set("⚠️  Gemini APIキーを設定してください")
            self._log("⚠️  設定タブで Google Gemini API Key を入力してください", "warn")
            self._log("🆓 無料で取得: https://aistudio.google.com/app/apikey", "warn")
        else:
            self._log("✅ Gemini APIキー設定済み。「実行」タブで生成を開始できます。", "ok")
            self._log(f"📁 ドラフト保存先: {BASE_DIR / 'output' / 'drafts'}", "normal")


# ─────────────────────────────────────────
# エントリポイント
# ─────────────────────────────────────────
def main():
    import tkinter as tk
    from tkinter import messagebox

    # 依存パッケージの確認
    try:
        import feedparser
        import yaml
        from dotenv import load_dotenv
        from google import genai  # noqa
    except ImportError as e:
        missing = str(e).split("'")[-2] if "'" in str(e) else str(e)
        try:
            r = tk.Tk(); r.withdraw()
            messagebox.showerror(
                "パッケージ未インストール",
                f"「{missing}」が見つかりません。\n\n"
                f"ターミナルで以下を実行してください:\n\n"
                f"pip install -r requirements.txt"
            )
            r.destroy()
        except Exception:
            print(f"[ERROR] Missing package: {missing}")
            print("Run: pip install -r requirements.txt")
        sys.exit(1)

    root = tk.Tk()
    app = XAutomationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
