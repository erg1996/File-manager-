"""Persistencia de configuración del Limpiador de archivos QA."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List

CONFIG_PATH = Path.home() / ".qa_file_cleaner" / "config.json"

# Extensiones típicas que un QA acumula (capturas, videos, reportes, trazas)
DEFAULT_TRASH_EXTENSIONS: List[str] = [
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp",
    ".mp4", ".mov", ".mkv", ".webm", ".avi",
    ".har", ".log",
]

# Palabras que suelen aparecer en basura de QA
DEFAULT_TRASH_PATTERNS: List[str] = [
    "screenshot", "captura", "screen shot", "screen_shot",
    "grabación", "grabacion", "recording", "screen recording",
    "screencast",
    "report", "reporte", "test-", "allure", "junit",
    "trace", "network",
]

# Palabras que fuerzan a conservar el archivo (lista blanca)
DEFAULT_KEEP_PATTERNS: List[str] = [
    "importante", "important", "keep", "final", "prod",
    "no_borrar", "dont_delete", "evidencia_final",
]


@dataclass
class AppConfig:
    folders: List[str] = field(default_factory=list)
    trash_extensions: List[str] = field(default_factory=lambda: list(DEFAULT_TRASH_EXTENSIONS))
    trash_patterns: List[str] = field(default_factory=lambda: list(DEFAULT_TRASH_PATTERNS))
    keep_patterns: List[str] = field(default_factory=lambda: list(DEFAULT_KEEP_PATTERNS))
    min_age_days: int = 1
    recursive: bool = True
    use_recycle_bin: bool = True
    # Si es True exige que coincidan extensión Y patrón (más conservador)
    require_pattern_match: bool = False
    daily_reminder: bool = False
    reminder_time: str = "18:00"

    @classmethod
    def load(cls) -> "AppConfig":
        if CONFIG_PATH.exists():
            try:
                with CONFIG_PATH.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                # Filtrar claves desconocidas por si cambia el esquema
                known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
                return cls(**known)
            except Exception:
                pass
        return cls()

    def save(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with CONFIG_PATH.open("w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)
