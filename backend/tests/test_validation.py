import pytest

from app.config import MAX_ANALYSED_SEQUENCES, MAX_REPORTED_POSITIONS
from app.validation import Rule, analyse_sequences, validate_name
from tests.sequence_sets import ACCEPT_SET, ALL_CODES, REJECT_SET, build_set, make_middles


def rules(analysis):
    return {error.rule for error in analysis.errors}

def errors_for(analysis, rule):
    return [error for error in analysis.errors if error.rule == rule]

def test_c1_c2_c3_accept_set_is_accepted():
    analysis = analyse_sequences(ACCEPT_SET, ALL_CODES)
    assert analysis.valid and analysis.errors == ()
    assert (analysis.prefix, analysis.postfix) == ("ACDEFGH", "KLMNPQ")
    assert {s.middle_length for s in analysis.sequences} == {5, 6, 7, 8, 9}

def test_c1_c3_reject_set_is_rejected():
    analysis = analyse_sequences(REJECT_SET, ALL_CODES)
    assert not analysis.valid
    assert rules(analysis) == {Rule.PREFIX_TOO_SHORT, Rule.MIDDLE_LENGTH}
    numbers = [e.sequence_numbers[0] for e in errors_for(analysis, Rule.MIDDLE_LENGTH)]
    assert numbers == [6, 7, 13, 14, 20]

@pytest.mark.parametrize("prefix, valid", [("ACDE", False), ("ACDEF", True)])
def test_c1_prefix_minimum_is_5(prefix, valid):
    analysis = analyse_sequences(build_set(prefix, make_middles(20, [5]), "KLMNP"), ALL_CODES)
    assert analysis.valid is valid
    if not valid:
        [error] = errors_for(analysis, Rule.PREFIX_TOO_SHORT)
        assert error.sequence_numbers is None
        assert error.details == {"min": 5, "actual": 4, "prefix": "ACDE"}

@pytest.mark.parametrize("postfix, valid", [("KLMN", False), ("KLMNP", True)])
def test_c2_postfix_minimum_is_5(postfix, valid):
    assert analyse_sequences(build_set("ACDEF", make_middles(20, [5]), postfix), ALL_CODES).valid is valid

@pytest.mark.parametrize("length, valid", [(1, False), (2, True), (9, True), (10, False)])
def test_c3_middle_must_be_2_to_9(length, valid):
    assert analyse_sequences(build_set("ACDEF", make_middles(20, [length]), "KLMNP"), ALL_CODES).valid is valid

def test_c3_overlap_gives_middle_of_zero_or_less():
    analysis = analyse_sequences(["ACDEFGHIKL"] * 20, ALL_CODES)
    assert all(s.middle_length == -10 for s in analysis.sequences)
    assert Rule.MIDDLE_LENGTH in rules(analysis)

@pytest.mark.parametrize("count", [19, 21])
def test_r3_count_must_be_20(count):
    analysis = analyse_sequences((ACCEPT_SET * 2)[:count], ALL_CODES)
    [error] = errors_for(analysis, Rule.SEQUENCE_COUNT)
    assert error.details == {"expected": 20, "actual": count}

def test_d5_lowercase_and_outer_whitespace_are_accepted():
    analysis = analyse_sequences([s.lower() + "\r\n" for s in ACCEPT_SET], ALL_CODES)
    assert analysis.valid
    assert analysis.sequences[0].sequence == ACCEPT_SET[0]

def test_d5_inner_whitespace_is_rejected():
    sequences = list(ACCEPT_SET)
    sequences[2] = sequences[2][:7] + " " + sequences[2][7:]
    [error] = errors_for(analyse_sequences(sequences, ALL_CODES), Rule.INNER_WHITESPACE)
    assert error.sequence_numbers == (3,) and error.details == {"positions": [8], "count": 1}
    assert error.message == (
        "Whitespace at position 8; sequences must not contain whitespace"
    )

def test_d3_invalid_character_reports_code_point_and_position():
    sequences = list(ACCEPT_SET)
    sequences[2] = sequences[2][:7] + "\u200b" + sequences[2][7:]
    [error] = errors_for(analyse_sequences(sequences, ALL_CODES), Rule.INVALID_CHARACTER)
    assert error.sequence_numbers == (3,)
    assert error.details == {
        "invalid": [{"character": "\u200b", "code_point": "U+200B", "position": 8}],
        "count": 1,
    }
    assert "U+200B at position 8" in error.message

def test_d3_restricted_alphabet_rejects_other_codes():
    sequences = [s.replace("R", "X") for s in ACCEPT_SET]
    analysis = analyse_sequences(sequences, ALL_CODES - {"X"})
    assert Rule.INVALID_CHARACTER in rules(analysis)

def test_d5_eszett_is_rejected_not_converted():  # Review Focus 2
    sequences = list(ACCEPT_SET)
    sequences[0] = sequences[0] + "ß"
    assert Rule.INVALID_CHARACTER in rules(analyse_sequences(sequences, ALL_CODES))

@pytest.mark.parametrize("make_sequence, rule", [
    (lambda s: "\ufeff" + s, Rule.INVALID_CHARACTER),               # byte order mark
    (lambda s: ">screen1", Rule.INVALID_CHARACTER),                 # FASTA header
    (lambda s: "1 " + s, Rule.INNER_WHITESPACE),                    # line number label
    (lambda s: s + "*", Rule.INVALID_CHARACTER),                    # stop
    (lambda s: s[:7] + "-" + s[7:], Rule.INVALID_CHARACTER),        # gap
    (lambda s: "\uff2d\uff2b\uff34" + s, Rule.INVALID_CHARACTER),  # full-width letters
], ids=["bom", "fasta_header", "line_label", "stop", "gap", "full_width"])
def test_d5_table_rejected_inputs(make_sequence, rule):  # design section 10: every D5 row
    sequences = list(ACCEPT_SET)
    sequences[2] = make_sequence(sequences[2])
    errors = errors_for(analyse_sequences(sequences, ALL_CODES), rule)
    assert (3,) in [e.sequence_numbers for e in errors]

