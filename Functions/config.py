import os
from dataclasses import dataclass

def _maybe_load_dotenv():
    # Optional: if python-dotenv is installed and .env exists, load it.
    try:
        from dotenv import load_dotenv  # type: ignore
        load_dotenv()
    except Exception:
        pass

@dataclass
class Config:
    text_root: str = "text"
    src_lang: str = "ko"
    tgt_lang: str = "en"
    db_path: str = "engdrill.db"
    charts_dir: str = "charts"
    auto_open_charts: bool = False

    @staticmethod
    def from_env():
        _maybe_load_dotenv()
        return Config(
            text_root=os.getenv("TEXT_ROOT", "text"),
            src_lang=os.getenv("SRC_LANG", "ko"),
            tgt_lang=os.getenv("TGT_LANG", "en"),
            db_path=os.getenv("DB_PATH", "engdrill.db"),
            charts_dir=os.getenv("CHARTS_DIR", "charts"),
            auto_open_charts=os.getenv("AUTO_OPEN_CHARTS", "0").strip() in {"1", "true", "True", "YES", "yes"},
        )
