# Requirements and design decisions

This file is the source of the requirements for this project. It states the
exercise requirements in summary, then the decisions made where the brief is
silent or ambiguous. The README assumptions section links here.

Decisions were made on 2026-12-02 in a spec review before design.

## 1. Requirements (from the exercise brief, summarised)

| ID | Requirement |
| --- | --- |
| R1 | A web application with a frontend and a backend. |
| R2 | Frontend in TypeScript or JavaScript. Backend in Java or Python. |
| R3 | A user can create an experiment: a name and 20 amino acid sequences. |
| R4 | The application rejects an experiment whose sequences fail the design criteria (section 2). |
| R5 | A user can view the list of created experiments. |
| R6 | The backend stores experiments, so all users see the same list. |
| R7 | A Dockerfile builds and runs the application. All dependencies are in the Dockerfile. |
| R8 | The README contains the Docker command to build and run, the assumptions and limitations, and the AI tools used. |

Not required: user accounts and access control, persistence across restarts,
cloud deployment.

## 2. Design criteria

A sequence is a string of one-letter amino acid codes (decision D3). For one
experiment, all 20 sequences must have:

| ID | Criterion |
| --- | --- |
| C1 | A common prefix of at least 5 amino acids. |
| C2 | A common postfix of at least 5 amino acids. |
| C3 | Between the longest common prefix and the longest common postfix, more than 1 and fewer than 10 amino acids (2–9 inclusive). |

Interpretation:

- C3 applies to each sequence. One sequence out of range rejects the experiment.
- Middle length = sequence length − longest common prefix − longest common
  postfix. If the prefix and postfix meet, the result is 0; if they overlap,
  it is less than 0. In both cases C3 rejects the experiment.

## 3. Decisions

### D1. Packaging: one image, split later with no code change

- **Decision:** one multi-stage Dockerfile. Stage 1 builds the frontend. Stage 2
  is the backend image, and the backend serves the built frontend.
- **Reason:** R7 asks for one Dockerfile and one Docker command. This option
  was chosen to meet that requirement.
- **Design rules that keep a later split easy:**
  - The frontend calls the API on a relative path (`/api/...`).
  - Static file serving in the backend is separate configuration that can be
    turned off.
  - The frontend build output is a self-contained static bundle.
- **Production design (README):** the frontend bundle on a CDN, the backend as
  a separate container service. No code change is necessary.
- **Rejected:** one image with two processes (supervisor plus nginx): coupling
  of a single image plus process management. Separate images with
  docker-compose: does not meet R7 as written.
- **Not confirmed with Nuclera.** The choice has little effect on behaviour, so
  it was made without asking first. Section 4 lists it for discussion.

Comparison on merits, without the one-Dockerfile requirement:

| Factor | One image, backend serves frontend (chosen) | One image, two processes | Separate frontend and backend |
| --- | --- | --- | --- |
| Local run and review | Best: 1 command, 1 port | Good: 1 command | Good: `docker compose up` |
| CORS | Not needed (same origin) | Not needed (nginx proxies) | Needed, or a proxy |
| Independent scaling | No | No | Yes |
| Independent deploys | No: a UI change rebuilds the backend image | No | Yes |
| Static asset delivery | App server | nginx | CDN or nginx |
| Failure isolation | One process | Weak: the supervisor hides a crash of one process | Yes |
| One process for each container | Yes | No | Yes |
| Complexity at this scale | Lowest | Highest | Medium |

At the scale of this exercise, the chosen option is best. For a production
cloud system, the separate option is best, and the design rules above make the
change a deployment change only.

### D2. Storage: in-memory, one process

- **Decision:** in-memory store behind a repository interface. Exactly 1 worker
  process, set in the Dockerfile with a comment that gives the reason. Two
  requests that write to the store at the same time cannot corrupt it.
- **Reason:** with more than one worker process, each process has its own
  store, and users see different lists (breaks R6).
- **README limitation:** single process; data is lost on restart; to scale
  horizontally, replace the repository with a shared database.
- **Rejected:** SQLite (more than the brief asks for); worker count left to
  framework defaults (R6 can fail with no error).

### D3. Alphabet: data file of IUPAC codes

- **Decision:** the allowed codes come from
  [`data/amino-acids.csv`](../../data/amino-acids.csv): all 26 IUPAC codes
  from the table that the brief refers to
  ([reference](../reference/iupac-amino-acid-codes.md)).
  - Default allowed set: all 26 codes.
  - Optional setting `ALLOWED_KINDS` filters by the `kind` column (for example
    `standard` for the 20 standard amino acids).
  - The server loads the file at startup and does not start if: a code is not
    exactly one uppercase letter, a code occurs twice, or the file has no rows.
  - Any character not in the allowed set rejects the experiment.
  - The Dockerfile copies the CSV into the image. A test confirms that the
    image starts with the file present.
