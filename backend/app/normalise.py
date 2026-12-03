_ASCII_UPPERCASE = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def normalise_sequence(raw: str) -> str:
    # Only ASCII letters change case. Full Unicode uppercasing turns some
    # characters into several letters (for example "ß" into "SS"), which
    # can make an invalid sequence look valid.
    return raw.strip().translate(_ASCII_UPPERCASE)


def normalise_name(raw: str) -> str:
    # Names keep their case because they are labels shown to people.
    return raw.strip()


def describe_character(character: str) -> str:
    # Invisible and whitespace characters cannot be shown, so they are named by code point.
    if character.isspace() or not character.isprintable():
        return f"U+{ord(character):04X}"
    return f"'{character}'"
