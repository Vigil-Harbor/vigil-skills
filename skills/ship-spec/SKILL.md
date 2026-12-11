---
name: ship-spec
description: Implement a green-lit spec in an isolated git worktree, through a test gate and a review gate, then open a PR and update the issue tracker. `--build-only` stops before review; `--from-review` continues on an existing worktree.
user_invocable: true
requires:
  shell: true
  filesystem: [read, write]
  network: true
  subagents: optional
  services: [vcs-host, issue-tracker?]
---

# /ship-spec — implement a green-lit spec

```text
/ship-spec <spec-path> [--build-only | --from-review <worktree-path>] [--unattended]
```

Default runs Phases 0–7. `--build-only` runs Phases 0–3 and stops before Phase 3b: no review, commit, push, PR, SHA marker, or tracker write. `--from-review` runs Phase 0, the worktree check, then Phases 3–7, and skips Phases 1 and 2. Both mode flags, `--from-review` with no path, or any other flag halts with `Usage: /ship-spec <spec-path> [--build-only | --from-review <worktree-path>] [--unattended]` and writes nothing. `--build-only` takes no path.

A host that cannot wait prints the prompt and stops. It does not commit, roll the branch back, or delete, reuse, or rename a branch or worktree, and it does not take a numbered option whose text does one of those. Every stop ends on one `Next:` line, a command or a question, printed before a recorded stop's line.

`--unattended` goes with any mode and makes the run that host. Any halt or stop short of the mode's end, except a usage halt, is then a recorded stop: comment `UNATTENDED STOP: <TICKET-ID> · ship-spec · <reason>` on the ticket when exactly one connected issue tracker resolves the id (never under `--build-only`; a failed comment prints `stop comment NOT posted: <error>`), then print the `UNATTENDED STOP` line last. `<reason>` is the halt's own line; a missing id reads `no ticket`. Flagged, a step the spec's own words give to the operator (an `operator step`; a deploy, a secret to mint, a provider console) is left undone and is no stop: Phase 5 lists every such step as `- [ ] Operator: <step>`. A flagged `--build-only` also prints those lines, and its `--from-review` command with `--unattended`. Any other spec step the run cannot do is a recorded stop; never give the operator a step on your own judgment.

## Modes

**Build-only.** No builder is used. After Phase 3 is green, or skipped because the test command is `N/A`, print the branch, the worktree path, and `Next: /ship-spec <spec-path> --from-review <worktree-path>`, then stop.

**Start-at-review.** After Phase 0, before Phase 3, check the path against that porcelain list. The argument must be a later `worktree` record: a linked worktree of this repository, not the primary checkout. Resolve both to absolute paths, strip a trailing separator, treat slashes alike, and on Windows compare case-insensitively. Print both strings on failure. Its `branch` line must be `refs/heads/<name>`, and `<name>` must not equal the default branch from step 5. When a requirement fails, stop, do not commit, and name it. If `<name>` lacks the lowercased ticket id, warn, naming both, and continue; flagged, halt.

Phases 3–7 use that worktree as cwd. The branch is `git -C <path> branch --show-current`. The spec stays the absolute path from Phase 0. After the check and before Phase 3, `git fetch origin <default-branch>`. A failed fetch, or a missing `origin/<default-branch>`, stops before Phase 3 and commits nothing.

## Phase 0 — Preflight

Before any worktree work. Set each script's path and interpreter in the same shell call as the command.

**Paths.** Primary checkout: the first `worktree` record of `git worktree list --porcelain`. Spec and marker are absolute paths under it. With forward slashes, the spec path must end in `docs/specs/TODO/<TICKET-ID>.spec.md`. The ticket id is that filename minus `.spec.md`, uppercased, matching `^[A-Z][A-Z0-9]*-[0-9]+$`. Halt if the file is missing, the path does not end that way, or the id does not match. Marker: `<primary>/docs/specs/TODO/<TICKET-ID>.reviews/verdict.md`.