- **How to change the alphabet (README):** to add or remove a code, edit the
  CSV. To restrict by kind, set `ALLOWED_KINDS`. No code change is necessary.
- **Reason:** the brief defines a sequence by reference to the table. The
  table lists A–Z.
- **Counterpoint (README):** the brief says each letter is the code of "a
  single amino acid". `B`, `J`, `X`, `Z` are ambiguity codes, so a stricter
  reading excludes them. `ALLOWED_KINDS` makes that one setting.
- **Rejected:** 20 standard codes as a constant; parsing the Markdown reference
  at runtime (a documentation edit could break validation).

### D4. Validation location and error reporting

- **Decision:** the backend is the only place where the design criteria are
  checked.
  - A rejected experiment gets HTTP 422 with a list of all errors, not only the
    first.
  - Each error has a rule ID, a message, and the related data (for example the
    sequence indexes, the common prefix, the middle length). An invalid
    character error gives the sequence index, the character, and its position.
  - Position lists in an error (invalid characters, whitespace) hold the first
    20 positions and the total count. Reason: one 64 KB request can hold about
    64,000 bad characters, and the response must stay small (D7).
  - The frontend checks only the input format (for example 20 non-empty lines)
    and shows backend errors next to the input.
  - `POST /api/validate` returns the analysis (prefix, postfix, middle for each
    sequence, errors) without storing it. The frontend uses it for a live
    preview.
- **Reason:** the API can be called without the frontend; a rule copy in the
  frontend drifts from the backend.
- **Note:** C1 and C2 are properties of the 20 sequences together. An error for
  C1 or C2 names the common prefix or postfix, not one "wrong" sequence.

### D5. Input normalisation

- **Decision:**
  - The backend removes leading and trailing whitespace from each sequence and
    converts it to uppercase, before the alphabet check and before `/validate`.
  - Whitespace inside a sequence rejects it with a clear error.
  - The frontend drops blank lines. It uses the same whitespace definition as
    the backend (below), not JavaScript `trim()`.
  - The normalised form is stored and shown.
- **Rule:** change the input only when the change cannot change its meaning.
  Reject the input when its meaning is unclear.
- **Whitespace:** one definition everywhere: Python `str.isspace()`. This
  includes space, tab, `\n`, `\r`, `\v`, `\f`, U+0085, U+2028, U+2029, and
  Unicode spaces such as U+00A0 (non-breaking space).
- **Line endings:** the frontend splits the text box on `\r\n`, `\r`, or `\n`
  (Windows, classic Mac OS, Linux and macOS). A line with only whitespace is
  blank. The API does not split lines: each sequence is one JSON string.

| Input | Action | Reason |
| --- | --- | --- |
| Whitespace before or after a sequence, including line endings | Remove | Not visible, no meaning, comes from copy and paste. Rejecting it would reject a correct paste from Windows. |
| Lowercase letters | Convert to uppercase, ASCII `a`–`z` only | The codes have one meaning in either case. Full Unicode uppercase can change meaning: `ß` becomes `SS`, two valid codes. Other characters stay as they are and the alphabet check rejects them. |
| Blank lines | Drop (frontend) | Not a sequence. |
| Whitespace inside a sequence, including line endings | Reject | Grouping or two sequences: unclear. Removing it would join two sequences on one line without an error. |
| Characters that look empty but are not whitespace (zero-width space U+200B, byte order mark U+FEFF) | Reject | Not in the alphabet. The error shows the code point, because the user cannot see the character. |
| Line numbers or labels, FASTA headers (`>name`) | Reject | Another file format; not supported. |
| `*` (stop), `-` (gap) | Reject | Not in the alphabet (D3). |
| Full-width letters (`ＭＫＴ`) | Reject | Rare. Converting them needs Unicode normalisation, one more concept to explain. |

### D6. Experiment name and ID

- **Decision:**
  - Name: leading and trailing whitespace removed, not empty, at most 100
    characters, stored and shown as entered.
  - A name that contains only invisible characters (Unicode categories Cc and
    Cf, for example zero-width space U+200B) is empty. Reason: the list would
    show an entry with no visible name.
  - Names are unique by case-insensitive comparison. A duplicate gets HTTP 409.
    The error gives the existing experiment's ID, stored name, and creation
    time, and states the comparison rule.
  - Each experiment gets a sequential ID shown as `EXP-0007`, and a creation
    time. The list shows both.
  - The ID lookup ignores case: `exp-0007` finds `EXP-0007`. Reason: people
    type the ID that they read or hear.
  - The frontend renders names as text, never as HTML.
