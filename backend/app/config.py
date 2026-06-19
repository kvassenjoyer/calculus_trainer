from functools import lru_cache
from pathlib import Path
import os

from dotenv import load_dotenv


PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
EXTRACTED_DIR = DATA_DIR / "extracted"
PAGE_IMAGES_DIR = DATA_DIR / "page_images"
OCR_CACHE_DIR = DATA_DIR / "ocr_cache"
DB_PATH = DATA_DIR / "app.sqlite3"


class Settings:
    def __init__(self) -> None:
        load_dotenv(PROJECT_DIR / ".env")
        self.yandex_cloud_api_key = os.getenv("YANDEX_CLOUD_API_KEY", "")
        self.yandex_cloud_folder = os.getenv("YANDEX_CLOUD_FOLDER", "")
        self.openai_base_url = os.getenv(
            "OPENAI_BASE_URL",
            os.getenv("YANDEX_OPENAI_BASE_URL", "https://llm.api.cloud.yandex.net/v1"),
        )
        self.ai_model = os.getenv("AI_MODEL", "deepseek-v4-flash/latest")
        self.ai_temperature = float(os.getenv("AI_TEMPERATURE", "0.2"))
        self.ai_max_tokens = int(os.getenv("AI_MAX_TOKENS", "6000"))
        self.rag_top_k = int(os.getenv("RAG_TOP_K", "5"))
        self.chunk_size = int(os.getenv("CHUNK_SIZE", "1600"))
        self.chunk_overlap = int(os.getenv("CHUNK_OVERLAP", "240"))
        self.ocr_enabled = os.getenv("OCR_ENABLED", "1").lower() not in {"0", "false", "no", "off"}
        self.ocr_lang = os.getenv("OCR_LANG", "rus+eng")
        self.ocr_dpi = int(os.getenv("OCR_DPI", "200"))
        self.ocr_min_text_length = int(os.getenv("OCR_MIN_TEXT_LENGTH", "80"))
        self.ocr_timeout = int(os.getenv("OCR_TIMEOUT", "120"))

    @property
    def yandex_model(self) -> str:
        if self.ai_model.startswith("gpt://") or not self.yandex_cloud_folder:
            return self.ai_model
        return f"gpt://{self.yandex_cloud_folder}/{self.ai_model}"


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    PAGE_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    OCR_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
