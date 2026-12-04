# Protein Screening Experiments App: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the web app that creates, validates, and lists protein screening experiments, packaged as one Docker image.

**Architecture:** A FastAPI backend holds all rules and the in-memory store, and serves the built React frontend from the same origin. The validation logic is pure functions with no web code. The store is behind a repository interface, which is the cloud boundary.

**Tech Stack:** Python 3.15, FastAPI, Uvicorn, pytest, httpx2; Node 26 LTS, React, TypeScript, Vite, Vitest; Docker.

**Spec:** [docs/specs/design.md](../specs/design.md), which refers to the decisions in [docs/specs/requirements.md](../specs/requirements.md). Read both before Task 1.

## Global Constraints

- Python 3.15 (`python:3.15.2-slim`). Node 26 LTS (`node:26.14.0-slim`).
- Backend runtime dependencies: `fastapi`, `uvicorn` only. Backend test dependencies: `pytest`, `httpx2` only (Starlette's test client asks for `httpx2`; `httpx` gives a deprecation warning). Pin each with `==` to the latest release at implementation time.
- Frontend runtime dependencies: `react`, `react-dom` only. Dev dependencies: what the Vite `react-ts` template installs, plus `vitest`. No router, no state library, no CSS framework, no component test library.
- Constants (backend `app/config.py`), exact values: `REQUIRED_SEQUENCE_COUNT = 20`, `MIN_PREFIX_LENGTH = 5`, `MIN_POSTFIX_LENGTH = 5`, `MIN_MIDDLE_LENGTH = 2`, `MAX_MIDDLE_LENGTH = 9`, `MAX_SEQUENCE_LENGTH = 2000`, `MAX_NAME_LENGTH = 100`, `MAX_REQUEST_BODY_BYTES = 64 * 1024`, `MAX_EXPERIMENTS = 1000`, `MAX_REPORTED_POSITIONS = 20`, `MAX_ANALYSED_SEQUENCES = 2 * REQUIRED_SEQUENCE_COUNT`.
- Constants (frontend `src/constants.ts`): `REQUIRED_SEQUENCE_COUNT = 20`, `PREVIEW_DEBOUNCE_MS = 300`, `LIST_POLL_INTERVAL_MS = 5000`, `REQUEST_TIMEOUT_MS = 10000`.
- All API paths start with `/api`. The frontend uses relative paths only.
- Names and sequences render as text. Never use `dangerouslySetInnerHTML` or `innerHTML`.
- Do not copy text or example sequences from the exercise brief. The brief PDF must never be committed or copied into the Docker build context.
- Test names contain the ID they prove (`R`, `C`, or `D` number), for example `test_c1_prefix_of_4_is_rejected`.
- Code comments give the reason, not a description. Use Simplified Technical English in comments and documents.
- One commit per task, at the task's last step. End each commit message with the session's attribution lines.
- Backend commands run from `backend/` with the virtual environment from Task 1. Frontend commands run from `frontend/`.

## Review Focus

Spec-implied failures that no decision names directly. Each has a test in its owning task.

1. `ALLOWED_KINDS` with a misspelt kind (`standrad`) gives an empty alphabet, and every experiment is rejected with no clear cause. Expected: the app does not start, and the error names the valid kinds. Test: Task 2.
2. `"ß".upper()` is `"SS"` in Python, so a full Unicode uppercase converts an invalid character into valid codes. Expected: only ASCII `a`–`z` change case; `ß` is rejected. Test: Task 3.
3. A name that contains only invisible characters (`"\u200b"`) passes "not empty" and shows as a blank row in the shared list. Expected: rejected as `name_empty`. Test: Task 4.
4. A request body larger than 64 KB sent with no `Content-Length` header (chunked) passes a header-only size check. Expected: 413. Test: Task 7.
5. Preview responses that arrive out of order show the analysis of older text. Expected: only the latest request's result is shown. Test: Task 8.

---

### Task 1: Backend skeleton, settings, and health endpoint

**Files:**
- Create: `backend/requirements.txt`, `backend/requirements-dev.txt`, `backend/pytest.ini`
- Create: `backend/app/__init__.py`, `backend/app/config.py`, `backend/app/api.py`, `backend/app/main.py`
- Create: `backend/tests/__init__.py`, `backend/tests/conftest.py`, `backend/tests/test_config.py`, `backend/tests/test_health.py`
- Modify: `.gitignore`

**Interfaces:**
- Produces:
  - `app.config`: all backend constants from Global Constraints.
  - `app.config.Settings` (frozen dataclass): `alphabet_csv: Path`, `allowed_kinds: frozenset[str] | None`, `serve_frontend: bool`, `frontend_dist: Path`, `max_experiments: int = MAX_EXPERIMENTS`.
  - `Settings.from_env(env: Mapping[str, str] = os.environ) -> Settings`. Variables: `AMINO_ACIDS_CSV` (default `<repo>/data/amino-acids.csv`), `ALLOWED_KINDS` (comma-separated, spaces trimmed; unset or empty gives `None`, which means all kinds), `SERVE_FRONTEND` (`true` or `false`, any case; default `false`; other values raise `ValueError`), `FRONTEND_DIST` (default `<repo>/frontend/dist`). `<repo>` is `Path(__file__).resolve().parents[2]`.
  - `app.main.create_app(settings: Settings | None = None) -> FastAPI`. `None` means `Settings.from_env()`. Uvicorn runs it with `--factory`.
  - `app.api.create_api_router() -> APIRouter` with prefix `/api`.
  - `tests/conftest.py`: `REPO_ROOT: Path`, fixture `test_settings(tmp_path) -> Settings` (real CSV, `allowed_kinds=None`, `serve_frontend=False`, `frontend_dist=tmp_path / "dist"`).

- [ ] **Step 1: Set up the environment**

`backend/requirements.txt`: `fastapi==<latest>`, `uvicorn==<latest>`. `backend/requirements-dev.txt`: `-r requirements.txt`, `pytest==<latest>`, `httpx2==<latest>`. `backend/pytest.ini`: `[pytest]` with `testpaths = tests` and `pythonpath = .`. Add to `.gitignore`: `.venv/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, `dist/`.

Run: `cd backend && python3.15 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`
Expected: installs with no error.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_config.py
def test_settings_defaults_point_into_repo():
    settings = Settings.from_env({})
    assert settings.alphabet_csv == REPO_ROOT / "data" / "amino-acids.csv"
    assert settings.allowed_kinds is None
    assert settings.serve_frontend is False
    assert settings.frontend_dist == REPO_ROOT / "frontend" / "dist"
    assert settings.max_experiments == 1000

def test_d3_allowed_kinds_are_split_and_trimmed():
    settings = Settings.from_env({"ALLOWED_KINDS": "standard, ambiguity"})
    assert settings.allowed_kinds == frozenset({"standard", "ambiguity"})

def test_d3_empty_allowed_kinds_means_all():
    assert Settings.from_env({"ALLOWED_KINDS": " "}).allowed_kinds is None

@pytest.mark.parametrize("value, expected", [("true", True), ("TRUE", True), ("false", False)])
def test_d1_serve_frontend_values(value, expected):
    assert Settings.from_env({"SERVE_FRONTEND": value}).serve_frontend is expected

def test_d1_serve_frontend_rejects_other_values():
    with pytest.raises(ValueError, match="SERVE_FRONTEND"):
        Settings.from_env({"SERVE_FRONTEND": "yes"})

# tests/test_health.py
def test_health_returns_ok(test_settings):
    response = TestClient(create_app(test_settings)).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_openapi_docs_are_under_api(test_settings):
    client = TestClient(create_app(test_settings))
    assert client.get("/api/docs").status_code == 200
    assert client.get("/api/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 404
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `.venv/bin/pytest -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app'` or import errors.

- [ ] **Step 4: Implement `config.py`, `api.py` (health route only), and `main.py`**

`create_app` passes `docs_url="/api/docs"`, `openapi_url="/api/openapi.json"`, `redoc_url=None` to `FastAPI`. The health route is `async def`.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/pytest -v`
Expected: all PASS.

- [ ] **Step 6: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: `config.py` holds every setting name and default once; `main.py` reads none of them directly. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 7: Commit**

```bash
git add .gitignore backend
git commit -m "Add backend skeleton, settings, and health endpoint"
```

---

### Task 2: Alphabet loader (D3)

**Files:**
- Create: `backend/app/alphabet.py`, `backend/tests/test_alphabet.py`

**Interfaces:**
- Consumes: `REPO_ROOT` (Task 1).
- Produces:
  - `class AlphabetError(Exception)`.
  - `KNOWN_KINDS = frozenset({"standard", "non_standard", "ambiguity"})`.
  - `load_alphabet(csv_path: Path, allowed_kinds: frozenset[str] | None = None) -> frozenset[str]`.

Checks, each raising `AlphabetError` with a message that names the file and the row number where one applies: file not found; header not exactly `code,three_letter,name,kind`; no data rows; a code that is not exactly one ASCII uppercase letter; a code that occurs twice; a kind not in `KNOWN_KINDS`; an allowed kind not in `KNOWN_KINDS` (message lists the valid kinds, sorted, comma-separated); an empty result.

- [ ] **Step 1: Write the failing tests**

```python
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
])
def test_d3_bad_file_stops_loading(tmp_path, body, message):
    with pytest.raises(AlphabetError, match=message):
        load_alphabet(write_csv(tmp_path, body))

