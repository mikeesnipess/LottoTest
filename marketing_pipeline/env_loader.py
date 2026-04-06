"""Load `.env` from project root (directory containing `marketing_pipeline/`)."""

from __future__ import annotations

from pathlib import Path


def load_dotenv_files() -> bool:
    """
    Load environment variables from `.env` if python-dotenv is installed.
    Returns True if a file was loaded, False otherwise.
    """
    try:
        from dotenv import load_dotenv
    except ImportError:
        return False

    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    if not env_path.is_file():
        return False
    load_dotenv(env_path)
    return True
