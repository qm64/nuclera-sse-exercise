# Nuclera SSE Exercise

A web application to create and list protein screening experiments.
An experiment has a name and 20 amino acid sequences.
The backend rejects sequences that fail the design criteria and says why.

## Build, run, and test

You need Docker. Run each command in the repository root.

| Step | Command | What it does |
| --- | --- | --- |
| Build | `docker build -t nuclera-exercise .` | Builds the image. It runs no tests. |
| Run | `docker run --rm -p 8000:8000 nuclera-exercise` | Starts the application. Stop it with Ctrl+C. |
| Test | `docker build --target test .` | Runs all frontend and backend tests. The build fails if one test fails. |

After "Run", open <http://localhost:8000>.

### Settings

| Setting | Meaning | Default |
| --- | --- | --- |
| `ALLOWED_KINDS` | Kinds of amino acid code to accept, separated by commas. Values: `standard`, `non_standard`, `ambiguity`. | Not set: all 26 codes |
| `SERVE_FRONTEND` | `true`: the backend serves the frontend files at `/`. `false`: it serves the API only. | `false`. The Docker image sets `true`. |
| `AMINO_ACIDS_CSV` | Path of the amino acid code file. | `data/amino-acids.csv` in the repository. In the image: `/app/data/amino-acids.csv`. |
| `FRONTEND_DIST` | Directory of the built frontend files. The backend uses it only when `SERVE_FRONTEND=true`. | `frontend/dist` in the repository. In the image: `/app/frontend/dist`. |

Example: accept only the 20 standard amino acids.

```
docker run --rm -p 8000:8000 -e ALLOWED_KINDS=standard nuclera-exercise
```

## How to use the app

1. Enter a name in the "Name" field.
2. Paste 20 sequences into the "Sequences" box, one per line.
3. Read the preview. It marks the prefix, the middle, and the postfix of each sequence. It shows each error next to the input.
4. Click "Create". The experiment appears in the "Experiments" list. The newest experiment is first.
5. Click an experiment ID in the list to see its 20 sequences.

The API documentation is at <http://localhost:8000/api/docs>.

## Assumptions

The brief does not settle some points. [docs/specs/requirements.md](docs/specs/requirements.md) records each decision (D1 to D12) with its reason. These are the main ones:

- **Alphabet (D3).** The allowed codes are the 26 IUPAC codes in [data/amino-acids.csv](data/amino-acids.csv). The brief says each letter is "a single amino acid". The codes `B`, `J`, `X`, and `Z` stand for more than one amino acid. To exclude them, set `ALLOWED_KINDS=standard,non_standard`. To add or remove a code, edit the CSV and rebuild the image.
- **Input clean-up (D5).** The backend removes whitespace at the start and end of a sequence. It changes lowercase letters to uppercase. It rejects whitespace inside a sequence.
- **Names and IDs (D6).** A name is unique, and the comparison ignores case. Each experiment gets an ID such as `EXP-0007`.
- **No description field (D12).** An experiment has only a name and 20 sequences. A description field is a possible extension.

## Limits

- **Memory (D2).** The application keeps experiments in memory, in one process. The application loses all experiments when it restarts.

| Limit (D7) | Value |
| --- | --- |
| Length of one sequence | 2,000 amino acids |
| Size of one request | 64 KB |
| Length of an experiment name | 100 characters |
| Positions listed in one error | 20, plus the total count |
| Sequences checked one by one in a request | 40; above this, only the count error |
| Time the frontend waits for an answer | 10 seconds |
| Experiments in the store | 1,000 |

## Moving to the cloud

- **Split (D1).** Put the frontend bundle on a CDN. Run the backend as a separate container service. The frontend already calls `/api` on a relative path, so this needs no code change. For the backend service, set `SERVE_FRONTEND=false`: the CDN then serves the frontend. This project uses one image because the brief asks for "a Dockerfile".
- **Database (D2).** Replace the in-memory store with a shared database. A unique index on the lowercase name replaces the lock in the store.
- **Push (D8).** At this time, the frontend polls the list every 5 seconds while the browser tab is visible. Server-Sent Events can replace this. With several backend instances, they need a shared message channel.