def test_d3_wrong_header_stops_loading(tmp_path):
    with pytest.raises(AlphabetError, match="columns"):
        load_alphabet(write_csv(tmp_path, "A,Ala,Alanine,standard\n", header="letter,kind\n"))

def test_d3_missing_file_stops_loading(tmp_path):
    with pytest.raises(AlphabetError, match="not found"):
        load_alphabet(tmp_path / "missing.csv")

def test_d3_misspelt_allowed_kind_names_valid_kinds():  # Review Focus 1
    with pytest.raises(AlphabetError, match="standrad.*ambiguity, non_standard, standard"):
        load_alphabet(REAL_CSV, frozenset({"standrad"}))
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_alphabet.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.alphabet'`.

- [ ] **Step 3: Implement `load_alphabet` in `app/alphabet.py`**

Use `csv.DictReader`. Check the allowed kinds before reading the file, so a misspelt setting gives its own error.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_alphabet.py -v`
Expected: all PASS.

- [ ] **Step 5: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: One function for each check if `load_alphabet` is long; error messages share one format (file and row). Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 6: Commit**

```bash
git add backend/app/alphabet.py backend/tests/test_alphabet.py
git commit -m "Add amino acid alphabet loader with startup checks"
```

---

### Task 3: Normalisation (D5)

**Files:**
- Create: `backend/app/normalise.py`, `backend/tests/test_normalise.py`

**Interfaces:**
- Produces:
  - `normalise_sequence(raw: str) -> str`: `raw.strip()` (Python's whitespace definition, D5), then convert ASCII `a`–`z` to uppercase. No other character changes.
  - `normalise_name(raw: str) -> str`: `raw.strip()`. Case is kept.
  - `describe_character(character: str) -> str`: `"'J'"` for a visible character; `"U+200B"` (uppercase hex, at least 4 digits) when `character.isspace()` or not `character.isprintable()`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("raw, expected", [
    ("acdefgh", "ACDEFGH"),
    ("  MKT\r\n", "MKT"),
    ("\u00a0MKT\u00a0", "MKT"),
    ("\u2028MKT\u2029", "MKT"),
    ("\tMKT\v\f\x85", "MKT"),
    ("MK T", "MK T"),            # inner whitespace is kept; validation rejects it
    ("\u200bMKT", "\u200bMKT"),  # not whitespace, so not removed
    ("\ufeffMKT", "\ufeffMKT"),
])
def test_d5_normalise_sequence(raw, expected):
    assert normalise_sequence(raw) == expected

def test_d5_only_ascii_letters_change_case():  # Review Focus 2
    assert normalise_sequence("mktaß") == "MKTAß"
    assert normalise_sequence("ﬁ") == "ﬁ"

def test_d6_normalise_name_trims_and_keeps_case():
    assert normalise_name("  Screen 1 \r\n") == "Screen 1"

@pytest.mark.parametrize("character, expected", [
    ("J", "'J'"), ("é", "'é'"), (" ", "U+0020"), ("\u200b", "U+200B"), ("\ufeff", "U+FEFF"), ("\n", "U+000A"),
])
def test_d5_describe_character(character, expected):
    assert describe_character(character) == expected
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_normalise.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement the three functions in `app/normalise.py`**

Add a comment on the case conversion that gives the reason: full Unicode uppercase can change one character into valid codes (`ß` to `SS`).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest tests/test_normalise.py -v`
Expected: all PASS.

