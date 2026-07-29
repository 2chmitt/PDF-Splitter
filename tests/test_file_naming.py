from pathlib import Path

from pdf_splitter.utils.file_utils import available_path, part_filename, sanitize_filename


def test_accents_are_preserved_and_windows_characters_removed():
    assert sanitize_filename('ação:processo<>"') == "ação_processo___"


def test_consecutive_and_non_consecutive_names():
    assert part_filename("processo", 1, [3, 4, 5]) == "processo_parte_001_pag_4-6.pdf"
    assert part_filename("processo", 2, [0, 2]) == "processo_parte_002_selecao_2.pdf"


def test_existing_file_gets_suffix(tmp_path: Path):
    original = tmp_path / "parte.pdf"
    original.touch()
    assert available_path(original, False).name == "parte_2.pdf"
    assert available_path(original, True) == original
