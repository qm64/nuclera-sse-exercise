# Development process

This file records how the project is built and published, and the AI tools
used. Requirements and design decisions are in
[docs/specs/requirements.md](specs/requirements.md).

## Repository and publishing

- The repository is private during development. It becomes public at
  submission, because the brief asks for a link to a public GitHub repository.
- The exercise brief (PDF) is marked CONFIDENTIAL. It is never committed:
  `.gitignore` excludes `*.pdf`. A file in any commit stays in the history after
  the repository becomes public.
- Documents in this repository summarise the brief in their own words. They do
  not copy its text or its example sequences.
- Command to make the repository public at submission:

  ```
  GH_TOKEN=$(gh auth token -u qm64) gh repo edit qm64/nuclera-sse-exercise \
    --visibility public --accept-visibility-change-consequences
  ```

## Method

| Step | Tool | Output |
| --- | --- | --- |
| 1. Spec review of the brief | paad `pushback` skill | Decisions D1–D9 in `docs/specs/requirements.md` |
| 2. Design | superpowers `brainstorming` skill | Design spec |
| 3. Plan | superpowers `writing-plans` skill | Implementation plan |
| 4. Plan check against the spec | paad `alignment` skill | Corrections to the spec or plan |
| 5. Build | superpowers `subagent-driven-development` with TDD | Code and tests |
| 6. Review before submission | paad `agentic-review` skill | Fixes |
| 7. README, then publish | — | Public repository |

spec-kit was not used. It does the same job as the superpowers spec and plan
skills, and it adds generated files that are larger than this exercise needs.

## AI tools used

The README section on AI tools comes from this log. Add a row at each step.

| Date | Step | Tool | Use |
| --- | --- | --- | --- |
| 2026-12-02 | Repository setup | Claude Code (Claude Opus 5.5) | Initialise the repository, create the private remote |
| 2026-12-02 | Spec review | Claude Code with paad `pushback` | Find gaps and ambiguities in the brief. Each decision was made by the author. |
| 2026-12-02 | Design | Claude Code with superpowers `brainstorming`, plus an independent builder-check subagent | Propose options and draft `docs/specs/design.md`. The author chose the stack (D10), tests (D11), scope (D12), and the store lock. |
| 2026-12-02 | Plan | Claude Code with superpowers `writing-plans` | Draft `docs/plans/implementation.md` from the design. The author chose subagent-driven execution. |
| 2026-12-02 | Plan check | Claude Code with paad `alignment` | Compare the plan with the requirements and the design. 5 issues found; the author chose each fix. A refactor step was added to each code task. |
| 2026-12-03 | Build | Claude Code with superpowers `subagent-driven-development` | One implementer subagent for each of 12 tasks (Claude Sonnet 5.5; one task Claude Haiku 5.5). One independent reviewer subagent for each task (Sonnet, Opus, or Haiku, by risk). Task reviews led to 7 fix rounds: alphabet error line numbers, test names with criterion IDs, store concurrency tests that fail without the lock, absent (not null) error fields, and 3 rounds on the README checklist steps. A final whole-branch review led to one more fix pass. Rulings: test client dependency `httpx2` replaces `httpx` (Starlette deprecation); browser checks are a manual checklist in the README, because the subagents have no browser. |
| 2026-12-03 | Review before submission | Claude Code with paad `agentic-review` (Claude Opus 5.5) | 12 specialist subagents (6 lenses, each on the backend and on the rest) and one verifier. 14 findings: 1 important (response size not bounded), 12 suggestions, 1 addition outside the spec. The author chose 4 spec decisions: keep the cap of 20 positions, keep the surrogate check and document it, pin the current Node LTS and Python release, and mark the parts when the middle length is 0. Each finding was fixed in its own commit. |
| 2026-12-03 | Manual checks before the merge | The author in Chrome; Claude Code (Claude Opus 5.5) changed the checklist and fixed faults; headless Chrome for check 13 and the gutter measures | The author ran the 16 README checks. Checklist changes: numbered checks, a defined "reset the sequences" step that does not depend on the clipboard, a Network panel setup step, fixed experiment names, and exact steps for checks 3, 6 and 12. Faults found and fixed: no line numbers beside the sequences box (gutter added), message indent, `index.html` cached by the browser (now `Cache-Control: no-cache`), the box grew with the gutter, and gutter line height. |
| 2026-12-03 | Headless user-interface checks | Claude Code (Claude Opus 5.5) with playwright-core and headless Chrome | The author asked for the manual checks as a script, with the README list kept as the specification. The author chose playwright-core, a new container for each run, and a unit test that compares the check numbers and titles. All 16 checks pass in about 70 seconds. A mutation run (list refresh after a 409 removed) made check 12 fail, as expected. |