- [ ] **Step 5: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: No limit or character set written as a literal outside `config.py`; comments give reasons only. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 6: Commit**

```bash
git add backend/app/normalise.py backend/tests/test_normalise.py
git commit -m "Add sequence and name normalisation"
```

---

### Task 4: Validation rules (C1–C3, D3–D7)

**Files:**
- Create: `backend/app/validation.py`, `backend/tests/sequence_sets.py`, `backend/tests/test_validation.py`

**Interfaces:**
- Consumes: constants (Task 1); `normalise_sequence`, `normalise_name`, `describe_character` (Task 3).
- Produces:
  - `class Rule(StrEnum)`: `SEQUENCE_COUNT = "sequence_count"`, `EMPTY_SEQUENCE`, `INNER_WHITESPACE`, `INVALID_CHARACTER`, `SEQUENCE_TOO_LONG`, `PREFIX_TOO_SHORT`, `POSTFIX_TOO_SHORT`, `MIDDLE_LENGTH`, `NAME_EMPTY`, `NAME_TOO_LONG`, `DUPLICATE_NAME`, `STORE_FULL`, `BODY_TOO_LARGE`, `REQUEST_SHAPE`, `NOT_FOUND`. Each value is the lowercase member name.
  - `@dataclass(frozen=True) class RuleViolation`: `rule: Rule`, `message: str`, `sequence_numbers: tuple[int, ...] | None = None`, `details: Mapping[str, object] | None = None`.
  - `@dataclass(frozen=True) class SequenceAnalysis`: `number: int` (from 1), `sequence: str` (normalised), `middle_start: int`, `middle_length: int`.
  - `@dataclass(frozen=True) class Analysis`: `valid: bool`, `prefix: str`, `postfix: str`, `sequences: tuple[SequenceAnalysis, ...]`, `errors: tuple[RuleViolation, ...]`.
  - `analyse_sequences(raw_sequences: Sequence[str], alphabet: frozenset[str]) -> Analysis`.
  - `validate_name(raw_name: str) -> tuple[str, tuple[RuleViolation, ...]]`: the normalised name and its violations.
  - `tests/sequence_sets.py`: `ALL_CODES`, `make_middles(count: int, lengths: Sequence[int]) -> list[str]`, `build_set(prefix: str, middles: Sequence[str], postfix: str) -> list[str]`, `ACCEPT_SET`, `REJECT_SET`.

Rules for `analyse_sequences` (design section 7.1):
- One violation per failing sequence for `EMPTY_SEQUENCE`, `INNER_WHITESPACE`, `INVALID_CHARACTER`, `SEQUENCE_TOO_LONG`, `MIDDLE_LENGTH`, with `sequence_numbers=(n,)`.
- `INVALID_CHARACTER` details: `{"invalid": [{"character", "code_point", "position"}, ...], "count": k}`. The list holds the first `MAX_REPORTED_POSITIONS` invalid characters; `count` is the total. Positions from 1. Message: `f"{describe_character(c)} at position {p} is not an allowed amino acid code"`, plus `f" ({k} more)"` when more exist.
- `INNER_WHITESPACE` details: `{"positions": [...], "count": k}`, with the same cap as `INVALID_CHARACTER`. Message names the first position. Whitespace characters are reported only here, not also as `INVALID_CHARACTER`.
- `SEQUENCE_TOO_LONG` uses the normalised length. Details `{"max": 2000, "actual": n}`.
- `SEQUENCE_COUNT` details `{"expected": 20, "actual": n}`. Message `f"Expected 20 sequences; got {n}"`. When `n > MAX_ANALYSED_SEQUENCES`, this is the only violation, and the analysis has no prefix, postfix or sequences.
- Prefix and postfix use the non-empty sequences only. With fewer than 2 non-empty sequences, both are `""` and C1–C3 are not checked.
- `PREFIX_TOO_SHORT` and `POSTFIX_TOO_SHORT` have no `sequence_numbers`. Details `{"min": 5, "actual": n, "prefix": "..."}` (or `"postfix"`). Message `f"Longest common prefix '{prefix}' is {n} amino acids; minimum is 5"`.
- `middle_start = len(prefix)`. `middle_length = len(sequence) - len(prefix) - len(postfix)`, which is 0 when they meet and less than 0 when they overlap. `MIDDLE_LENGTH` details `{"min": 2, "max": 9, "actual": n}`. Message `f"Middle section is {n} amino acids; must be 2-9"`; for `n <= 0`, `"There is no middle section between the common prefix and postfix; it must be 2-9 amino acids"`.
- Messages do not contain the sequence number; the frontend adds the line number.
- `validate_name`: `NAME_EMPTY` when no character remains that is not whitespace and not Unicode category `Cc` or `Cf`. `NAME_TOO_LONG` details `{"max": 100, "actual": n}`.

- [ ] **Step 1: Write `tests/sequence_sets.py`**

```python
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
```

- [ ] **Step 2: Write the failing tests**

```python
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
    assert error.sequence_numbers == (3,) and error.details == {"positions": [8]}

def test_d3_invalid_character_reports_code_point_and_position():
    sequences = list(ACCEPT_SET)
    sequences[2] = sequences[2][:7] + "\u200b" + sequences[2][7:]
    [error] = errors_for(analyse_sequences(sequences, ALL_CODES), Rule.INVALID_CHARACTER)
    assert error.sequence_numbers == (3,)
    assert error.details == {"invalid": [{"character": "\u200b", "code_point": "U+200B", "position": 8}]}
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
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_validation.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.validation'`.

- [ ] **Step 4: Implement `app/validation.py`**

Private helpers `_longest_common_prefix(values: Sequence[str]) -> str` and `_longest_common_postfix(values: Sequence[str]) -> str`. Use `os.path.commonprefix` for the prefix, and the same function on reversed strings for the postfix.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `.venv/bin/pytest -v`
Expected: all PASS.

- [ ] **Step 6: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: Repeated violation building moves to one helper; limits come from `config.py`; `analyse_sequences` reads as the order in design section 7.1. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 7: Commit**

```bash
git add backend/app/validation.py backend/tests/sequence_sets.py backend/tests/test_validation.py
git commit -m "Add design criteria and name validation"
```

---

### Task 5: Experiment repository (D2, D6, D7, D9)

**Files:**
- Create: `backend/app/repository.py`, `backend/tests/test_repository.py`