def test_d7_length_limit_applies_after_trim():
    long_ok = ["A" * 2000 + "   "] + ACCEPT_SET[1:]
    too_long = ["A" * 2001] + ACCEPT_SET[1:]
    assert Rule.SEQUENCE_TOO_LONG not in rules(analyse_sequences(long_ok, ALL_CODES))
    [error] = errors_for(analyse_sequences(too_long, ALL_CODES), Rule.SEQUENCE_TOO_LONG)
    assert error.details == {"max": 2000, "actual": 2001}

def test_d4_all_errors_are_reported():
    sequences = REJECT_SET[:19]
    sequences[0] = sequences[0] + "1"
    assert {Rule.SEQUENCE_COUNT, Rule.INVALID_CHARACTER, Rule.PREFIX_TOO_SHORT} <= rules(analyse_sequences(sequences, ALL_CODES))

def test_d4_empty_sequences_are_left_out_of_prefix():
    sequences = list(ACCEPT_SET)
    sequences[4] = "   "
    analysis = analyse_sequences(sequences, ALL_CODES)
    assert analysis.prefix == "ACDEFGH"
    assert [e.sequence_numbers for e in errors_for(analysis, Rule.EMPTY_SEQUENCE)] == [(5,)]

def test_d4_fewer_than_two_sequences_gives_no_prefix():
    analysis = analyse_sequences(ACCEPT_SET[:1], ALL_CODES)
    assert analysis.prefix == "" and rules(analysis) == {Rule.SEQUENCE_COUNT}

@pytest.mark.parametrize("raw, name, rule", [
    ("  Screen 1 ", "Screen 1", None),
    ("", "", Rule.NAME_EMPTY),
    ("\u00a0\u200b", "\u200b", Rule.NAME_EMPTY),  # Review Focus 3
    ("x" * 100, "x" * 100, None),
    ("x" * 101, "x" * 101, Rule.NAME_TOO_LONG),
])
def test_d6_name_rules(raw, name, rule):
    normalised, errors = validate_name(raw)
    assert normalised == name
    assert [e.rule for e in errors] == ([rule] if rule else [])


def test_c3_overlap_message_names_the_overlap():
    analysis = analyse_sequences(["ACDEFGHIKL"] * 20, ALL_CODES)
    [error] = errors_for(analysis, Rule.MIDDLE_LENGTH)[:1]
    assert error.message == (
        "There is no middle section between the common prefix and postfix; "
        "it must be 2-9 amino acids"
    )
    assert error.details == {"min": 2, "max": 9, "actual": -10}


def test_c3_prefix_and_postfix_meeting_give_middle_of_zero():
    # Every sequence must match the common prefix and postfix with no middle.
    # Identical sequences always overlap, so half the set has a zero middle and half a valid one.
    middles = make_middles(10, [5, 6, 7, 8, 9])
    sequences = build_set("ACDEFGH", [""] * 10, "KLMNPQ") + build_set("ACDEFGH", middles, "KLMNPQ")
    analysis = analyse_sequences(sequences, ALL_CODES)
    assert (analysis.prefix, analysis.postfix) == ("ACDEFGH", "KLMNPQ")
    zero = [s for s in analysis.sequences if s.middle_length == 0]
    assert len(zero) == 10
    [error] = errors_for(analysis, Rule.MIDDLE_LENGTH)[:1]
    assert error.message == (
        "There is no middle section between the common prefix and postfix; "
        "it must be 2-9 amino acids"
    )
    assert error.details["actual"] == 0


def test_c3_long_middle_message_gives_the_length():
    analysis = analyse_sequences(build_set("ACDEF", make_middles(20, [10]), "KLMNP"), ALL_CODES)
    [error] = errors_for(analysis, Rule.MIDDLE_LENGTH)[:1]
    assert error.message == "Middle section is 10 amino acids; must be 2-9"


def test_d3_invalid_list_is_capped_and_count_is_total():
    sequences = list(ACCEPT_SET)
    sequences[0] = "1" * 50
    [error] = errors_for(analyse_sequences(sequences, ALL_CODES), Rule.INVALID_CHARACTER)
    assert len(error.details["invalid"]) == MAX_REPORTED_POSITIONS
    assert error.details["count"] == 50
    assert error.message.endswith("(49 more)")


def test_d7_whitespace_positions_are_capped_with_a_count():
    sequences = list(ACCEPT_SET)
    sequences[0] = "A" + " " * (MAX_REPORTED_POSITIONS + 5) + "A"
    [error] = errors_for(analyse_sequences(sequences, ALL_CODES), Rule.INNER_WHITESPACE)
    assert error.details["positions"] == list(range(2, MAX_REPORTED_POSITIONS + 2))
    assert error.details["count"] == MAX_REPORTED_POSITIONS + 5

def test_d7_too_many_sequences_give_only_the_count_error():
    analysis = analyse_sequences(["!"] * (MAX_ANALYSED_SEQUENCES + 1), ALL_CODES)
    assert [error.rule for error in analysis.errors] == [Rule.SEQUENCE_COUNT]
    assert analysis.sequences == () and not analysis.valid

def test_d7_sequences_up_to_the_analysis_limit_are_each_checked():
    analysis = analyse_sequences(["!"] * MAX_ANALYSED_SEQUENCES, ALL_CODES)
    assert len(errors_for(analysis, Rule.INVALID_CHARACTER)) == MAX_ANALYSED_SEQUENCES
