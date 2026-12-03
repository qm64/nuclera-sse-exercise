# Design: protein screening experiments app

This file describes how the application is built. The requirements and every
design decision (R1–R8, C1–C3, D1–D12) are in
[requirements.md](requirements.md); this file refers to them by ID and does not
repeat them.

## 1. Intent

The application is the solution to a technical exercise for a Senior Software
Engineer (Cloud) role. A Nuclera reviewer reads the code, runs it with one
Docker command, and discusses it with the author.

The reviewer must see two things:

1. The design and the code fit the brief well, with its constraints and
   relaxations.
2. The author directed the work efficiently and accurately.

## 2. Goals, non-goals, anti-goals

**Goals**

- Meet R1–R8 and C1–C3, with decisions D1–D12.
- Every part uses the smallest reasonable setup that a reader with little
  technical knowledge can follow. Where a step has a choice, the README
  explains it in plain steps.
- Easy to move to the cloud. The partition shows in the code structure (the
  repository interface, the relative API path, the health endpoint), not in
  deployment files.

**Non-goals** (relaxed by the brief): user accounts, access control,
persistence across restarts, cloud deployment.

**Anti-goals** (a failure even if the app works):

- Cloud infrastructure that the brief does not ask for (Terraform, Kubernetes,
  a managed database).
- Libraries or tools that a reader must learn and that do not remove more
  complexity than they add.
- Copies of the brief's text or example sequences in the repository (the brief
  is confidential; see [process.md](../process.md)).

**Rule for added complexity:** if a choice adds complexity to make the app
easier to review or to move to the cloud, the author decides, from stated pros
and cons.

## 3. Qualities for the reviewer

| Quality | How it shows |
| --- | --- |
| Traceability | Test names contain the requirement, criterion, or decision ID (for example `test_c1_prefix_of_4_is_rejected`). The README sections refer to the same IDs. |
| Fit to the brief | Acceptance tests reproduce the brief's two example cases (accept: prefix 7, postfix 6, middle 5–9; reject: prefix 4, middle up to 11) with sequences written for this repository, not copied from the brief. |
| Visible direction | Small commits, each for one step. [process.md](../process.md) logs the method and the AI tools used. |
| Honest limits | The README lists the limits (D2, D7) and the questions for Nuclera. |
| API contract | FastAPI publishes the OpenAPI description at `/api/docs`. |
| One-command check | `docker build --target test .` runs all tests (D11). |

## 4. Approaches

The stack options and the reasons for the choice are in D10. Summary: Python
with FastAPI, and React with TypeScript built by Vite. The other options were
Flask, Spring Boot, plain TypeScript, and Svelte.

## 5. Repository layout

```
backend/
  app/            Python package (section 6)
  tests/
  requirements.txt
frontend/
  src/            React components (section 8)
  package.json
data/
  amino-acids.csv (D3)
docs/
Dockerfile        stages: frontend build, test, runtime (section 9)
README.md
```

## 6. Backend modules

Each module has one job. Only `api.py` knows HTTP.

| Module | Job |
| --- | --- |
| `config.py` | All limits as named constants (D6, D7). Settings from the environment: `ALLOWED_KINDS` (D3), `SERVE_FRONTEND` (D1), the CSV path. |
| `alphabet.py` | Load and check the CSV at startup (D3). Return the allowed set of codes. |
| `normalise.py` | Normalise one sequence and one name (D5, D6). |
| `validation.py` | Pure functions: normalised sequences and the alphabet in, an `Analysis` out (section 7). No web code. |
| `repository.py` | `ExperimentRepository` interface and `InMemoryExperimentRepository` (D2). Assigns IDs and creation times. Enforces unique names and the count limit. This is the cloud boundary: a database version replaces one class. |
| `api.py` | Routes, request and response models, and the conversion of errors to the error shape (section 7.3). |
| `body_limit.py` | Middleware that rejects a request body over the limit with 413 (D7). It counts the bytes as they arrive, so a chunked body without a `Content-Length` is also stopped. |
| `main.py` | Build the app: body-size middleware (D7), routes, an error handler for request-shape errors, and frontend file serving when `SERVE_FRONTEND` is on (D1). `index.html` is sent with `Cache-Control: no-cache`, so that the browser gets a new release; the files in `assets/` have a content hash in their names and are sent as `immutable`. |

