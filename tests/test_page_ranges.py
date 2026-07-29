import pytest

from pdf_splitter.core.page_ranges import PageRangeError, contiguous_groups, parse_page_range


@pytest.mark.parametrize("value,expected", [
    ("4-1239", list(range(3, 1239))),
    ("1-500,700-900", list(range(500)) + list(range(699, 900))),
    ("1,3,5,10-50", [0, 2, 4] + list(range(9, 50))),
    ("todas", list(range(1239))),
    (" 1 - 3, 2 ", [0, 1, 2]),
])
def test_valid_ranges(value, expected):
    assert parse_page_range(value, 1239) == expected


@pytest.mark.parametrize("value", ["", "500-20", "abc", "0", "-1", "4-", "1,,2", "1240"])
def test_invalid_ranges(value):
    with pytest.raises(PageRangeError):
        parse_page_range(value, 1239)


def test_non_consecutive_groups_are_preserved():
    assert contiguous_groups([0, 1, 4, 5, 9]) == [[0, 1], [4, 5], [9]]
