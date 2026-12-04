import pytest

from app.normalise import describe_character, normalise_name, normalise_sequence


@pytest.mark.parametrize("raw, expected", [
    ("acdefgh", "ACDEFGH"),
    ("  MKT\r\n", "MKT"),
    ("\xa0MKT\xa0", "MKT"),              # no-break space is whitespace
    ("\u2028MKT\u2029", "MKT"),          # line and paragraph separators are whitespace
    ("\tMKT\v\f\x85", "MKT"),
    ("MK T", "MK T"),                    # inner whitespace is kept; validation rejects it
    ("\u200bMKT", "\u200bMKT"),          # zero-width space is not whitespace, so not removed
    ("\ufeffMKT", "\ufeffMKT"),          # byte order mark is not whitespace, so not removed
])
def test_d5_normalise_sequence(raw, expected):
    assert normalise_sequence(raw) == expected


def test_d5_only_ascii_letters_change_case():  # Review Focus 2
    assert normalise_sequence("mkta\xdf") == "MKTA\xdf"
    assert normalise_sequence("ﬁ") == "ﬁ"


def test_d6_normalise_name_trims_and_keeps_case():
    assert normalise_name("  Screen 1 \r\n") == "Screen 1"


@pytest.mark.parametrize("character, expected", [
    ("J", "'J'"),
    ("\xe9", "'\xe9'"),
    (" ", "U+0020"),
    ("\u200b", "U+200B"),
    ("\ufeff", "U+FEFF"),
    ("\n", "U+000A"),
])
def test_d5_describe_character(character, expected):
    assert describe_character(character) == expected
