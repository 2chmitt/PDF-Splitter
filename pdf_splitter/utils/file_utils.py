from __future__ import annotations

import os
import re
import unicodedata
from pathlib import Path


INVALID_WINDOWS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def sanitize_filename(name: str) -> str:
    clean = INVALID_WINDOWS.sub("_", unicodedata.normalize("NFC", name)).strip(" .")
    if not clean:
        clean = "arquivo"
    if clean.upper() in RESERVED:
        clean = f"_{clean}"
    return clean


def part_filename(stem: str, part: int, pages: list[int], include_pages: bool = True) -> str:
    base = f"{sanitize_filename(stem)}_parte_{part:03d}"
    display = [page + 1 for page in pages]
    consecutive = display == list(range(display[0], display[-1] + 1))
    if include_pages:
        base += f"_pag_{display[0]}-{display[-1]}" if consecutive else f"_selecao_{part}"
    return base + ".pdf"


def available_path(path: Path, overwrite: bool) -> Path:
    if overwrite or not path.exists():
        return path
    suffix = 2
    while True:
        candidate = path.with_name(f"{path.stem}_{suffix}{path.suffix}")
        if not candidate.exists():
            return candidate
        suffix += 1


def ensure_writable_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    probe = path / f".divisor_pdf_{os.getpid()}.tmp"
    try:
        probe.write_bytes(b"")
    except OSError as exc:
        raise ValueError(f"Não foi possível gravar na pasta de saída: {path}") from exc
    finally:
        probe.unlink(missing_ok=True)