**Interfaces:**
- Consumes: `Analysis`, `analyse_sequences` (Task 4); `ACCEPT_SET`, `ALL_CODES` (Task 4 tests); `MAX_EXPERIMENTS` (Task 1).
- Produces:
  - `@dataclass(frozen=True) class Experiment`: `id: str`, `name: str`, `created_at: datetime`, `sequences: tuple[str, ...]`, `analysis: Analysis`.
  - `class DuplicateNameError(Exception)` with attribute `existing: Experiment`.
  - `class StoreFullError(Exception)` with attribute `limit: int`.
  - `class ExperimentRepository(Protocol)`: `add_if_name_unique(name: str, sequences: Sequence[str], analysis: Analysis) -> Experiment`; `list_newest_first() -> list[Experiment]`; `get(experiment_id: str) -> Experiment | None`.
  - `class InMemoryExperimentRepository`: `__init__(self, max_experiments: int = MAX_EXPERIMENTS, clock: Callable[[], datetime] = <UTC now>)`.

Behaviour: IDs are `f"EXP-{n:04d}"` from a counter that starts at 1. Name comparison uses `name.casefold()`. Duplicate is checked before full. `add_if_name_unique` holds `self._lock` (`threading.Lock`) for the check, the ID, and the insert; the comment gives the reason (design section 6). `get` compares IDs without case (`"exp-0001"` finds `EXP-0001`), because people type the IDs. The list order is insertion order, reversed.

- [ ] **Step 1: Write the failing tests**

```python
ANALYSIS = analyse_sequences(ACCEPT_SET, ALL_CODES)
FIXED_TIME = datetime(2026, 12, 2, 14, 3, tzinfo=UTC)

def make_repo(max_experiments=1000):
    return InMemoryExperimentRepository(max_experiments=max_experiments, clock=lambda: FIXED_TIME)

def add(repo, name):
    return repo.add_if_name_unique(name, ACCEPT_SET, ANALYSIS)

def test_d6_ids_are_sequential_with_creation_time():
    repo = make_repo()
    first, second = add(repo, "A"), add(repo, "B")
    assert (first.id, second.id) == ("EXP-0001", "EXP-0002")
    assert first.created_at == FIXED_TIME

def test_d6_duplicate_name_is_case_insensitive():
    repo = make_repo()
    add(repo, "Screen 1")
    with pytest.raises(DuplicateNameError) as raised:
        add(repo, "screen 1")
    assert (raised.value.existing.id, raised.value.existing.name) == ("EXP-0001", "Screen 1")

def test_d7_store_full():
    repo = make_repo(max_experiments=2)
    add(repo, "A"); add(repo, "B")
    with pytest.raises(StoreFullError) as raised:
        add(repo, "C")
    assert raised.value.limit == 2

def test_d6_duplicate_is_checked_before_full():
    repo = make_repo(max_experiments=1)
    add(repo, "A")
    with pytest.raises(DuplicateNameError):
        add(repo, "a")

def test_d9_list_is_newest_first():
    repo = make_repo()
    for name in ["A", "B", "C"]:
        add(repo, name)
    assert [e.id for e in repo.list_newest_first()] == ["EXP-0003", "EXP-0002", "EXP-0001"]

def test_d6_get_ignores_id_case_and_returns_none_when_missing():
    repo = make_repo()
    add(repo, "A")
    assert repo.get("exp-0001").name == "A"
    assert repo.get("EXP-0099") is None

def test_d2_simultaneous_creates_with_one_name_give_one_experiment():
    repo = make_repo()
    barrier = threading.Barrier(32)
    def create():
        barrier.wait()
        try:
            return add(repo, "Same").id
        except DuplicateNameError:
            return None
    with ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(lambda _: create(), range(32)))
    assert len([r for r in results if r]) == 1

def test_d2_simultaneous_creates_give_unique_ids():
    repo = make_repo()
    with ThreadPoolExecutor(max_workers=32) as pool:
        ids = list(pool.map(lambda i: add(repo, f"Name {i}").id, range(200)))
    assert len(set(ids)) == 200
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_repository.py -v`
Expected: FAIL with `ModuleNotFoundError`.

