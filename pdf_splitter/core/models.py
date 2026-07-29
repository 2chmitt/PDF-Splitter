from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class CompressionMode(str, Enum):
    LOSSLESS = "Otimização sem perda"
    BALANCED = "Compressão equilibrada"
    STRONG = "Compressão forte"


@dataclass
class PdfJob:
    path: Path
    total_pages: int
    size_bytes: int
    page_range: str
    password: str | None = field(default=None, repr=False)
    status: str = "Pendente"
    parts_generated: int = 0
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProcessingOptions:
    max_bytes: int
    output_dir: Path
    mode: CompressionMode = CompressionMode.LOSSLESS
    overwrite: bool = False
    include_pages: bool = True
    optimize: bool = True
    remove_metadata: bool = True
    keep_navigation: bool = True


@dataclass(frozen=True)
class PartResult:
    source: Path
    output: Path | None
    pages: tuple[int, ...]
    size_bytes: int
    mode: CompressionMode
    status: str = "Concluído"
    warning: str = ""
