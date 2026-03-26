"""
LLMクライアント - Google Gemini ラッパー (google-genai 新SDK)
無料枠: gemini-2.0-flash → 1500リクエスト/日, 15RPM
"""
import os
import time
from google import genai
from google.genai import types

# デフォルトモデル
MODEL_FAST    = "gemini-2.0-flash"   # 高速・無料 1500RPD
MODEL_QUALITY = "gemini-2.0-flash"   # 同じく（1.5-proより安定）


class LLMClient:
    """Google Gemini の薄いラッパー"""

    def __init__(self):
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY が設定されていません。\n"
                "https://aistudio.google.com/app/apikey で無料取得できます。"
            )
        self._client = genai.Client(api_key=api_key)

    def complete(
        self,
        prompt: str,
        system: str = None,
        model: str = None,
        max_tokens: int = 2000,
        temperature: float = 0.85,
        retries: int = 3,
    ) -> str:
        """
        テキスト生成

        Args:
            prompt:      ユーザープロンプト
            system:      システムプロンプト（任意）
            model:       モデル名（省略時は MODEL_FAST）
            max_tokens:  最大出力トークン数
            temperature: 生成の多様性 (0.0〜2.0)
            retries:     エラー時のリトライ回数

        Returns:
            生成テキスト（str）
        """
        model_name = model or MODEL_FAST

        cfg = types.GenerateContentConfig(
            max_output_tokens=max_tokens,
            temperature=temperature,
        )
        if system:
            cfg.system_instruction = system

        for attempt in range(retries):
            try:
                response = self._client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=cfg,
                )
                return response.text

            except Exception as e:
                msg = str(e).lower()
                if "quota" in msg or "rate" in msg or "429" in msg:
                    wait = 30 * (attempt + 1)
                    print(f"[LLM] レート制限。{wait}秒待機... (試行{attempt+1}/{retries})")
                    time.sleep(wait)
                elif attempt < retries - 1:
                    print(f"[LLM] エラー: {e} リトライ中...")
                    time.sleep(5)
                else:
                    raise

        raise RuntimeError(f"[LLM] {retries}回試行後も失敗しました")