- [ ] **Step 3: Implement `app/repository.py`**

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest -v`
Expected: all PASS.

- [ ] **Step 5: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: The lock covers only the check, the ID, and the insert; no limit written as a literal. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 6: Commit**

```bash
git add backend/app/repository.py backend/tests/test_repository.py
git commit -m "Add in-memory experiment repository"
```

---

### Task 6: API endpoints and error shape (R3–R6, D4, D6, D7)

**Files:**
- Modify: `backend/app/api.py`, `backend/app/main.py`
- Create: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces:
  - `create_app` loads the alphabet with `load_alphabet(settings.alphabet_csv, settings.allowed_kinds)` and stores it and `InMemoryExperimentRepository(settings.max_experiments)` on `app.state.alphabet` and `app.state.repository`. Routes read them from `request.app.state`.
  - `error_response(status_code: int, violations: Sequence[RuleViolation]) -> JSONResponse` in `api.py`: body `{"errors": [...]}`. Each item has `rule`, `message`, and also `sequence_numbers` and `details` when they are not `None`.
  - JSON shapes (design section 7.2): summary `{id, name, created_at, sequence_count}`; detail adds `sequences` and `analysis`; analysis `{valid, prefix, postfix, sequences: [{number, sequence, middle_start, middle_length}], errors}`. `created_at` is ISO 8601 UTC. Use Pydantic response models so that the OpenAPI page shows them.
  - Request models: `ValidateRequest {sequences: list[str]}`, `CreateExperimentRequest {name: str, sequences: list[str]}`.
  - Exception handler for `RequestValidationError`: 422, one `REQUEST_SHAPE` violation per Pydantic error, message `f"{'.'.join(map(str, loc))}: {msg}"`.

`POST /api/experiments` order (design section 7.1): name rules and `analyse_sequences` together (422 with all violations), then `add_if_name_unique` (409). `DUPLICATE_NAME` message: `f"Name '{name}' matches existing experiment {id} '{existing name}' (names are compared without case or surrounding spaces)"`, details `{"existing": {"id", "name", "created_at"}}`. `STORE_FULL` message: `f"The store holds the maximum of {limit} experiments; no more can be created until the app restarts"`. `GET /api/experiments/{id}` not found: 404 with `NOT_FOUND`. All routes are `async def`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.fixture
def client(test_settings):
    return TestClient(create_app(test_settings))

def create(client, name="Screen 1", sequences=ACCEPT_SET):
    return client.post("/api/experiments", json={"name": name, "sequences": sequences})

def test_r3_create_returns_201_with_detail(client):
    body = create(client).json()
    assert body["id"] == "EXP-0001" and body["name"] == "Screen 1"
    assert body["sequence_count"] == 20 and body["sequences"] == ACCEPT_SET
    assert body["analysis"]["valid"] is True and body["analysis"]["prefix"] == "ACDEFGH"

def test_r4_invalid_set_returns_422_with_all_errors(client):
    response = create(client, sequences=REJECT_SET)
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert {e["rule"] for e in errors} == {"prefix_too_short", "middle_length"}
    assert "sequence_numbers" not in next(e for e in errors if e["rule"] == "prefix_too_short")

def test_d6_duplicate_name_returns_409_naming_existing(client):
    create(client)
    response = create(client, name=" screen 1 ")
    assert response.status_code == 409
    [error] = response.json()["errors"]
    assert error["rule"] == "duplicate_name"
    assert error["details"]["existing"]["id"] == "EXP-0001"
    assert "EXP-0001" in error["message"] and "'Screen 1'" in error["message"]

def test_d6_content_errors_come_before_duplicate(client):
    create(client)
    response = create(client, sequences=REJECT_SET)
    assert response.status_code == 422
    assert "duplicate_name" not in {e["rule"] for e in response.json()["errors"]}

def test_d6_name_errors_return_422(client):
    assert create(client, name="   ").json()["errors"][0]["rule"] == "name_empty"

def test_d7_store_full_returns_409(test_settings):
    client = TestClient(create_app(replace(test_settings, max_experiments=1)))
    create(client, name="A")
    response = create(client, name="B")
    assert response.status_code == 409 and response.json()["errors"][0]["rule"] == "store_full"

def test_r5_list_returns_summaries_newest_first(client):
    create(client, name="A"); create(client, name="B")
    items = client.get("/api/experiments").json()
    assert [i["id"] for i in items] == ["EXP-0002", "EXP-0001"]
    assert set(items[0]) == {"id", "name", "created_at", "sequence_count"}

def test_r6_detail_and_not_found(client):
    create(client)
    assert client.get("/api/experiments/EXP-0001").json()["sequences"] == ACCEPT_SET
    response = client.get("/api/experiments/EXP-0099")
    assert response.status_code == 404 and response.json()["errors"][0]["rule"] == "not_found"

def test_d4_validate_stores_nothing(client):
    response = client.post("/api/validate", json={"sequences": ACCEPT_SET})
    assert response.status_code == 200 and response.json()["valid"] is True
    assert client.get("/api/experiments").json() == []

def test_d4_validate_gives_analysis_for_partial_input(client):
    body = client.post("/api/validate", json={"sequences": ACCEPT_SET[:5]}).json()
    assert body["valid"] is False and body["prefix"] == "ACDEFGH"
    assert "sequence_count" in {e["rule"] for e in body["errors"]}

def test_d4_request_shape_errors_use_error_shape(client):
    response = client.post("/api/validate", json={"sequences": "ACDEF"})
    assert response.status_code == 422 and response.json()["errors"][0]["rule"] == "request_shape"

def test_d7_many_short_sequences_are_rejected_by_count(client):
    response = create(client, sequences=["A"] * 1000)
    assert response.status_code == 422
    assert "sequence_count" in {e["rule"] for e in response.json()["errors"]}

def test_d6_name_is_stored_as_text(client):
    assert create(client, name="<b>x</b>").json()["name"] == "<b>x</b>"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_api.py -v`
Expected: FAIL (404 for `/api/experiments`).

- [ ] **Step 3: Implement the routes, models, `error_response`, and the exception handler**

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest -v`
Expected: all PASS.

- [ ] **Step 5: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: Each route calls `error_response`; no status code or rule ID written twice as a string (use `Rule`). Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 6: Commit**

```bash
git add backend/app backend/tests/test_api.py
git commit -m "Add experiment and validation API with one error shape"
```

---

### Task 7: Body size limit, frontend serving, and startup (D1, D3, D7)

**Files:**
- Create: `backend/app/body_limit.py`, `backend/tests/test_app.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- Consumes: `error_response`, `Rule.BODY_TOO_LARGE` (Tasks 4, 6); `Settings` (Task 1).
- Produces:
  - `class BodySizeLimitMiddleware` (plain ASGI middleware): `__init__(self, app: ASGIApp, max_bytes: int)`. Returns 413 in the error shape when `Content-Length` is above the limit. When there is no `Content-Length`, it counts the received bytes and returns 413 when the count goes above the limit. Message: `f"Request body is larger than {max_bytes} bytes"`.
  - `create_app` adds the middleware with `MAX_REQUEST_BODY_BYTES`. When `settings.serve_frontend` is true, it mounts `StaticFiles(directory=settings.frontend_dist, html=True)` at `/`, after the API router. If that directory does not exist, `create_app` raises `RuntimeError` that names the path.

- [ ] **Step 1: Write the failing tests**

