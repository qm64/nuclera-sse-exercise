import pytest

from app.alphabet import AlphabetError, load_alphabet
from tests.conftest import REPO_ROOT

REAL_CSV = REPO_ROOT / "data" / "amino-acids.csv"
HEADER = "code,three_letter,name,kind\n"


def write_csv(tmp_path, body, header=HEADER):
    path = tmp_path / "codes.csv"
    path.write_text(header + body)
    return path


def test_d3_real_file_allows_all_26_codes():
    assert load_alphabet(REAL_CSV) == frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def test_d3_standard_kind_allows_20_codes():
    assert load_alphabet(REAL_CSV, frozenset({"standard"})) == frozenset("ACDEFGHIKLMNPQRSTVWY")


def test_d3_kinds_combine():
    codes = load_alphabet(REAL_CSV, frozenset({"standard", "non_standard"}))
    assert len(codes) == 22 and {"O", "U"} <= codes


@pytest.mark.parametrize("body, message", [
    ("AB,Xxx,Name,standard\n", "one uppercase letter"),
    ("a,Ala,Alanine,standard\n", "one uppercase letter"),
    ("1,One,One,standard\n", "one uppercase letter"),
    ("A,Ala,Alanine,standard\nA,Ala,Alanine,standard\n", "occurs twice"),
    ("A,Ala,Alanine,other\n", "unknown kind"),
    ("", "no rows"),
    ("\n,,,\n", "one uppercase letter"),
    ("A\n", "unknown kind"),
])
def test_d3_bad_file_stops_loading(tmp_path, body, message):
    with pytest.raises(AlphabetError, match=message):
        load_alphabet(write_csv(tmp_path, body))


def test_d3_error_names_file_and_row(tmp_path):
    path = write_csv(tmp_path, "A,Ala,Alanine,standard\nab,Xxx,Name,standard\n")
    with pytest.raises(AlphabetError, match=r"codes\.csv.*row 3"):
        load_alphabet(path)


def test_d3_wrong_header_stops_loading(tmp_path):
    with pytest.raises(AlphabetError, match="columns"):
        load_alphabet(write_csv(tmp_path, "A,Ala,Alanine,standard\n", header="letter,kind\n"))


def test_d3_missing_file_stops_loading(tmp_path):
    with pytest.raises(AlphabetError, match="not found"):
        load_alphabet(tmp_path / "missing.csv")


def test_d3_misspelt_allowed_kind_names_valid_kinds():
    with pytest.raises(AlphabetError, match="standrad.*ambiguity, non_standard, standard"):
        load_alphabet(REAL_CSV, frozenset({"standrad"}))


def test_d3_allowed_kinds_that_match_no_row_stop_loading(tmp_path):
    path = write_csv(tmp_path, "A,Ala,Alanine,standard\n")
    with pytest.raises(AlphabetError, match="no codes"):
        load_alphabet(path, frozenset({"ambiguity"}))


def test_d3_error_row_is_file_line_after_blank_line(tmp_path):
    path = write_csv(tmp_path, "\n,,,\n")
    with pytest.raises(AlphabetError, match=r"codes\.csv, row 3:"):
        load_alphabet(path)


def test_d3_file_with_byte_order_mark_loads(tmp_path):
    # Excel "CSV UTF-8" writes a BOM before the header.
    path = tmp_path / "codes.csv"
    path.write_bytes(b"\xef\xbb\xbf" + (HEADER + "A,Ala,Alanine,standard\n").encode())
    assert load_alphabet(path) == frozenset("A")


def _directory(tmp_path):
    return tmp_path


def _latin_1_file(tmp_path):
    path = tmp_path / "codes.csv"
    path.write_bytes((HEADER + "A,Ala,Alanin\xe9,standard\n").encode("latin-1"))
    return path


def _field_over_csv_limit(tmp_path):
    # An unclosed quote reads the rest of the file as one field, over the csv module's limit.
    return write_csv(tmp_path, 'A,Ala,"' + "x" * 200_000 + "\n")


@pytest.mark.parametrize("make_path", [_directory, _latin_1_file, _field_over_csv_limit],
                         ids=["directory", "not_utf_8", "csv_error"])
def test_d3_unreadable_file_gives_alphabet_error_with_path(tmp_path, make_path):
    path = make_path(tmp_path)
    with pytest.raises(AlphabetError, match=str(path)):
        load_alphabet(path)
