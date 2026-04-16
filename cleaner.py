"""Borrado seguro: prefiere enviar a la papelera cuando es posible."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Tuple


def _get_recycle_sender():
    try:
        from send2trash import send2trash  # type: ignore

        return send2trash
    except ImportError:
        return None


def delete_files(
    paths: Iterable[Path],
    use_recycle_bin: bool = True,
) -> Tuple[List[Path], List[Tuple[Path, str]], bool]:
    """Borra archivos y devuelve (eliminados, errores, usó_papelera).

    Si ``use_recycle_bin`` es True y ``send2trash`` está instalado, los
    archivos se envían a la papelera del sistema (reversible).
    """
    deleted: List[Path] = []
    errors: List[Tuple[Path, str]] = []

    sender = _get_recycle_sender() if use_recycle_bin else None
    used_recycle_bin = sender is not None

    for p in paths:
        try:
            if sender is not None:
                sender(str(p))
            else:
                p.unlink()
            deleted.append(p)
        except Exception as exc:  # noqa: BLE001
            errors.append((p, str(exc)))

    return deleted, errors, used_recycle_bin
