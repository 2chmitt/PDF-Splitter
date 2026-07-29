import pytest

from pdf_splitter.utils.validation import parse_megabytes


def test_decimal_megabytes():
    assert parse_megabytes("18,5") == 18_500_000


@pytest.mark.parametrize("value", ["", "zero", "0", "-1", "NaN"])
def test_invalid_megabytes(value):
    with pytest.raises(ValueError):
        parse_megabytes(value)