```python
LIMIT = 64 * 1024

def test_d7_body_over_limit_returns_413(test_settings):
    client = TestClient(create_app(test_settings))
    response = client.post("/api/validate", content=b"x" * (LIMIT + 1), headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert response.json()["errors"][0]["rule"] == "body_too_large"

def test_d7_chunked_body_over_limit_returns_413(test_settings):  # Review Focus 4
    client = TestClient(create_app(test_settings))
    chunks = (b"x" * 1024 for _ in range(LIMIT // 1024 + 1))
    response = client.post("/api/validate", content=chunks, headers={"content-type": "application/json"})
    assert response.status_code == 413

def test_d7_body_at_limit_passes_size_check(test_settings):
    client = TestClient(create_app(test_settings))
    response = client.post("/api/validate", content=b"x" * LIMIT, headers={"content-type": "application/json"})
    assert response.status_code == 422

def test_d1_serves_frontend_when_enabled(test_settings, tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<div id='root'></div>")
    client = TestClient(create_app(replace(test_settings, serve_frontend=True, frontend_dist=dist)))
    assert "id='root'" in client.get("/").text
    assert client.get("/api/health").json() == {"status": "ok"}

def test_d1_no_frontend_when_disabled(test_settings):
    assert TestClient(create_app(test_settings)).get("/").status_code == 404

def test_d1_missing_frontend_directory_stops_startup(test_settings, tmp_path):
    with pytest.raises(RuntimeError, match="missing-dist"):
        create_app(replace(test_settings, serve_frontend=True, frontend_dist=tmp_path / "missing-dist"))

def test_d3_bad_allowed_kinds_stops_startup(test_settings):
    with pytest.raises(AlphabetError):
        create_app(replace(test_settings, allowed_kinds=frozenset({"bogus"})))

def test_d3_app_starts_with_environment_settings():
    # In the Docker test stage this uses the image's real paths and environment.
    client = TestClient(create_app())
    assert client.get("/api/health").status_code == 200
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `.venv/bin/pytest tests/test_app.py -v`
Expected: FAIL on the 413 and frontend tests.

- [ ] **Step 3: Implement `BodySizeLimitMiddleware` and the `create_app` changes**

- [ ] **Step 4: Run the tests to verify they pass**

Run: `.venv/bin/pytest -v`
Expected: all PASS.

- [ ] **Step 5: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: `create_app` reads as a list of steps; the size limit comes from `config.py`. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 6: Commit**

```bash
git add backend/app backend/tests/test_app.py
git commit -m "Add body size limit and optional frontend serving"
```

---

### Task 8: Frontend project and pure modules (D4, D5, D9)

**Files:**
- Create: `frontend/` from the Vite `react-ts` template. Remove the demo content (`src/App.css`, `src/assets/`, the counter in `App.tsx`, the logos in `public/`).
- Create: `frontend/src/constants.ts`, `frontend/src/api.ts`, `frontend/src/parseInput.ts`, `frontend/src/errorDisplay.ts`, `frontend/src/segments.ts`, `frontend/src/latestOnly.ts`
- Create: tests next to each module: `*.test.ts`
- Modify: `frontend/vite.config.ts`, `frontend/package.json`

**Interfaces:**
- Produces (`api.ts`):

```ts
export interface RuleViolation { rule: string; message: string; sequence_numbers?: number[]; details?: Record<string, unknown> }
export interface SequenceAnalysis { number: number; sequence: string; middle_start: number; middle_length: number }
export interface Analysis { valid: boolean; prefix: string; postfix: string; sequences: SequenceAnalysis[]; errors: RuleViolation[] }
export interface ExperimentSummary { id: string; name: string; created_at: string; sequence_count: number }
export interface ExperimentDetail extends ExperimentSummary { sequences: string[]; analysis: Analysis }
export type ApiResult<T> = { ok: true; value: T } | { ok: false; status: number; errors: RuleViolation[] }
export function validateSequences(sequences: string[], signal?: AbortSignal): Promise<ApiResult<Analysis>>
export function createExperiment(name: string, sequences: string[]): Promise<ApiResult<ExperimentDetail>>
export function listExperiments(): Promise<ApiResult<ExperimentSummary[]>>
export function getExperiment(id: string): Promise<ApiResult<ExperimentDetail>>
```

  A network failure gives `{ ok: false, status: 0, errors: [{ rule: "network", message: "Cannot reach the server" }] }`. An aborted request rejects with the `AbortError`, so that `latestOnly` can ignore it.
- Produces (other modules):
  - `parseInput.ts`: `interface InputLine { text: string; lineNumber: number }`; `parseSequenceInput(text: string): InputLine[]`. Splits on `/\r\n|\r|\n/`; drops lines made only of Python `str.isspace()` characters (D5; not JavaScript `trim()`, which differs for U+001C–U+001F, U+0085 and U+FEFF); keeps the text unchanged (the backend normalises); line numbers from 1.
  - `errorDisplay.ts`: `formatViolations(violations: RuleViolation[], lines?: InputLine[]): string[]`. With `sequence_numbers` and `lines`: `"Line 4: <message>"` or `"Lines 1, 4: <message>"`. With `sequence_numbers` and no `lines`: `"Sequence 2: <message>"`. Without `sequence_numbers`: the message only.
  - `segments.ts`: `interface Segments { prefix: string; middle: string; postfix: string }`; `splitSequence(s: SequenceAnalysis): Segments | null`. `null` when `middle_length < 0` (overlap). At 0 (prefix and postfix meet), the middle is empty.
  - `latestOnly.ts`: `createLatestOnly(): { run<T>(task: (signal: AbortSignal) => Promise<T>): Promise<T | undefined> }`. A new call aborts the previous call's signal. A superseded call resolves to `undefined`, also when its task rejects. Errors from the latest call propagate.

- [ ] **Step 1: Create the project**

Run (from the repo root): `npm create vite@latest frontend -- --template react-ts`, then `cd frontend && npm install && npm install -D vitest`. Add `"test": "vitest run"` to `package.json` scripts. In `vite.config.ts`, set `server.proxy` so that `/api` goes to `http://localhost:8000`. Remove the demo content. Write `constants.ts` with the values from Global Constraints.

Run: `npm run build`
Expected: build succeeds.

- [ ] **Step 2: Write the failing tests**