## Questions for Nuclera

Six questions can change a decision. See section 4 of [docs/specs/requirements.md](docs/specs/requirements.md#4-questions-for-nuclera).

## AI tools used

Claude Code did the work, with the superpowers skills and the paad skills. The author chose each decision. Sub-agents wrote the code in 12 tasks. A second sub-agent reviewed each task. The full log is in [docs/process.md](docs/process.md).

## User-interface checks

The unit tests do not use a browser. The 16 checks below test the interface in a browser. There are two ways to run them:

| Way | Command | Needs |
| --- | --- | --- |
| Script (headless Chrome) | `cd frontend && npm run ui-checks` | Docker, Python 3, Node 22.18 or later, Google Chrome, and `npm ci` in `frontend` |
| By hand | Follow the steps below. | A browser |

The script builds the image, starts a new container on a free port, runs the 16 checks in order, and stops the container. It stops at the first check that fails, because later checks use the experiments that earlier checks create. It saves screenshots of checks 3, 10, and 11 in `frontend/ui-checks/screenshots/`. Read the script to see how it does each step: [frontend/ui-checks/checks.ts](frontend/ui-checks/checks.ts).

**Keep the two in step.** The list below is the specification. The script has one function for each check, with the same number and title. If you add, remove, or change a check, change it in both places. A unit test (`frontend/ui-checks/sync.test.ts`) fails if the numbers or titles differ. The test cannot compare the steps, so a reviewer must compare those.

### Set up

1. Start the application with the "Run" command above. Open <http://localhost:8000> in two browser windows.
2. Make 20 valid sequences. Run this command in the repository root, then copy its output and paste it into the "Sequences" box:

   ```
   python3 -c "import sys; sys.path.insert(0, 'backend'); from tests.sequence_sets import ACCEPT_SET; print('\n'.join(ACCEPT_SET))"
   ```
3. "Reset the sequences" in a check means:
   1. Copy the 20 sequences again from the output of step 2 in your terminal. The command always gives the same output; run it again only if that output is no longer in the terminal.
   2. Click in the "Sequences" box. Press Cmd+A, then Cmd+V (on Windows and Linux: Ctrl+A, then Ctrl+V). This replaces all text in the box, including your changes, with the 20 valid sequences.
4. "The Network panel" in a check means the Network panel of the browser developer tools. These steps are for Chrome; other browsers have the same items with different names.
   1. Press Cmd+Option+I (on Windows and Linux: F12). Click the "Network" tab.
   2. Click "Fetch/XHR" in the filter bar, so the panel shows only the API requests.
   3. If the panel has no "Method" column, right-click a column header and click "Method".
   4. To empty the list before a check, click the "Clear network log" button (a circle with a line through it), or press Cmd+K (on Windows and Linux: Ctrl+L).

   The panel also shows requests that the application makes without a click: `POST /api/validate` (the preview, after each change to the sequences) and `GET /api/experiments` (the list, every 5 seconds).

### Checks

1. [ ] **Empty list.** Before the first create, the list shows "No experiments yet".
2. [ ] **Valid preview.** After you paste the 20 sequences, the count shows "20 of 20 sequences". The preview shows no errors and marks the parts.
3. [ ] **Line numbers in errors.** Add a blank line before the fifth sequence. In the fifth sequence, replace the 9th character (in the middle section) with `1`. The only message is "Line 6: '1' at position 9 is not an allowed amino acid code". "Line 6" is the line that the text box shows: the gutter at the left of the box numbers every line, and number 6 is next to the line with the `1`. The box stays 10 lines high and does not grow to fit all lines. Scroll to the end of the box: the gutter scrolls with it, and the last number is next to the last line. The count still shows "20 of 20 sequences", because blank lines are not sequences.
4. [ ] **Create.** Reset the sequences. This removes the blank line and the `1`. Enter the name `Run A` and click "Create". The experiment is created and both inputs clear.
5. [ ] **Duplicate name, other case.** Reset the sequences. Enter the name `run a` (the name from check 4, in lowercase) and click "Create". The message says that the name matches `EXP-0001`, and the list selects that experiment.
6. [ ] **One request for a double-click.**
   1. Open the Network panel and clear it. In the "Filter" box, enter `method:POST experiments`. This hides the preview and list requests.
   2. Reset the sequences. Select all text in the "Name" box, then enter `Run B`.
   3. Double-click "Create".
   4. The panel shows one row: `experiments`, method `POST`, status `201`. The list shows `Run B` one time.
   5. Delete the text in the "Filter" box.
7. [ ] **Name too long.** Reset the sequences. Run `python3 -c "print('A' * 101)"` and copy its output. Select all text in the "Name" box, then paste. The field keeps all of it. Click "Create". The message says "Name is 101 characters; maximum is 100".
8. [ ] **Other window updates.** Reset the sequences. Place the two windows side by side, so both stay visible. Select all text in the "Name" box, then enter `Run C`. Click "Create" in window 1. Window 2 shows the experiment within 5 seconds.
9. [ ] **Detail view.** Click `EXP-0001` in the list. The detail view shows 20 sequences with the prefix, middle, and postfix marked.
10. [ ] **Name shown as text.** Reset the sequences. Select all text in the "Name" box, then enter `<b>x</b>`. Click "Create". The list shows those characters as text, not as bold text.
11. [ ] **No middle section.** Reset the sequences. Replace the fifth line with `ACDEFGHKLMNPQ` (the prefix and the postfix, with no middle). In the preview, row 5 marks the prefix and the postfix and does not say "overlap". A message starts with "Line 5: There is no middle section".
12. [ ] **List refresh after a duplicate name.** The list refreshes at once, not at the next 5-second poll.
    1. Open the Network panel and clear it. In the "Filter" box, enter `experiments`.
    2. Reset the sequences. Select all text in the "Name" box, then enter `RUN A` (the name from check 4, in uppercase). Click "Create".
    3. Click the "Stop recording network log" button (the red circle at the left of the toolbar), so that the polls add no more rows.
    4. Find the row with status `409`. The next 2 rows are `experiments` (status `200`) and `EXP-0001` (status `200`). The `experiments` row is the refresh. A poll adds only an `experiments` row, never an `EXP-0001` row.
    5. Click the record button again, and delete the text in the "Filter" box.

The next checks need a slow or offline network. In the Network panel, use the throttling menu (it shows "No throttling" at first). In Chrome, "Add custom profile" makes a profile with a fixed latency. Set the throttling back to "No throttling" after each check.

13. [ ] **Detail retry after offline.** Click `EXP-0001`. Set throttling to "Offline". Click `EXP-0002`: the detail view shows "Cannot reach the server". Set throttling to "No throttling". Click `EXP-0002` again: the detail view shows the experiment. While the network is offline, the list can also show "Could not refresh the list. Cannot reach the server" after a 5-second poll; this message clears at the next poll after you set "No throttling".
14. [ ] **Read-only form during create.** Reset the sequences. Select all text in the "Name" box, then enter `Run D`. Set a custom profile with a latency of 3,000 ms. Click "Create", then try to type in the "Name" box before the answer comes: the text does not change. When the experiment is created, both inputs clear.
15. [ ] **Slow list is not cancelled.** Set a custom profile with a latency of 7,000 ms. Wait 20 seconds. The Network panel shows `GET /api/experiments` requests that finish with status 200, not a row of cancelled requests. In the other window (not throttled), reset the sequences, enter the name `Run E`, and click "Create": this window shows it within 20 seconds.
16. [ ] **List time limit.** Set a custom profile with a latency of 11,000 ms. Click "Refresh". After 10 seconds, the list shows "Could not refresh the list. The server did not answer within 10 seconds".