- **Reason:** the list is shared. Each entry must be identifiable, and people
  need an ID they can say and type when names are similar.

### D7. Size limits

All limits are named constants and are listed in the README.

| Limit | Value | Reason |
| --- | --- | --- |
| Sequence length | 2,000 amino acids | The criteria do not limit prefix or postfix length. |
| Request body | 64 KB, checked before parsing | 20 × 2,000 letters is 40 KB, plus the name and JSON overhead. |
| Name length | 100 characters | D6. |
| Positions in one error | 20, plus the total count | D4. One error must not list thousands of positions. |
| Sequences analysed in one request | 40 (2 × 20) | Above this, the response gives only the count error. Each sequence can give its own errors, so without this limit a 64 KB request of short sequences gives a response of several MB. |
| Request time in the frontend | 10 seconds | A request with no answer shows an error, and the list polls continue. |
| Experiment count | 1,000 | The in-memory store (D2) must not grow without limit. When full, a create gets HTTP 409 with a clear message: the request conflicts with the state of the store. (507 is a WebDAV storage code, so it is not used.) |

The list endpoint returns summaries (ID, name, creation time, sequence count).
`GET /api/experiments/{id}` returns the sequences.

### D8. List freshness across users

- **Decision:** the frontend fetches the list on page load, after its own
  create, and when the window gets focus. It polls every 5 seconds while the
  tab is visible.
- **Reason:** a second user sees a new experiment within 5 seconds, with no
  extra infrastructure. This works after the D1 split and with a shared
  database.
- **README:** push (Server-Sent Events) is the next step; with several backend
  instances it needs a shared message channel.

### D9. List display

- **Decision:**
  - The list shows newest first.
  - A detail view shows the 20 sequences, colour-coded as prefix, middle, and
    postfix. It uses the same rendering as the `/validate` preview.
  - An empty list shows "No experiments yet" and a pointer to the create form.
- **Reason:** users must be able to check what was stored.

### D10. Stack

- **Decision:** backend in Python with FastAPI. Frontend in TypeScript with
  React, built with Vite, with no other runtime libraries. Dependencies are
  pinned with pip (`requirements.txt`) and npm (`package-lock.json`).
- **Reason:** the smallest readable setup for each part.
  - FastAPI checks request shapes from type declarations and publishes the
    OpenAPI contract with no extra work.
  - One FastAPI process runs one event loop. The store still uses an explicit
    lock, so that its safety is visible in the code (D2;
    [design](design.md) section 6).
  - React is the most common frontend library, and it escapes text by default
    (D6).
- **Rejected:**
  - Flask: needs 2–3 extra libraries for request checks and OpenAPI.
  - Spring Boot: about 3× more code and configuration.
  - Plain TypeScript: about 2× more frontend code, and safe rendering depends
    on discipline.
  - Svelte: less common with reviewers.
  - uv: faster than pip, but one more tool to explain.

### D11. Tests

- **Decision:** a `test` stage in the Dockerfile.
  `docker build --target test .` runs all backend and frontend tests with
  nothing else installed. The test stage has no browser. The README has a
  checklist for the user interface. A person can follow it by hand, or
  `npm run ui-checks` in `frontend` runs the same checks in headless Chrome
  on the host (playwright-core, with the Chrome that is installed). A unit test
  keeps the numbers and titles of the script and the README checklist the same.
- **Reason:** the backend API tests and the frontend unit tests cover the
  logic. A browser test tool adds about 400 MB and a slower test run.

### D12. No description field

- **Decision:** an experiment has only a name and 20 sequences. The README
  lists an optional description field as a possible extension.
- **Reason:** the brief says an experiment "consists of" a name and 20
  sequences. An extra field risks being read as scope creep.

## 4. Questions for Nuclera

Only Nuclera can answer these. Each answer can change a decision. Until then,
the decision stands and the README records it as an assumption.

| Question | Decision it affects | Effect of a "yes" |
| --- | --- | --- |
| Is docker-compose with separate frontend and backend images acceptable? | D1 | Use separate images now. |
| Do real designs use ambiguity codes (`B`, `J`, `X`, `Z`)? | D3 | No effect on the default (all 26 allowed). A "no" supports `ALLOWED_KINDS=standard,non_standard`. |
| Do users paste sequences that are line-wrapped or in groups with spaces? | D5 | Remove internal whitespace instead of rejecting it. |
| Are experiments often re-runs with the same name? | D6 | Allow duplicate names; the ID identifies each entry. |
| Are real sequences longer than 2,000 amino acids? | D7 | Increase the length limit and the request body limit. |
| Do users expect other users' new experiments to appear at once? | D8 | Push updates with Server-Sent Events. |
