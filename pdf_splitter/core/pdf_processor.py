from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from threading import Event
from typing import Callable

import fitz

from .compression import PROFILES, rasterize_page, save_lossless
from .models import CompressionMode, PartResult, PdfJob, ProcessingOptions
from .page_ranges import contiguous_groups, parse_page_range
from pdf_splitter.utils.file_utils import available_path, ensure_writable_directory, part_filename

Progress = Callable[[str, int, int], None]
LOGGER = logging.getLogger(__name__)


class ProcessingCancelled(RuntimeError):
    pass


class PdfPasswordError(ValueError):
    pass


def inspect_pdf(path: Path, password: str | None = None) -> tuple[int, int]:
    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise ValueError(f"Arquivo PDF não encontrado: {path}")
    try:
        with fitz.open(path) as document:
            if document.needs_pass and not (password and document.authenticate(password)):
                raise PdfPasswordError("Este PDF exige uma senha válida.")
            if document.page_count < 1:
                raise ValueError("O PDF não possui páginas.")
            return document.page_count, path.stat().st_size
    except PdfPasswordError:
        raise
    except (fitz.FileDataError, RuntimeError) as exc:
        raise ValueError("O arquivo não é um PDF válido ou está corrompido.") from exc


class PdfProcessor:
    """Processa um PDF por vez e mede cada candidato efetivamente salvo em disco."""

    def __init__(self, cancel_event: Event | None = None, progress: Progress | None = None):
        self.cancel_event = cancel_event or Event()
        self.progress = progress or (lambda _message, _done, _total: None)

    def process(self, job: PdfJob, options: ProcessingOptions) -> list[PartResult]:
        ensure_writable_directory(options.output_dir)
        pages = parse_page_range(job.page_range, job.total_pages)
        results: list[PartResult] = []
        part_number = 1
        completed = 0
        with fitz.open(job.path) as source, tempfile.TemporaryDirectory(prefix="divisor_pdf_") as temp:
            if source.needs_pass and not (job.password and source.authenticate(job.password)):
                raise PdfPasswordError("Senha ausente ou incorreta.")
            for group in contiguous_groups(pages):
                position = 0
                while position < len(group):
                    self._check_cancelled()
                    start_page = group[position]
                    self.progress(f"Buscando maior intervalo a partir da página {start_page + 1}", completed, len(pages))
                    end_position = self._largest_fitting(source, group, position, options, Path(temp))
                    if end_position is None:
                        result = self._handle_oversized_page(source, job, start_page, part_number, options, Path(temp))
                        results.append(result)
                        position += 1
                        completed += 1
                        if result.output:
                            part_number += 1
                        self.progress(result.warning or result.status, completed, len(pages))
                        continue
                    selected = group[position : end_position + 1]
                    destination = self._write_final(source, job, selected, part_number, options, Path(temp))
                    size = destination.stat().st_size
                    if size > options.max_bytes:
                        destination.unlink(missing_ok=True)
                        # O arquivo definitivo usa exatamente o mesmo método; ainda assim, nunca aceite excesso.
                        if len(selected) == 1:
                            results.append(self._handle_oversized_page(source, job, selected[0], part_number, options, Path(temp)))
                            position += 1
                            completed += 1
                            continue
                        group = group[: position + len(selected) - 1] + group[position + len(selected) :]
                        continue
                    results.append(PartResult(job.path, destination, tuple(selected), size, options.mode))
                    LOGGER.info("Arquivo final %s (%d bytes)", destination, size)
                    position = end_position + 1
                    completed += len(selected)
                    part_number += 1
                    self.progress(f"Parte gerada: páginas {selected[0] + 1} a {selected[-1] + 1}", completed, len(pages))
        job.parts_generated = sum(result.output is not None for result in results)
        job.status = "Cancelado" if self.cancel_event.is_set() else ("Com avisos" if any(r.warning for r in results) else "Concluído")
        return results

    def _largest_fitting(self, source: fitz.Document, group: list[int], start: int, options: ProcessingOptions, temp: Path) -> int | None:
        low, high, best = start, len(group) - 1, None
        while low <= high:
            self._check_cancelled()
            middle = (low + high) // 2
            candidate = temp / "candidate.pdf"
            size = self._save_pages(source, group[start : middle + 1], candidate, options.remove_metadata)
            LOGGER.info("Teste páginas %d-%d: %d bytes", group[start] + 1, group[middle] + 1, size)
            if size <= options.max_bytes:
                best, low = middle, middle + 1
            else:
                high = middle - 1
        return best

    @staticmethod
    def _save_pages(source: fitz.Document, pages: list[int], path: Path, remove_metadata: bool) -> int:
        path.unlink(missing_ok=True)
        with fitz.open() as output:
            for page in pages:
                output.insert_pdf(source, from_page=page, to_page=page, links=True, annots=True)
            save_lossless(output, str(path), remove_metadata)
        return path.stat().st_size

    def _write_final(self, source: fitz.Document, job: PdfJob, pages: list[int], part: int, options: ProcessingOptions, temp: Path) -> Path:
        name = part_filename(job.path.stem, part, pages, options.include_pages)
        destination = available_path(options.output_dir / name, options.overwrite)
        if destination.resolve() == job.path.resolve():
            raise ValueError("O arquivo de saída não pode substituir o PDF original.")
        staged = temp / "final.pdf"
        self._save_pages(source, pages, staged, options.remove_metadata)
        self._check_cancelled()
        if options.overwrite:
            os.replace(staged, destination)
        else:
            # Reserva exclusiva evita corrida e mantém a publicação atômica no diretório final.
            with destination.open("xb") as target, staged.open("rb") as origin:
                while chunk := origin.read(1024 * 1024):
                    target.write(chunk)
            staged.unlink(missing_ok=True)
        return destination

    def _handle_oversized_page(self, source: fitz.Document, job: PdfJob, page: int, part: int, options: ProcessingOptions, temp: Path) -> PartResult:
        if options.mode == CompressionMode.LOSSLESS:
            warning = (f"A página {page + 1} não pôde ser reduzida para menos de "
                       f"{options.max_bytes / 1_000_000:g} MB sem rasterização. "
                       "Selecione o modo Equilibrado ou Forte para tentar comprimi-la.")
            LOGGER.warning(warning)
            return PartResult(job.path, None, (page,), 0, options.mode, "Falha", warning)
        for dpi, quality in zip(PROFILES[options.mode].dpis, PROFILES[options.mode].qualities):
            self._check_cancelled()
            staged = temp / "raster.pdf"
            staged.unlink(missing_ok=True)
            with rasterize_page(source, page, dpi, quality) as output:
                save_lossless(output, str(staged), options.remove_metadata)
            size = staged.stat().st_size
            LOGGER.info("Rasterização página %d, %d DPI, qualidade %d: %d bytes", page + 1, dpi, quality, size)
            if size <= options.max_bytes:
                destination = available_path(options.output_dir / part_filename(job.path.stem, part, [page], options.include_pages), options.overwrite)
                os.replace(staged, destination)
                warning = "Página rasterizada; texto pesquisável pode ter sido perdido (OCR não incluído)."
                return PartResult(job.path, destination, (page,), size, options.mode, "Concluído com aviso", warning)
        warning = f"A página {page + 1} continuou acima do limite após {len(PROFILES[options.mode].dpis)} tentativas."
        return PartResult(job.path, None, (page,), 0, options.mode, "Falha", warning)

    def _check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            LOGGER.info("Processamento cancelado pelo usuário")
            raise ProcessingCancelled("Processamento cancelado pelo usuário.")