The server runs as 1 Uvicorn worker on port 8000 (D2).

When two requests create experiments at the same time, they must not get a
duplicate name or a duplicate ID. The name
check, the ID from the counter, and the insert are therefore one repository
method, `add_if_name_unique`, and an explicit lock holds them together:

- The lock makes the safety visible in the code (`with self._lock:`). It
  protects against threads, for example a thread-pool route or more threads
  in one worker. It does not protect an `await`: an async version needs
  `asyncio.Lock`, because a `threading.Lock` held across an `await` blocks
  the event loop.
- All routes are `async def`, so all route code runs on one event loop.
- A database version of the repository replaces the lock with a unique index
  on the name; the database then makes the guarantee.
- Rejected: `async def` alone with no lock. It is safe today only while every
  route stays `async def` and no route uses a thread pool. The explicit lock
  keeps the rule if a route moves to a thread pool or a later change adds
  threads, and it states the rule in the code.

FastAPI's default documentation paths (`/docs`, `/openapi.json`) are moved
under `/api`, so that they do not clash with the frontend files at `/`.

## 7. Validation and API

### 7.1 Order of checks

For each request with sequences:

1. Normalise each sequence (D5).
2. Check the count: exactly 20 sequences.
3. Check each sequence:
   - It is not empty.
   - It contains no whitespace inside it.
   - Each of its characters is a code in the allowed alphabet (D3). A
     sequence does not need to use all the codes.
   - Its length is at most the limit (D7).
4. Compute the longest common prefix and postfix of all sequences, and the
   middle length of each sequence.
5. Check C1, C2, and C3.

All failures are reported, not only the first (D4). Steps 4 and 5 run even
when step 2 or 3 fails, if at least 2 non-empty sequences are present, so that
the live preview shows useful data while the user types. Empty sequences are
left out of steps 4 and 5, because one empty sequence makes the common prefix
and postfix 0 long for all. Sequences with other step 3 errors stay in: they
are still strings that can be compared.

If the prefix and postfix meet in a sequence, its middle length is 0. If they
overlap, it is less than 0. C3 rejects both. The preview marks the prefix and
postfix for 0, with an empty middle; it cannot mark them for less than 0.

When a request has more than `MAX_ANALYSED_SEQUENCES` (40) sequences, step 2
gives the count error and steps 3 to 5 do not run (D7).

`POST /api/experiments` checks in this order, and stops at the first group
that fails:

1. Request size and shape: 413 or 422. Text that contains an unpaired
   surrogate (for example JSON `"\ud800"`) is a request-shape error: it cannot
   be encoded as UTF-8, so storing it would make later responses fail.
2. Name rules and steps 1–5: 422, with all errors from this group.
3. Store state (duplicate name, store full): 409.

Reason: the user fixes the content first. The store state can change before
the next attempt, so a 409 is useful only for an otherwise valid experiment.

### 7.2 Endpoints

| Call | Success | Errors |
| --- | --- | --- |
| `POST /api/validate` `{sequences}` | 200, `Analysis`. Nothing is stored. `valid` is true or false. | 413 body too large; 422 request shape wrong |
| `POST /api/experiments` `{name, sequences}` | 201, experiment detail | 422 criteria or name errors; 409 duplicate name or store full (D6, D7); 413 body too large |
| `GET /api/experiments` | 200, list of summaries, newest first (D9) | — |
| `GET /api/experiments/{id}` | 200, experiment detail | 404 |
| Unknown path or wrong method under `/api` | — | 404 `not_found`; 405 `method_not_allowed` |
| `GET /api/health` | 200 `{status: "ok"}` | — |
| `GET /api/docs` | OpenAPI page | — |

Shapes:

- **Summary:** `id`, `name`, `created_at` (UTC, ISO 8601), `sequence_count`.
- **Detail:** summary fields, plus `sequences` (normalised) and `analysis`.
- **Analysis:** `valid`, `prefix`, `postfix`, and for each sequence: its
  number, the sequence, and the start and length of its middle. `errors`.

