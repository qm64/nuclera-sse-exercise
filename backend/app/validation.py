import os
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, auto

from app.config import (
    MAX_ANALYSED_SEQUENCES,
    MAX_MIDDLE_LENGTH,
    MAX_NAME_LENGTH,
    MAX_REPORTED_POSITIONS,
    MAX_SEQUENCE_LENGTH,
    MIN_MIDDLE_LENGTH,
    MIN_POSTFIX_LENGTH,
    MIN_PREFIX_LENGTH,
    REQUIRED_SEQUENCE_COUNT,
)
from app.normalise import describe_character, normalise_name, normalise_sequence

# Control and format characters (for example U+200B) have no visible form.
_INVISIBLE_CATEGORIES = {"Cc", "Cf"}


class Rule(StrEnum):
    # auto() gives the lowercase member name, which is the ID in the API.
    SEQUENCE_COUNT = auto()
    EMPTY_SEQUENCE = auto()
    INNER_WHITESPACE = auto()
    INVALID_CHARACTER = auto()
    SEQUENCE_TOO_LONG = auto()
    PREFIX_TOO_SHORT = auto()
    POSTFIX_TOO_SHORT = auto()
    MIDDLE_LENGTH = auto()
    NAME_EMPTY = auto()
    NAME_TOO_LONG = auto()
    DUPLICATE_NAME = auto()
    STORE_FULL = auto()
    BODY_TOO_LARGE = auto()
    REQUEST_SHAPE = auto()
    NOT_FOUND = auto()
    METHOD_NOT_ALLOWED = auto()


@dataclass(frozen=True)
class RuleViolation:
    rule: Rule
    message: str
    sequence_numbers: tuple[int, ...] | None = None
    details: Mapping[str, object] | None = None


@dataclass(frozen=True)
class SequenceAnalysis:
    number: int  # position in the request, from 1
    sequence: str  # normalised
    middle_start: int
    middle_length: int  # 0 or less when prefix and postfix overlap


@dataclass(frozen=True)
class Analysis:
    valid: bool
    prefix: str
    postfix: str
    # Empty sequences are left out; each entry keeps its own request number.
    sequences: tuple[SequenceAnalysis, ...]
    errors: tuple[RuleViolation, ...]


def analyse_sequences(raw_sequences: Sequence[str], alphabet: frozenset[str]) -> Analysis:
    errors: list[RuleViolation] = []

    # Step 1: normalise (D5).
    normalised = [normalise_sequence(raw) for raw in raw_sequences]

    # Step 2: count.
    if len(normalised) != REQUIRED_SEQUENCE_COUNT:
        errors.append(
            RuleViolation(
                Rule.SEQUENCE_COUNT,
                f"Expected {REQUIRED_SEQUENCE_COUNT} sequences; got {len(normalised)}",
                details={"expected": REQUIRED_SEQUENCE_COUNT, "actual": len(normalised)},
            )
        )
    # Far too many sequences is a paste error; one error per sequence would only make the response large.
    if len(normalised) > MAX_ANALYSED_SEQUENCES:
        return Analysis(False, "", "", (), tuple(errors))

    # Step 3: each sequence.
    for number, sequence in enumerate(normalised, start=1):
        errors.extend(_check_sequence(number, sequence, alphabet))

    # Steps 4 and 5: prefix, postfix, middles. They run even after earlier
    # errors so the live preview has data, but empty sequences would make the
    # common prefix and postfix empty for all.
    non_empty = [(n, s) for n, s in enumerate(normalised, start=1) if s]
    if len(non_empty) < 2:
        return Analysis(not errors, "", "", (), tuple(errors))

    values = [sequence for _, sequence in non_empty]
    prefix = _longest_common_prefix(values)
    postfix = _longest_common_postfix(values)
    analyses = tuple(
        SequenceAnalysis(n, s, len(prefix), len(s) - len(prefix) - len(postfix))
        for n, s in non_empty
    )
    errors.extend(_check_prefix_postfix(prefix, postfix))
    errors.extend(_check_middles(analyses))
    return Analysis(not errors, prefix, postfix, analyses, tuple(errors))


def validate_name(raw_name: str) -> tuple[str, tuple[RuleViolation, ...]]:
    name = normalise_name(raw_name)
    errors: list[RuleViolation] = []
    # A name made only of invisible characters looks empty to the user.
    if not any(
        not character.isspace() and unicodedata.category(character) not in _INVISIBLE_CATEGORIES
        for character in name
    ):
        errors.append(RuleViolation(Rule.NAME_EMPTY, "Name must not be empty"))
    if len(name) > MAX_NAME_LENGTH:
        errors.append(
            RuleViolation(
                Rule.NAME_TOO_LONG,
                f"Name is {len(name)} characters; maximum is {MAX_NAME_LENGTH}",
                details={"max": MAX_NAME_LENGTH, "actual": len(name)},
            )
        )
    return name, tuple(errors)


