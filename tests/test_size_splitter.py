import os
from pathlib import Path
from threading import Event

import fitz
import pytest

from pdf_splitter.core.models import CompressionMode, PdfJob, ProcessingOptions
from pdf_splitter.core.pdf_processor import PdfProcessor, ProcessingCancelled


def make_pdf(path: Path, pages: int) -> None:
    with fitz.open() as document:
        for number in range(pages):
            page = document.new_page()
            page.insert_text((72, 72), (f"Página sintética {number + 1} " * 200))
        document.save(path, garbage=4, deflate=True)


def job_for(path: Path, pages: int) -> PdfJob:
    return PdfJob(path, pages, path.stat().st_size, f"1-{pages}")


def test_small_pdf_fits_one_part(tmp_path: Path):
    source = tmp_path / "small.pdf"; make_pdf(source, 2)
    results = PdfProcessor().process(job_for(source, 2), ProcessingOptions(1_000_000, tmp_path / "out"))
    assert len(results) == 1
    assert results[0].output and results[0].output.stat().st_size <= 1_000_000
    assert source.exists()


def test_real_size_causes_multiple_parts_and_none_exceeds_limit(tmp_path: Path):
    source = tmp_path / "many.pdf"; make_pdf(source, 5)
    probe = tmp_path / "probe.pdf"
    with fitz.open(source) as document:
        one_page_size = PdfProcessor._save_pages(document, [0], probe, True)
    limit = one_page_size + 100
    results = PdfProcessor().process(job_for(source, 5), ProcessingOptions(limit, tmp_path / "parts"))
    assert len(results) >= 2
    assert all(result.size_bytes <= limit for result in results if result.output)
    assert sum(len(result.pages) for result in results) == 5


def test_single_page_above_tiny_limit_is_reported_not_written(tmp_path: Path):
    source = tmp_path / "large.pdf"; make_pdf(source, 1)
    results = PdfProcessor().process(job_for(source, 1), ProcessingOptions(10, tmp_path / "out", CompressionMode.LOSSLESS))
    assert results[0].output is None
    assert "sem rasterização" in results[0].warning


def test_cancellation_before_processing_leaves_no_parts(tmp_path: Path):
    source = tmp_path / "cancel.pdf"; make_pdf(source, 2)
    event = Event(); event.set()
    with pytest.raises(ProcessingCancelled):
        PdfProcessor(event).process(job_for(source, 2), ProcessingOptions(1_000_000, tmp_path / "out"))
    assert not list((tmp_path / "out").glob("*.pdf"))


def test_save_error_is_propagated(tmp_path: Path, monkeypatch):
    source = tmp_path / "error.pdf"; make_pdf(source, 1)
    monkeypatch.setattr(PdfProcessor, "_save_pages", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("falha")))
    with pytest.raises(OSError, match="falha"):
        PdfProcessor().process(job_for(source, 1), ProcessingOptions(1_000_000, tmp_path / "out"))


def test_unwritable_output_is_rejected(tmp_path: Path, monkeypatch):
    source = tmp_path / "permission.pdf"; make_pdf(source, 1)
    monkeypatch.setattr(Path, "write_bytes", lambda *_: (_ for _ in ()).throw(PermissionError()))
    with pytest.raises(ValueError, match="Não foi possível gravar"):
        PdfProcessor().process(job_for(source, 1), ProcessingOptions(1_000_000, tmp_path / "blocked"))


def test_overwrite_cannot_replace_another_queued_source(tmp_path: Path):
    source = tmp_path / "case.pdf"; make_pdf(source, 2)
    queued = tmp_path / "case_parte_001_pag_1-2.pdf"; make_pdf(queued, 1)
    original = queued.read_bytes()

    processor = PdfProcessor(protected_sources=[source, queued])
    with pytest.raises(ValueError, match="fila de processamento"):
        processor.process(job_for(source, 2), ProcessingOptions(1_000_000, tmp_path, overwrite=True))

    assert queued.read_bytes() == original


def test_overwrite_is_staged_in_destination_directory(tmp_path: Path, monkeypatch):
    source = tmp_path / "source.pdf"; make_pdf(source, 1)
    output = tmp_path / "output"
    real_replace = os.replace

    def same_volume_replace(staged, destination):
        assert Path(staged).parent == Path(destination).parent
        real_replace(staged, destination)

    monkeypatch.setattr(os, "replace", same_volume_replace)
    results = PdfProcessor().process(
        job_for(source, 1), ProcessingOptions(1_000_000, output, overwrite=True)
    )

    assert results[0].output and results[0].output.exists()
