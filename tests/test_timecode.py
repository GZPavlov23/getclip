import pytest

from getclip.core.timecode import parse_timestamp


@pytest.mark.parametrize("text, expected", [
    ("0", 0),
    ("90", 90),
    ("1:30", 90),
    ("01:02:03", 3723),
    (" 2:00 ", 120),
])
def test_parses_valid_timestamps(text, expected):
    assert parse_timestamp(text) == expected


@pytest.mark.parametrize("text", ["", "abc", "1:60", "1:2:3:4", "1::2", "-5", "1.5"])
def test_rejects_invalid_timestamps(text):
    with pytest.raises(ValueError):
        parse_timestamp(text)