def _check_sequence(number: int, sequence: str, alphabet: frozenset[str]) -> list[RuleViolation]:
    if not sequence:
        return [_sequence_violation(Rule.EMPTY_SEQUENCE, number, "Sequence is empty")]

    errors: list[RuleViolation] = []
    whitespace_positions = [p for p, c in enumerate(sequence, start=1) if c.isspace()]
    if whitespace_positions:
        errors.append(
            _sequence_violation(
                Rule.INNER_WHITESPACE,
                number,
                f"Whitespace at position {whitespace_positions[0]}; sequences must not contain whitespace",
                {
                    "positions": whitespace_positions[:MAX_REPORTED_POSITIONS],
                    "count": len(whitespace_positions),
                },
            )
        )

    # Whitespace is reported above only, not a second time as an invalid character.
    invalid = [
        (p, c) for p, c in enumerate(sequence, start=1) if not c.isspace() and c not in alphabet
    ]
    if invalid:
        first_position, first_character = invalid[0]
        message = (
            f"{describe_character(first_character)} at position {first_position} "
            "is not an allowed amino acid code"
        )
        if len(invalid) > 1:
            message += f" ({len(invalid) - 1} more)"
        errors.append(
            _sequence_violation(
                Rule.INVALID_CHARACTER,
                number,
                message,
                {
                    "invalid": [
                        {"character": c, "code_point": f"U+{ord(c):04X}", "position": p}
                        for p, c in invalid[:MAX_REPORTED_POSITIONS]
                    ],
                    "count": len(invalid),
                },
            )
        )

    if len(sequence) > MAX_SEQUENCE_LENGTH:
        errors.append(
            _sequence_violation(
                Rule.SEQUENCE_TOO_LONG,
                number,
                f"Sequence is {len(sequence)} amino acids; maximum is {MAX_SEQUENCE_LENGTH}",
                {"max": MAX_SEQUENCE_LENGTH, "actual": len(sequence)},
            )
        )
    return errors


def _check_prefix_postfix(prefix: str, postfix: str) -> list[RuleViolation]:
    errors: list[RuleViolation] = []
    for rule, label, value, minimum in (
        (Rule.PREFIX_TOO_SHORT, "prefix", prefix, MIN_PREFIX_LENGTH),
        (Rule.POSTFIX_TOO_SHORT, "postfix", postfix, MIN_POSTFIX_LENGTH),
    ):
        if len(value) < minimum:
            errors.append(
                RuleViolation(
                    rule,
                    f"Longest common {label} '{value}' is {len(value)} amino acids; minimum is {minimum}",
                    details={"min": minimum, "actual": len(value), label: value},
                )
            )
    return errors


def _check_middles(analyses: Sequence[SequenceAnalysis]) -> list[RuleViolation]:
    return [
        _sequence_violation(
            Rule.MIDDLE_LENGTH,
            item.number,
            _middle_message(item.middle_length),
            {"min": MIN_MIDDLE_LENGTH, "max": MAX_MIDDLE_LENGTH, "actual": item.middle_length},
        )
        for item in analyses
        if not MIN_MIDDLE_LENGTH <= item.middle_length <= MAX_MIDDLE_LENGTH
    ]


def _middle_message(middle_length: int) -> str:
    allowed = f"{MIN_MIDDLE_LENGTH}-{MAX_MIDDLE_LENGTH} amino acids"
    # Zero means prefix and postfix meet; negative means they overlap. The text covers both.
    if middle_length <= 0:
        return f"There is no middle section between the common prefix and postfix; it must be {allowed}"
    return f"Middle section is {middle_length} amino acids; must be {MIN_MIDDLE_LENGTH}-{MAX_MIDDLE_LENGTH}"


def _sequence_violation(
    rule: Rule, number: int, message: str, details: Mapping[str, object] | None = None
) -> RuleViolation:
    return RuleViolation(rule, message, sequence_numbers=(number,), details=details)


def _longest_common_prefix(values: Sequence[str]) -> str:
    return os.path.commonprefix(list(values))


def _longest_common_postfix(values: Sequence[str]) -> str:
    return os.path.commonprefix([value[::-1] for value in values])[::-1]
