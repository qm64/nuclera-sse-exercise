ALL_CODES = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_MIDDLE_LETTERS = "RSTVWY" * 3


def make_middles(count, lengths):
    # Different start letters and end letters, so the middles never extend the common prefix or postfix.
    return [_MIDDLE_LETTERS[i % 6 : i % 6 + lengths[i % len(lengths)]] for i in range(count)]


def build_set(prefix, middles, postfix):
    return [prefix + middle + postfix for middle in middles]


# Same shape as the brief's accepted example: prefix 7, postfix 6, middles 5-9.
ACCEPT_SET = build_set("ACDEFGH", make_middles(20, [5, 6, 7, 8, 9]), "KLMNPQ")
# Same shape as the brief's rejected example: prefix 4, middles up to 11.
REJECT_SET = build_set("ACDE", make_middles(20, [5, 6, 7, 8, 9, 10, 11]), "KLMNPQR")