```ts
// parseInput.test.ts
it('D5 splits on LF, CRLF and CR', () => {
  expect(parseSequenceInput('AAA\nBBB\r\nCCC\rDDD').map(l => l.text)).toEqual(['AAA', 'BBB', 'CCC', 'DDD'])
})
it('D5 drops blank lines and keeps text-box line numbers', () => {
  expect(parseSequenceInput('AAA\n\n  \nBBB\n')).toEqual([{ text: 'AAA', lineNumber: 1 }, { text: 'BBB', lineNumber: 4 }])
})
it('D5 leaves normalisation to the backend', () => {
  expect(parseSequenceInput(' aaa ')[0].text).toBe(' aaa ')
})

// errorDisplay.test.ts
const lines = [{ text: 'A', lineNumber: 1 }, { text: 'B', lineNumber: 4 }]
const middle = { rule: 'middle_length', message: 'Middle section is 11 amino acids; must be 2-9' }
it('D4 shows text-box line numbers', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [2] }], lines)).toEqual(['Line 4: Middle section is 11 amino acids; must be 2-9'])
})
it('D4 joins several lines', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [1, 2] }], lines)[0]).toMatch(/^Lines 1, 4: /)
})
it('D4 uses sequence numbers when there are no lines', () => {
  expect(formatViolations([{ ...middle, sequence_numbers: [2] }])[0]).toMatch(/^Sequence 2: /)
})
it('D4 shows set-level errors without a number', () => {
  expect(formatViolations([{ rule: 'prefix_too_short', message: 'Longest common prefix' }], lines)).toEqual(['Longest common prefix'])
})

// segments.test.ts
it('D9 splits a sequence into its three parts', () => {
  expect(splitSequence({ number: 1, sequence: 'ACDEFGHRSTVWKLMNPQ', middle_start: 7, middle_length: 5 }))
    .toEqual({ prefix: 'ACDEFGH', middle: 'RSTVW', postfix: 'KLMNPQ' })
})
it('C3 gives null when prefix and postfix overlap', () => {
  expect(splitSequence({ number: 1, sequence: 'ACDEF', middle_start: 5, middle_length: -5 })).toBeNull()
})

// latestOnly.test.ts
it('ignores a result that a later call superseded', async () => {  // Review Focus 5
  const latest = createLatestOnly()
  let resolveFirst!: (value: string) => void
  const first = latest.run(() => new Promise<string>(resolve => { resolveFirst = resolve }))
  const second = latest.run(async () => 'second')
  resolveFirst('first')
  expect(await first).toBeUndefined()
  expect(await second).toBe('second')
})
it('aborts the signal of a superseded call', async () => {
  const latest = createLatestOnly()
  let firstSignal!: AbortSignal
  const first = latest.run(signal => { firstSignal = signal; return new Promise(() => {}) })
  void latest.run(async () => 'second')
  expect(firstSignal.aborted).toBe(true)
  void first
})

// api.test.ts
it('D6 returns the error list for a 409', async () => {
  const errors = [{ rule: 'duplicate_name', message: 'm' }]
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ errors }), { status: 409 })))
  expect(await createExperiment('n', [])).toEqual({ ok: false, status: 409, errors })
})
it('gives status 0 when the server cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
  const result = await listExperiments()
  expect(result.ok === false && result.status).toBe(0)
})
```

- [ ] **Step 3: Run the tests to verify they fail**

Run: `npm test`
Expected: FAIL with missing module errors.

- [ ] **Step 4: Implement the five modules**

- [ ] **Step 5: Run the tests and the build to verify they pass**

Run: `npm test && npm run build`
Expected: all tests PASS; build succeeds.

- [ ] **Step 6: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: Types live only in `api.ts`; times come only from `constants.ts`; no backend rule copied (D4). Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 7: Commit**

```bash
git add frontend
git commit -m "Add frontend project with API client and input helpers"
```

---

### Task 9: Create form and sequence preview (D4, D5, D6, D9)

**Files:**
- Create: `frontend/src/SequencePreview.tsx`, `frontend/src/CreateForm.tsx`, `frontend/src/styles.css`
- Modify: `frontend/src/App.tsx` (show `CreateForm` only, for now), `frontend/src/main.tsx` (import `styles.css`)

**Interfaces:**
- Consumes: everything from Task 8.
- Produces:
  - `SequencePreview(props: { analysis: Analysis; lineNumbers?: number[] })`. One row for each sequence. Label: the line number when `lineNumbers` is given, else the sequence number. Uses `splitSequence`; a `null` result shows the plain sequence with the text "prefix and postfix overlap". The three parts differ by more than colour: prefix and postfix have a solid border, the middle has none, and each part has a `title` (`"prefix"`, `"middle"`, `"postfix"`). A legend above the rows names the three parts.
  - `CreateForm(props: { onCreated: (experiment: ExperimentDetail) => void; onDuplicate: (existingId: string) => void })`.

`CreateForm` behaviour:
- Inputs: name (text, no `maxLength`: the name limit is a backend rule, D4) and sequences (text area, one per line). Both have labels.
- Shows `"<n> of 20 sequences"` from `parseSequenceInput`.
- `PREVIEW_DEBOUNCE_MS` after the last change to the sequences, calls `validateSequences` through one `createLatestOnly()` instance, and shows `SequencePreview` with the line numbers and `formatViolations` with the lines. No call when there are no lines.
- Create button: enabled only when the name is not blank, there are exactly 20 lines, and no create request is in progress. While a request is in progress, the button stays disabled, so a double click sends one request.
- On 201: clear both inputs and the preview, then call `onCreated`.
- On 409 with `duplicate_name`: show the message and call `onDuplicate(details.existing.id)`.
- On other errors: show `formatViolations(errors, lines)` in an element with `role="alert"`.

- [ ] **Step 1: Implement `SequencePreview.tsx`, `CreateForm.tsx`, and `styles.css`**

Plain CSS, two columns as in design section 8. Use a monospace font for sequences.

- [ ] **Step 2: Check types, build, and tests**

Run: `npm run build && npm test`
Expected: build succeeds; all tests PASS.

- [ ] **Step 3: Check in the browser**

Run, in two terminals: `cd backend && .venv/bin/uvicorn app.main:create_app --factory --port 8000` and `cd frontend && npm run dev`. Open the URL that Vite prints.