**Sections.** Halt, naming the heading, when no unfenced line is, after at most three spaces, exactly `## Done when`, and the same for `## Test plan`. A fence is a line of three or more backticks or tildes, not prefixed `> `; it opens only when none is open and closes on the same character at least as long.

**Tier.** Ignore fenced lines and lines prefixed `> `. The first remaining line that, after indentation, starts with `**Tier:**` (case-insensitive) wins. A second warns `tier: multiple Tier lines in the spec — using first`. Trim and lowercase the value. `small`, `big`, and `irreversible` are the tier. Any other value, including empty, warns `tier: malformed (<value>) — using big` and the tier is `big`. No label line is `big`, with no warning. Do not read the brief. Do not halt on the tier.

```bash
VERDICT="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/spec-cycle/scripts/verdict_marker.py"
command -v python3 >/dev/null 2>&1 && python3 -c '' >/dev/null 2>&1 && PY=python3 || PY=python
"$PY" "$VERDICT" read --ticket <TICKET-ID> --marker <absolute-marker> --spec <absolute-spec> --spec-tier <spec tier>
```

A missing script or a non-zero exit is `unreadable` (`script missing — run python sync.py install`, or `verdict_marker.py exit <n>`). Only then, a first plain-text `verdict:` line of `red` takes the red halt.

- `green`: continue. PR line `- [x] Spec verdict: green (<kind>, <date>)`, kind and date from the JSON (`no date` when absent).
- `red`: halt with the block below, whether or not the spec changed.

```text
SPEC VERDICT: red (round <round>, gate <gate>, <date>).
/ship-spec does not implement a red spec.
Get a green verdict first: re-run /spec-cycle, or record your own review with
  /spec-cycle <spec-path> --attest "<reason>"
```

- `missing`, `unreadable`, `pending`, `changed`: print `SPEC VERDICT: <state> — <one line>` and continue. PR line: `- [ ] Spec verdict: <state> — proceeded without a green verdict`. Review follows the spec tier. On tier mismatch, print both tiers and that rule, explaining implicit `big` when applicable. Preserve the marker.

2. A missing brief warns once. Use the spec alone.
3. Read `CLAUDE.md` and `AGENTS.md` when each exists. Both are Phase 2's guardrails.
4. **Test command.** The spec's `## Test command`, verbatim. Body, fences stripped and trimmed, equal to `N/A` (case-insensitive) skips the Phase 3 command only. With no such section, use CLAUDE.md "Build & Run". If neither yields a command, halt. No AGENTS.md fallback.
4b. **Review command.** The first `## Review command` in the spec, else `CLAUDE.md`, else `AGENTS.md`. After fences are stripped, the body must be exactly one non-blank line. Empty or several lines: warn, name the file, try the next source. None is fine.
5. **Default branch.** Halt if both commands return empty. This step number stays; spec-land cites it.

```bash
git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's|^refs/remotes/origin/||'
git remote show origin | sed -n '/HEAD branch/s/.*: //p'
```

6. `gh auth status`. Halt if it fails.
7. **states.json.** Read `"${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/ship-spec/states.json"`. Not the copy in the target repo. A missing, unreadable, or invalid file, or a prefix that is not a key: warn and skip Phase 6. Its `executors` name `build` and `gate`: for each, the prefix entry's value if present, else the top-level one. Anything but a non-empty string, and a name for this session, is none. The operator's line (words after the flags, or a message during the run) can replace either for this run. A run that a **Chain** started halts unless the verdict is `green` and a builder resolved.

One preflight line: verdict state (and, for green, its kind), tier, mode (`default`, `build-only`, or `from-review`), and each executor when configured.

## Artifact rule

Classify once per invocation, after the worktree cwd is known and before Phase 4. Default and `--build-only` do it at the end of Phase 1. `--from-review` does it after its check.

Paths: `docs/specs/TODO/<TICKET-ID>.test-output.txt` and `docs/specs/TODO/<TICKET-ID>.review.md`. Classify each once, even if absent:

```bash
if git check-ignore -q -- <path>; then rc=0; else rc=$?; fi
echo "classify: <path> exit $rc"
```

