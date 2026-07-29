from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pdf_splitter.core.models import PartResult
from pdf_splitter.core.page_ranges import describe_pages


def write_report(results: list[PartResult], output_dir: Path) -> Path:
    path = output_dir / f"relatorio_{datetime.now():%Y%m%d_%H%M%S}.txt"
    lines = ["RELATÓRIO DO DIVISOR PDF", "1 MB = 1.000.000 bytes", ""]
    for item in results:
        lines.extend([
            f"Original: {item.source}",
            f"Parte: {item.output.name if item.output else '-'}",
            f"Páginas: {describe_pages(list(item.pages))}",
            f"Tamanho: {item.size_bytes} bytes ({item.size_bytes / 1_000_000:.3f} MB)",
            f"Modo: {item.mode.value}", f"Status: {item.status}",
            f"Aviso/erro: {item.warning or '-'}", "",
        ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