The analysis is computed once at create and stored with the experiment,
because the stored sequences do not change.

IDs: a counter in the repository, shown as `EXP-` plus 4 digits
(`EXP-0007`) (D6).

### 7.3 Error shape

All error responses under `/api` (404, 405, 409, 413, 422, and request-shape
errors from FastAPI) use one shape, so the frontend has one way to show errors:

```json
{
  "errors": [
    {
      "rule": "middle_length",
      "message": "Middle section is 11 amino acids; must be 2-9",
      "sequence_numbers": [3],
      "details": { "min": 2, "max": 9, "actual": 11 }
    }
  ]
}
```

- `rule`: a fixed ID, for example `sequence_count`, `empty_sequence`,
  `inner_whitespace`, `invalid_character`, `sequence_too_long`,
  `prefix_too_short`, `postfix_too_short`, `middle_length`, `name_empty`,
  `name_too_long`, `duplicate_name`, `store_full`, `body_too_large`,
  `request_shape`, `not_found`, `method_not_allowed`.
- `sequence_numbers`: positions in the request's `sequences` list, counted
  from 1. Absent for rules that apply to the whole set (C1, C2) or to the
  name. The frontend converts them to text-box line numbers (section 8).
- `details`: rule-specific data. Examples: the character, its code point, and
  its position (`invalid_character`); the whitespace positions
  (`inner_whitespace`); the existing experiment (`duplicate_name`, D6); the
  common prefix (`prefix_too_short`). A position list holds the first
  `MAX_REPORTED_POSITIONS` (20) entries, with `count` for the total (D4).
- One error for each failing sequence, so that `details` is correct for that
  sequence.
- `message`: describes the problem. It does not contain the sequence number:
  the location is in `sequence_numbers`, and the frontend adds the line number
  ("Line 4: …"). Invisible characters show as code points (D5).
  `middle_length` has two messages: "Middle section is n amino acids; must be
  2-9" when there is a middle, and "There is no middle section between the
  common prefix and postfix; …" for 0 or less, where a count of amino acids
  would not be a useful text.

## 8. Frontend

One page. No router, no state library, no CSS framework.

| File | Job |
| --- | --- |
| `api.ts` | All API calls and the data types. Uses the browser's `fetch` and the relative path `/api` (D1). |
| `constants.ts` | Frontend timing constants: preview delay 300 ms, list refresh 5 seconds. |
| `errorDisplay.ts` | Convert `sequence_numbers` in an error to text-box line numbers ("Line 4: …"), section 7.3. |
| `segments.ts` | Split one analysed sequence into prefix, middle, and postfix for `SequencePreview`. |
| `latestOnly.ts` | Keep only the newest preview response, so that a slow, older response cannot replace a newer one. |
| `parseInput.ts` | Split the text box into lines and drop blank lines, with the Python `str.isspace()` whitespace set (D5). Keep the text-box line number of each sequence, so that errors say "line 5", which is what the user sees, even when blank lines were dropped. |
| `CreateForm.tsx` | Name and sequences input, with a line-number gutter beside the sequences box that numbers every line, blank lines too, so that the user can find the line an error names. Count ("18 of 20"), live preview, errors, Create button. Calls `/api/validate` 300 ms after typing stops. |
| `SequencePreview.tsx` | Show sequences with prefix, middle, and postfix marked. Used by the form and by the detail view. |
| `ExperimentList.tsx` | Summaries, Refresh button, empty-list message (D9). Refresh on load, after create, on window focus, and every 5 seconds while the tab is visible (D8). |
| `ExperimentDetail.tsx` | One experiment's sequences, with `SequencePreview`. Loads again on each select, so a click retries a failed load. |
| `App.tsx` | Page layout. Holds the selected experiment ID. After a create or a duplicate-name error, the list fetches at once. |
| `styles.css` | Page styles, including the marks for prefix, middle, and postfix. |

Layout:

```
+-------------------------------+---------------------------------+
| New experiment                | Experiments            [Refresh]|
| Name [_____________________]  | EXP-0012  Screen 3   14:03  20  |
| Sequences (one per line)      | EXP-0011  Screen 2   13:50  20  |
| [ACDEFGHRSTVWKLMNPQ        ]  | ...                             |
| [...                       ]  +---------------------------------+
| 18 of 20 sequences            | EXP-0012  Screen 3              |
| Preview: [prefix][mid][post]  |  [prefix][middle][postfix]      |
| ! errors from the backend     |  ...                            |
| [Create]                      |                                 |
+-------------------------------+---------------------------------+
```

Rules:

- Names and sequences render as text, never as HTML (D6).
- The preview does not use colour alone to mark the parts, so it is readable
  without colour vision.
- During development, Vite's dev server sends `/api` requests to the backend
  on port 8000. The reviewer does not need this; Docker serves both.

## 9. Dockerfile

| Stage | Built from | Job |
| --- | --- | --- |
| `frontend-build` | Node, current LTS, pinned | `npm ci`, `npm run build` |
| `frontend-test` | `frontend-build` | Run the frontend tests (Vitest). Write a marker file on success. |
| `runtime` | Python, current stable, slim, pinned | Install backend dependencies; copy the backend, `data/amino-acids.csv`, and the built frontend. Run as a non-root user. `HEALTHCHECK` calls `/api/health`. `CMD` starts 1 Uvicorn worker on port 8000, with a comment that gives the reason (D2). |
| `test` | `runtime` | Copy the marker file from `frontend-test`, so that `--target test` also runs the frontend tests. Install pytest. Run the backend tests. |
| final (default) | `runtime` | The image that `docker build` produces when no target is given. |

The `test` stage is built from the `runtime` stage, so the backend tests run
with the same files and paths as the real image. One test starts the app with
the real CSV path, which confirms that the image starts with the file present
(D3). No Node is installed in a Python image.

README commands:

```
docker build -t nuclera-exercise .
docker run --rm -p 8000:8000 nuclera-exercise
docker build --target test .
```

## 10. Tests

| Area | Tool | Scope |
| --- | --- | --- |
| `validation.py`, `normalise.py`, `alphabet.py` | pytest | Each criterion and decision, with edges: prefix 4 and 5, middle 1, 2, 9, and 10, overlap, every row of the D5 table, a bad CSV stops startup. |
| API | pytest with FastAPI's test client | Each endpoint and status code, the error shape, duplicate names, the store limit, the body limit, newest-first order. |
| Acceptance | pytest | The two example cases from section 3. |
| Frontend | Vitest | `parseInput.ts` (all line-ending forms, blank lines) and the error-display mapping. |
| User interface | Manual checklist in the README (D11) | Create, preview, errors, list refresh in a second window. |

## 11. README contents

1. What the app does (2 lines).
2. Build, run, and test commands, with a short explanation of each step.
3. How to use the app.
4. Assumptions: link to requirements.md, with a summary of D3, D5, D6, D12.
5. Limits: D2 and D7.
6. Moving to the cloud: D1 split, D2 database, D8 push.
7. Questions for Nuclera: link to requirements.md section 4.
8. AI tools used: summary from process.md.
9. User-interface checks: the checklist, and the headless Chrome script that runs it (D11).

## 12. Calls made after the builder check

An independent builder check of this document raised these points. They were
settled as proposals and the author can change them:

| Point | Call | Section |
| --- | --- | --- |
| How the "image starts with the CSV" test runs inside one test command | `test` stage built from `runtime` | 9 |
| Sequences with errors in the prefix and postfix calculation | Empty ones left out; others stay in | 7.1 |
| Status when 409 and 422 conditions occur together | Content errors (422) first; store state (409) only for valid content | 7.1 |
| Error positions when blank lines were dropped | Frontend shows text-box line numbers | 7.3, 8 |
| Two experiments created at the same time | One repository method with an explicit lock; routes `async def` (author's decision after review) | 6 |
| Documentation paths | Moved under `/api` | 6 |

## 13. Left to the builder

- Exact Python, Node, and library versions (current stable releases, pinned).
- CSS: plain and minimal, no framework.
- How the body-size middleware counts bytes when a request has no
  `Content-Length` header.
- Frontend test scope beyond `parseInput.ts` and error mapping, if it needs no
  extra test libraries.