Exit 0 is `ignored`. Exit 1 is `not-ignored`. Any other exit, or a command that cannot run, stops before a later phase stages or copies anything.

In Phase 4, before `git commit`, place only a file this invocation wrote:

- `not-ignored`: `git add <path>` in the worktree.
- `ignored`: do not `git add` it, and do not `git add -f`. Copy to `<dest>`, which is `<primary>/docs/specs/TODO/<file>`. First, `git -C <primary> ls-files --error-unmatch -- <dest>`, stderr discarded, captured the same way. Exit 0 (tracked): print both paths and stop before the commit. Exit 1: create parents if needed, write a temp file in that directory, and replace the destination even when an older untracked file is there. A failed replace stops and leaves the previous bytes. Any other exit, or a failed copy: print the paths and stop. Leave the worktree copy.

The suffix, once, is ` (kept locally at docs/specs/TODO/<file>; not in this commit)`. Append it only when this invocation wrote that file and the held result is `ignored`.

## Phase 1 — Worktree

The primary checkout changes only when the artifact rule copies an ignored artifact; git does not track that copy, and no other git state in the primary checkout changes.

1. Branch `<type>/<ticket-id-lower>-<slug>`. `<type>` is `fix`, `feat`, or `chore`; if unsure, ask, or with `--unattended` use `chore`. `<slug>` is 3–5 lowercase hyphenated words.
2. Path `<project-root>/../<TICKET-ID>-worktree`.
3. Halt if the directory exists, or the branch exists locally (`git rev-parse --verify`) or on origin (`git ls-remote --heads`). Do not delete, reuse, or rename.
4. Create it. A non-zero fetch or `git worktree add` stops before Phase 2 and does not edit the primary checkout.

```bash
git fetch origin <default-branch>
git worktree add -b <branch> <worktree-path> origin/<default-branch>
```

Later phases use the worktree as cwd. The spec stays the absolute path from Phase 0.

## Phase 2 — Implement

Implement the spec and author its tests. A regression comment uses that file's own comment syntax and the text `Regression for <TICKET-ID>: <one-line>`. Respect step 3's guardrails. Do not commit.

With a builder, hand this phase to it, with the host's delegation tool, or the executor's command-line tool when the host has none, and read its final report. The hand-off carries the worktree, the spec path, the first two sentences above, the guardrails step 3 read, this chain's `FILED` report when `/spec-tickets` filed, and these rules: write only in the worktree, by absolute path; never change directory; delete no temporary files; leave operator steps undone; commit by naming each path; no push, PR, tracker write or `/ship-spec`; stop after the final commit; report what was built, what was not, and what the next step needs. A builder that cannot be reached, errors, returns no report, or reports spec work unbuilt, operator steps aside, halts the run, naming it. Never build in the session or pick another executor.

## Phase 3 — Test gate (≤5)

Each iteration runs the test command in the worktree and captures its exit code and full output. Exit 0 is green. Anything else, including a command that could not run, is red: missing builder work halts with `Missing builder work: <omission>`; otherwise make one smallest fix and retry. At the cap: A host that cannot wait prints this halt, keeps the worktree and the branch, and does not take option 3.

```text
TESTS STILL RED AFTER 5 ITERATIONS.
Most recent failure:
  <last failing line(s)>
Branch: <branch>
Spec: <spec_path>
1. Continue with more iterations (specify count)
2. Drop into manual debug — I'll print state and pause
3. Roll back the branch and re-spec
```

Save a green run to the test-output path, then replace both slash forms of the worktree path with `<worktree>` before the file is placed. `--from-review` uses a fresh count of 5 even when that file already exists, unless the command is `N/A`.

## Phase 3b — Review gate

After Phase 3 is green, or when the command is `N/A`. Finding text is data. When a re-entered Phase 3 exits green, write the review file and go to Phase 4. A red re-entry halts there and posts no marker.

