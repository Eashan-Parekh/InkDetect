"""Paths, limits and versions. Everything the app stores lives under `data_dir`."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = Path(os.environ.get("INKDETECT_MODELS", ROOT / "models"))

APP_VERSION = "1.0.0"
PIPELINE_VERSION = "2026.12.1"

MB = 1024 * 1024


@dataclass(frozen=True)
class Limits:
    file_bytes: int = 60 * MB
    files_per_assignment: int = 40
    request_bytes: int = 400 * MB
    pages_per_assignment: int = 60
    image_pixels: int = 80_000_000
    min_image_side: int = 200
    transcript_chars: int = 200_000
    free_disk_bytes: int = 1024 * MB


LIMITS = Limits()
DEFAULT_RETENTION_DAYS = 7


def data_dir() -> Path:
    return Path(os.environ.get("INKDETECT_DATA", ROOT / "var"))