Expected:
- Paste 20 lines generated by `python -c "import sys; sys.path.insert(0, 'backend'); from tests.sequence_sets import ACCEPT_SET; print('\n'.join(ACCEPT_SET))"` (run from the repo root). The count shows "20 of 20 sequences". The preview marks the parts with no errors.
- Add a blank line in the middle and a `1` to the fifth sequence. The error says the line number that the text box shows.
- Create succeeds and the inputs clear. Create again with the same name in lowercase: the duplicate message names `EXP-0001`.
- A double click on Create sends one request (check the browser's network panel).
- Paste a name of 101 characters: the input keeps all of it, and Create shows the `name_too_long` error.

- [ ] **Step 4: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: `CreateForm` uses `formatViolations` and `splitSequence`, not its own copies; no inline magic numbers. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 5: Commit**

```bash
git add frontend/src
git commit -m "Add create form with live preview"
```

---

### Task 10: Experiment list, detail view, and page layout (D6, D8, D9)

**Files:**
- Create: `frontend/src/ExperimentList.tsx`, `frontend/src/ExperimentDetail.tsx`
- Modify: `frontend/src/App.tsx`, `frontend/src/styles.css`

**Interfaces:**
- Consumes: Tasks 8 and 9.
- Produces:
  - `ExperimentList(props: { refreshToken: number; selectedId: string | null; onSelect: (id: string) => void })`. Columns: ID, name, local creation time (`toLocaleString`), sequence count. Refresh button. When the list is empty: "No experiments yet. Use the form to create the first one."
  - `ExperimentDetail(props: { id: string; reloadToken: number })`: fetches with `getExperiment` when `id` or `reloadToken` changes; shows the ID, the name, and `SequencePreview` with no line numbers.
  - `App`: holds `selectedId` and `refreshToken`. `onCreated` increments `refreshToken` and selects the new ID. `onDuplicate` selects the existing ID, so the user sees the experiment the name matches.

List refresh (D8): fetch on mount, when `refreshToken` changes, on the window `focus` event, on the Refresh button, and every `LIST_POLL_INTERVAL_MS` while `document.visibilityState === "visible"`. Remove the interval and the listener on unmount. A failed refresh keeps the last list and shows a short message.

- [ ] **Step 1: Implement the two components and the final `App.tsx`**

- [ ] **Step 2: Check types, build, and tests**

Run: `npm run build && npm test`
Expected: build succeeds; all tests PASS.

- [ ] **Step 3: Check in the browser**

Run the backend and the dev server as in Task 9. Open the app in two windows.

Expected:
- The empty-list message shows before the first create.
- Create in window 1. Window 2 shows the new experiment within 5 seconds.
- Click a row: the detail view shows 20 sequences with the parts marked.
- A duplicate name selects the existing experiment in the list.
- A name `<b>x</b>` shows as those characters, not as bold text.

- [ ] **Step 4: Refactor**

Look for duplicated logic, values that belong in `config.py` or `constants.ts`, and names that do not say what they hold. For this task: Shared fetch-and-refresh code is in one place; the interval and the listener are removed on unmount. Run the same tests again: all must still pass. Change no behaviour in this step.

- [ ] **Step 5: Commit**

```bash
git add frontend/src
git commit -m "Add experiment list with refresh and detail view"
```

---

### Task 11: Dockerfile with test stage (R7, D1, D2, D11)

**Files:**
- Create: `Dockerfile`, `.dockerignore`

**Interfaces:**
- Consumes: all earlier tasks. Image layout mirrors the repo (`/app/backend`, `/app/data`, `/app/frontend/dist`), so that the default paths in `Settings` and `REPO_ROOT` in the tests work without change.

- [ ] **Step 1: Write `.dockerignore`**

Entries: `.git`, `*.pdf`, `**/node_modules`, `**/dist`, `**/.venv`, `**/__pycache__`, `**/.pytest_cache`, `docs`.

- [ ] **Step 2: Write `Dockerfile`**

Stages in this order: `frontend-build` (from `node:26.14.0-slim`), `frontend-test` (from `frontend-build`), `runtime` (from `python:3.15.2-slim`), `test` (from `runtime`), `final` (from `runtime`). The last stage is the default, so `final` must be last.

```dockerfile
FROM node:26.14.0-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM frontend-build AS frontend-test
RUN npm test && touch /tmp/frontend-tests-passed

FROM python:3.15.2-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SERVE_FRONTEND=true
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/app backend/app
COPY data data
COPY --from=frontend-build /app/frontend/dist frontend/dist
RUN useradd --create-home appuser
USER appuser
WORKDIR /app/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
# One worker: the store is in memory, and each worker process would hold its own copy of it (D2).
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

FROM runtime AS test
USER root
# This copy makes "--target test" run the frontend tests too.
COPY --from=frontend-test /tmp/frontend-tests-passed /tmp/
COPY backend/requirements-dev.txt backend/pytest.ini /app/backend/
RUN pip install --no-cache-dir -r /app/backend/requirements-dev.txt
COPY backend/tests /app/backend/tests
USER appuser
RUN pytest -q -p no:cacheprovider

FROM runtime AS final
```

- [ ] **Step 3: Run the tests in Docker**

Run: `docker build --target test .`
Expected: the build succeeds. The output shows the Vitest summary and the pytest summary with 0 failures.

- [ ] **Step 4: Check that a failing test fails the build**

Temporarily change one assertion in `backend/tests/test_health.py` to `"bad"`. Run `docker build --target test .`.
Expected: the build fails at the `pytest` step. Undo the change.

- [ ] **Step 5: Build and run the image**

Run: `docker build -t nuclera-exercise . && docker run --rm -d -p 8000:8000 --name nuclera-check nuclera-exercise`
Then: `curl -s localhost:8000/api/health` and `curl -s localhost:8000/ | grep -c 'id="root"'`. After 35 seconds: `docker inspect --format '{{.State.Health.Status}}' nuclera-check`. Then `docker stop nuclera-check`.
Expected: `{"status":"ok"}`, `1`, `healthy`.

- [ ] **Step 6: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "Add Dockerfile with frontend, test, and runtime stages"
```

---

### Task 12: README and process log (R8)

**Files:**
- Modify: `README.md`, `docs/process.md`

- [ ] **Step 1: Write `README.md`**

Sections, in the order of design section 11:

1. What the app does (2 lines).
2. Build, run, and test: the three commands from design section 9, each with one line that explains it. Then: open `http://localhost:8000`. Then the settings that a reader can change (`ALLOWED_KINDS`), with an example `docker run -e`.
3. How to use the app (4–5 lines).
4. Assumptions: link to `docs/specs/requirements.md`. One line each for D3 (with the "single amino acid" counterpoint and how to change the alphabet), D5, D6, and D12 (the description field as a possible extension).
5. Limits: D2 (in memory, one process, data lost on restart) and the D7 table.
6. Moving to the cloud: the D1 split (frontend on a CDN, backend as a service, no code change), the D2 database with a unique name index in place of the lock, and D8 push with a shared message channel. State that one image was chosen to meet the "a Dockerfile" requirement.
7. Questions for Nuclera: link to `docs/specs/requirements.md` section 4.
8. AI tools used: a summary of `docs/process.md`, with a link.
9. Manual user-interface checklist: the expected results from Task 9 step 3 and Task 10 step 3, as a checklist.

- [ ] **Step 2: Add the build row to the AI tool log in `docs/process.md`**

- [ ] **Step 3: Follow the README from a clean clone**

Run: `git clone <repo path> /tmp/readme-check && cd /tmp/readme-check`, then each command in README section 2.
Expected: each command works as the README says. Remove `/tmp/readme-check`.

- [ ] **Step 4: Commit**

```bash
git add README.md docs/process.md
git commit -m "Write README and update the AI tool log"
```