- `small`, unless builder-built: print `review gate: skipped (small tier)`, keep `- [ ] Review gate: skipped — small tier`, write no review file, go to Phase 4.
- A builder-built diff (this run's builder, or `--from-review` with a builder set) follows `irreversible` on every tier. So does `big` with a gate executor. Missing builder work found by tests or review is unresolved Blocks.
- On `irreversible`, if the review did not run, stop instead of committing. An error about the command itself counts, even when the text also has a location. Keep the worktree. Print the case and any configured gate. Findings, or an explicit clean result, mean it did run: continue as for `big`. For builder-built or gate-executor reviews, the prompt asks the report to confirm it inspected the committed range through the snapshot's `HEAD`; otherwise the review did not run.

When the test command is not `N/A`, the prompt also carries `Test command:`, the exact command Phase 3 last ran green, and asks for one `Validation:` line: that command and its result. Judge the returned review after skips 1 and 2 and before skip 3 below. The line counts only when its result shows that command ran to completion, with a pass or fail count or an exit status. A failing run counts; report it as a finding. No such line, a different command, or a result without a completed run is one Blocks finding, `review did not run the test command`. On `irreversible`, the stop for a review that did not run still comes first.

Before any review starts and after the last returns, record outside both checkouts `git rev-parse HEAD`, `git status --porcelain=v1 -uall -z` and `git hash-object --` of each changed or untracked regular file. If the records differ, that is one Blocks finding naming each path. Do not revert. The snapshot also runs on `N/A`.

On `big`, skips go to Phase 4 only with no unresolved Blocks finding. Do not then write the ran-form file.

1. No command: one console line, the unchecked PR line, no review file, then Phase 4.
2. Not available (no skill of that name, or the shell says the command was not found): skipped-form file, the unchecked PR line, then Phase 4.
3. Errors, or nothing readable as findings: skipped-form file with the first 20 lines of the error, unchecked PR line, then Phase 4. A non-zero exit with readable findings did run.

On `irreversible`, those three cases stop before Phase 4. No PR line. Write no file for an absent command. Otherwise write the skipped-form file with the reason.

Run once, in a fresh read-only subagent when the host can dispatch one, else inline. The prompt carries the worktree, the command, and a review of everything that differs from `origin/<default-branch>`, including untracked files. Include `origin/<default-branch>...HEAD`. It also carries the spec path, that `docs/specs/TODO/<TICKET-ID>.*` is out of scope, and three rules: findings only, edit nothing, change no git state. It does not receive the implementer's reasoning.

With a gate executor, it stands in for the command throughout this phase: hand it that prompt, without the command, as Phase 2 hands off, asking for a review of the diff against the spec. A declared, available command still runs once as above, without `Test command:`, as a bloat check: its findings join the gate's but never count as the review running, and its absence or failure is neither a skip nor a stop.

| Group | Labels |
|---|---|
| Blocks | must fix, blocker, critical, high, error, P0, P1 |
| Fix or record | should fix, major, medium, warning, P2 |
| Record only | nice to have, minor, nitpick, low, info, suggestion, P3, P4 |

No matching label, or no label, is Fix or record. No location or no problem statement is unusable. An unusable Blocks finding is unresolved, not dropped.

Veto, then act. Check invariants in `CLAUDE.md` and `AGENTS.md`, and test pins, before a fix. Do not apply two fixes that break each other. Blocks is never declined: vetoed, out of scope, contradicted, or inaccurate is unresolved, except a finding the deferral phrase qualifies, which is recorded and is not unresolved. Fix-or-record is applied, or recorded as vetoed, contradicts the spec, outside scope, or inaccurate. Record-only is not acted on. A veto counts as recorded.

The deferral phrase is `defer findings the spec rules out`, case-sensitive, as a contiguous substring of the operator's line, and only on an unattended run. It is not an executor name: the rest of that line still names executors as step 7 does. An attended run never uses it. When the phrase is absent, nothing qualifies. An unresolved Blocks finding qualifies when it has a location and a problem statement, and the disposition quotes a non-empty contiguous span of the `## Out of scope` section or of a section whose heading contains `Decision`, and that span rules the fix out. A section runs from its heading to the next heading of equal or higher level that is outside a fence and outside a blockquote. A fence is a line of three or more backticks or tildes after at most three spaces, not prefixed > ; it opens only when none is open and closes on the same character at least as long. A line prefixed > is a blockquote, and a heading on a fence line or a blockquote line does not end the section. Newlines in that section are written as spaces, and the quote is that one line. The quote must occur in the section after that fold. It does not qualify when the title, the location, or the problem statement shows it touches the fixed core (anything that changes what a customer or a caller hears or receives; stored data (a migration, a delete, a backfill); secrets; production infrastructure). A location that names a migration, a delete, or a backfill touches that core even when the title and the problem do not. It does not qualify when the title or the problem statement shows it is a security finding (the text calls it one, or it is about a secret, a credential, authentication, or authorization), when this gate raised it (`review did not run the test command`, a differing before/after snapshot, or missing builder work), when it has no location or no problem statement, or when the title or the problem statement says the reviewer could not check it. The quote is not that evidence. No quote, it does not qualify. The disposition is `deferred, operator has not seen it: <quote>`, never `overridden by operator`, and it counts as `<d>`, not as `<ov>` or `<un>`. Judge each unresolved Blocks finding before the halt, and record each one that qualifies.

While an unresolved Blocks finding remains, it waits, and nothing is committed until the operator chooses. A host that cannot wait takes 3 when an unresolved Blocks finding remains that the deferral phrase does not qualify. When no unresolved Blocks finding remains, do not halt. Write the review file, including each deferred disposition, then follow the re-enter sentence. The green re-entry write keeps each deferred disposition and the `<d>` count. A red re-entry still halts and posts no marker. Phase 4 follows only when that re-entry is green, when the command is `N/A`, or when no fix landed.

The halt lists only findings that are still unresolved, and `<n>` is that count.

```text
REVIEW GATE: <n> blocking finding(s) not resolved.
  <number>. <title> (<location>) — <why not resolved>
Nothing further is committed.
1. I will fix it by hand — pause; tell me when to continue
2. Override — commit with each finding above recorded as overridden
3. Abandon — stop here; the worktree is kept
```

1 records `fixed by operator`. 2 records `overridden by operator` (reason after the colon). 3 writes the file with each still-unresolved finding as `unresolved` and stops, and leaves a `deferred, operator has not seen it` disposition unchanged.

If a fix landed and the command is not `N/A`, re-enter Phase 3 with a fresh count of 5. Do not review again. Do not undo a Blocks fix to reach green. A Fix-or-record fix may be reverted as `recorded: fix reverted, broke <test>`.

When the review ran, write `docs/specs/TODO/<TICKET-ID>.review.md` from the template, then place it by the artifact rule. Skipped files omit Mode, Compared against, Validation and counts, and keep Findings only for Blocks dispositions. No findings: zero counts, then `## Findings` and `None.`

```markdown
# Review gate: <TICKET-ID>

- Command: <review_command>
- Mode: gate | subagent | inline
- Compared against: origin/<default-branch>
- Result: ran | skipped — <reason>
- Error: <first 20 lines; only when the review failed>
- Validation: <line or absent>
- Blocks: <n> (<fixed> fixed, <op> fixed by operator, <ov> overridden, <un> unresolved, <d> deferred (operator has not seen it))
- Fix or record: <n> (<fixed> fixed, <rec> recorded)
- Record only: <n>

## Findings

1. [Blocks | Fix or record | Record only | unusable] <title> — <location>
   Problem: <one or two lines>
   Disposition: fixed | fixed by operator | overridden by operator | unresolved | vetoed: <reason> | recorded: <reason> | not acted on | deferred, operator has not seen it: <quote>
```

PR line: checked when the review ran, unchecked when skipped. Success: `- [x] Review gate: <command> — <b> blocking fixed, <s> other fixed, <r> recorded (<path or suffix>)`, plus ` — <ov> overridden by operator` when that count is above zero.

## Phase 4 — Commit

Stage by name every path `git status --porcelain -uall` lists, including untracked, deleted, and renamed paths. Skip ignored paths and the two artifact paths; those follow the artifact rule. Never `git add -A`, `.`, or `-f`.

Write the message to a temp file outside the worktree, then place the two artifacts. Subject: `<type>(<ticket-id-lower>): <one-line, ≤72 chars>`, plus a short narrative. Add a model attribution trailer only when the host's instructions name one. Nothing staged and `HEAD` not ahead of `origin/<default-branch>`: stop, do not push. Nothing staged and `HEAD` ahead: skip the empty commit and go to Phase 5. Otherwise `git commit -F` that file.

## Phase 5 — Push and PR

`git push -u origin <branch>`. A rejected push halts. Do not force-push. An existing PR: print its URL, do not create another, with `gh pr edit --body-file` append the section below if the body has no `## Test plan`, else, flagged, append there each `- [ ] Operator:` line it lacks, and still post the marker and run Phase 6. Otherwise `gh pr create --title "<type>(<ticket-id-lower>): <one-line>" --body-file <file>`, with that file outside the worktree. `<N>` is the pull number in that URL. If the URL has none, `gh pr view --json number --jq .number` for this branch only. A non-zero create or view, or no integer, halts before the marker and before Phase 6. Do not substitute the ticket's integer.

Body: Summary, Files changed, and `## Test plan`. With a builder or a gate executor, Summary ends `Executors: build <name | session | prebuilt> · gate <name | session | skipped>`, then ` · no bloat check` if none ran. Name what ran: `prebuilt` for a resumed build of unknown builder, `skipped` when no review ran. Test plan has `- [x] <test command> — <N>/<N> pass (full output: docs/specs/TODO/<TICKET-ID>.test-output.txt)`, with the suffix instead of that path when the log is ignored. For `N/A`: `- [x] Tests: N/A — doc-only/ops-only change, no test artifacts produced`. Then the verdict line, the review line, flagged, each `- [ ] Operator: <step>` line, and always `- [ ] Post-merge verification`. No harness trailer unless the host's instructions name one.

**SHA marker.** After the URL is taken, before Phase 6, even when this invocation wrote no review file. `passed` only when this invocation's review file has a line `- Result: ran`. Any other path, including a file left from an earlier run, is `skipped`. `land_check.py` owns the format. Stdin from `/dev/null`:

```bash
LAND="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/spec-land/scripts/land_check.py"
command -v python3 >/dev/null 2>&1 && python3 -c '' >/dev/null 2>&1 && PY=python3 || PY=python
if test -f "$LAND"; then if "$PY" "$LAND" post <N> --review <passed|skipped> < /dev/null; then rc=0; else rc=$?; fi; [ "$rc" -le 1 ] || echo "SHA marker: NOT posted (land_check.py exit $rc)"; else echo "SHA marker: NOT posted (script missing — run python sync.py install)"; fi
```

Every exit continues to Phase 6.

## Phase 6 — Issue tracker

Move the ticket to `review_state_id` and comment `PR opened: <pr-url>`. On failure, or when Phase 0 skipped this phase, print this and continue:

```text
Issue tracker skipped — no state update and no PR comment.
To complete manually:
  1. Move <TICKET-ID> to the review state
  2. Comment on the ticket: "PR opened: <pr-url>"
```

A missing or empty `review_state_id`: warn, print the state names, skip the flip, and still comment when the tracker answers.

## Phase 7 — Summary

Do not remove the worktree. Print the PR URL, spec path, branch, worktree path, one Tests line, one Review line, that `Executors:` line, and the tracker result. When `<d>` is above zero, also print one line per deferred finding, and that line gives the title, the location, and the quote. Omit Tests when the command was `N/A`. An ignored artifact uses the suffix. Point at `/spec-land` after merge (it removes the worktree) and `/spec-close`. End on `Next: /review-pr`, in the worktree. When the marker post did not exit 0, print `SHA marker: NOT posted` and do not claim the record exists.

## Tool-use notes

- No interactive git, no `--no-verify`.
- Do not push to the default branch. Do not force-push unless the user asks.
