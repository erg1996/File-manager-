"""Lógica de escaneo de carpetas para identificar archivos 'basura'."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Set

from config import AppConfig


@dataclass
class Candidate:
    path: Path
    size: int
    modified: datetime
    matched_reason: str


def _name_matches(name_lower: str, patterns: Iterable[str]) -> bool:
    return any(p.lower() in name_lower for p in patterns if p.strip())


def _normalize_exts(exts: Iterable[str]) -> Set[str]:
    out = set()
    for e in exts:
        e = e.strip().lower()
        if not e:
            continue
        if not e.startswith("."):
            e = "." + e
        out.add(e)
    return out


def scan(config: AppConfig) -> List[Candidate]:
    """Recorre las carpetas configuradas y devuelve los archivos candidatos.

    Reglas de seguridad:
    - Solo archivos regulares (no directorios, no symlinks).
    - Deben cumplir la antigüedad mínima (por defecto 1 día, nunca toca
      archivos del día actual).
    - Si coinciden con un patrón de lista blanca, se ignoran.
    - Si no coinciden con extensión ni patrón de basura, se ignoran.
    """
    now = datetime.now()
    min_age = timedelta(days=max(0, config.min_age_days))
    trash_exts = _normalize_exts(config.trash_extensions)

    candidates: List[Candidate] = []
    seen: Set[Path] = set()

    for folder_str in config.folders:
        folder = Path(folder_str).expanduser()
        if not folder.exists() or not folder.is_dir():
            continue

        try:
            folder = folder.resolve()
        except OSError:
            continue

        iterator = folder.rglob("*") if config.recursive else folder.iterdir()
        for path in iterator:
            try:
                # Evitar duplicados cuando las carpetas monitoreadas se solapan
                resolved = path.resolve()
                if resolved in seen:
                    continue

                if path.is_symlink() or not path.is_file():
                    continue

                name_lower = path.name.lower()

                # Lista blanca: si aparece cualquier palabra de conservar, skip
                if _name_matches(name_lower, config.keep_patterns):
                    continue

                ext = path.suffix.lower()
                ext_match = ext in trash_exts
                pattern_match = _name_matches(name_lower, config.trash_patterns)

                if config.require_pattern_match:
                    matches = ext_match and pattern_match
                else:
                    matches = ext_match or pattern_match

                if not matches:
                    continue

                stat = path.stat()
                modified = datetime.fromtimestamp(stat.st_mtime)
                if now - modified < min_age:
                    continue

                reasons = []
                if ext_match:
                    reasons.append(f"extensión {ext}")
                if pattern_match:
                    reasons.append("patrón de nombre")

                seen.add(resolved)
                candidates.append(
                    Candidate(
                        path=path,
                        size=stat.st_size,
                        modified=modified,
                        matched_reason=", ".join(reasons) or "coincidencia",
                    )
                )
            except (PermissionError, OSError):
                # Archivos sin permiso o rotos: ignorar silenciosamente
                continue

    return candidates
