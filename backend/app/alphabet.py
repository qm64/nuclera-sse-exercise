import csv
import re
from pathlib import Path

KNOWN_KINDS = frozenset({"standard", "non_standard", "ambiguity"})
EXPECTED_COLUMNS = ["code", "three_letter", "name", "kind"]
CODE_PATTERN = re.compile(r"[A-Z]")


class AlphabetError(Exception):
    """The alphabet file or the allowed-kinds setting is not valid."""


def _row_error(csv_path: Path, row_number: int, problem: str) -> AlphabetError:
    return AlphabetError(f"{csv_path}, row {row_number}: {problem}")


def _check_allowed_kinds(allowed_kinds: frozenset[str]) -> None:
    unknown = sorted(allowed_kinds - KNOWN_KINDS)
    if unknown:
        valid = ", ".join(sorted(KNOWN_KINDS))
        raise AlphabetError(
            f"Unknown allowed kind: {', '.join(unknown)}. Valid kinds: {valid}"
        )


def _read_rows(csv_path: Path) -> list[tuple[int, dict[str, str]]]:
    try:
        with csv_path.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != EXPECTED_COLUMNS:
                raise AlphabetError(
                    f"{csv_path}: columns must be exactly {','.join(EXPECTED_COLUMNS)}"
                )
            # line_num is the real file line; it differs from a record count
            # when the file has blank lines or multi-line fields.
            rows = [(reader.line_num, row) for row in reader]
    except FileNotFoundError:
        raise AlphabetError(f"{csv_path}: file not found") from None
    # The operator needs the path; the bare exception does not always give it.
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise AlphabetError(f"{csv_path}: cannot read the file: {error}") from error
    if not rows:
        raise AlphabetError(f"{csv_path}: no rows")
    return rows


def load_alphabet(
    csv_path: Path, allowed_kinds: frozenset[str] | None = None
) -> frozenset[str]:
    # Check the setting first so a misspelt kind gives its own error.
    if allowed_kinds is not None:
        _check_allowed_kinds(allowed_kinds)

    codes: set[str] = set()
    seen: set[str] = set()
    for row_number, row in _read_rows(csv_path):
        # A short row gives None, not a string.
        code = row["code"] or ""
        if not CODE_PATTERN.fullmatch(code):
            raise _row_error(
                csv_path, row_number, f"code {code!r} must be one uppercase letter"
            )
        if code in seen:
            raise _row_error(csv_path, row_number, f"code {code} occurs twice")
        seen.add(code)
        if row["kind"] not in KNOWN_KINDS:
            raise _row_error(csv_path, row_number, f"unknown kind {row['kind']!r}")
        if allowed_kinds is None or row["kind"] in allowed_kinds:
            codes.add(code)

    if not codes:
        raise AlphabetError(f"{csv_path}: no codes match the allowed kinds")
    return frozenset(codes)
