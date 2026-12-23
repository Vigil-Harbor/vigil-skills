# Customizing Vigil Skills for your project

These skills are intentionally generic. Project-specific rules live in your project's `CLAUDE.md` or `AGENTS.md`. Each key below says which file is read.

## What to put in your `CLAUDE.md`

### Build & Run section

Read from `CLAUDE.md` only, and only when the spec has no `## Test command`. `/ship-spec` reads it as the test-gate fallback. `/review-pr` follows that same rule before it commits fixes. Example:

````markdown
## Build & Run

```bash
npm install
npm run build       # tsc -> dist/
npm test            # all tests
npm run lint        # eslint
```
````

Per-spec overrides go in the spec's `## Test command` section, which takes precedence.

A project whose interpreter is not on the worktree PATH puts that interpreter's full path in the command. `/ship-spec` builds no venv and runs no interpreter preflight. The command is printed in the pull request body as written, so on a public repository a full path there is published; prefer an interpreter that is on PATH. One way to keep a Python reviewer's bytecode out of the worktree is `PYTHONDONTWRITEBYTECODE=1 python -B -m pytest -p no:cacheprovider`.

### Review command section

Read from `CLAUDE.md` first, then `AGENTS.md`. `/ship-spec` has a review gate between its test gate and the commit: it runs one review of the change, fixes what blocks, and fixes or records the rest. The skill ships no reviewer of its own — you declare the command.

Add a `## Review command` heading whose content is one line: how to run a review of uncommitted changes on your host, and of a builder's commits whenever this run uses a builder. It is either a skill invocation (a line beginning `/`) or a shell command:

```markdown
## Review command

<one line: your review command>
```

Example value: `/ponytail-review` *(e.g., the review skill of the ponytail plugin in Claude Code, or the equivalent in your host)*.

A section that is empty, or has more than one non-blank line, is ignored with a warning. A spec can override the project's command with its own `## Review command` section, which takes precedence; the section is optional in a spec.

The gate follows the spec's tier (`skills/ship-spec/SKILL.md` Phase 3b):

- `small` skips the review, with an unchecked `Review gate: skipped — small tier` line in the PR body.
- `big` (and a spec with no tier) records a skip when no command is declared, the command is not available, or it errors or returns nothing readable as findings, and commits only with no unresolved Blocks finding.
- `irreversible` stops before the commit in those same three cases, and keeps the worktree.

A non-zero exit that still returns readable findings counts as a run.

When the test command is not `N/A`, the review prompt includes that command and the review must report a `Validation:` line for what ran and what it returned. A review that does not is a blocking finding.

### Key rotation (optional)

`/key-rotation` reads an optional project section for the provider roster, shared-account notes, the notify list, and the record path. The same block may live in `AGENTS.md`. The skill uses project-instructions text the harness already supplied. When the harness supplied none, it reads `CLAUDE.md` and then `AGENTS.md` at the project root, each only when the file can be read, and uses the first `## Key rotation` section. A missing or unreadable file is an absent section: the skill asks and does not stop. A missing section or a missing key is asked the same way. The skill matches the heading `## Key rotation` and no other.

````markdown
## Key rotation

Providers: source host, build service
Shared accounts: one credential covers two roles; name the roles
Notify: the operator's on-call channel
Record path: .key-rotation/record-YYYY-MM-DD.md
````

### Design loop (optional)

`/design-loop` reads an optional section for the loop's settings, from project-instructions text the host already supplied, else `CLAUDE.md` then `AGENTS.md` at the project root. Each line is `key: value`. A missing section or key uses the default, and anything the operator says in the request wins over the section.

````markdown
## Design loop

categories: design, usability, conventions
reviewer: <a model name, or one line that runs your outside reviewer>
deliverable: pull request
````

`target` (the score every category must reach, out of 10; default 8) does not go in this section or any other file the reviewer's harness loads, because the reviewer must not know it. Give it in the request. `reviewer` should be a model from a different family than the one doing the design, run in a fresh context each round; with no value the skill asks. The skill ships no reviewer and no browser tooling of its own: it uses what the host and the project have.

### Project guardrails

If your project has load-bearing rules — async handling, error patterns, ordering constraints — list them here. The reviewers and `/ship-spec` will respect them. Example:

```markdown
## Conventions

- All `recorder.record*` calls must be `await`ed; unawaited calls cause sequence-index collisions.
- Tools return text strings, never throw exceptions.
- TypeScript ESM with `.js` extensions in imports.
```

### Wiki integration (optional)

The `spec-reviewer-conventions` agent can read a wiki for prior decisions. If you have one, point at it. spec-land takes the `Slug:` value raw, so leave it unquoted: a backticked slug becomes part of the filemap path.

```markdown
## Wiki

Path: ~/code/myproject-wiki
Slug: myproject
```

spec-land reads the wiki path from a line naming the wiki or from a line under `## Wiki`, and reads `Slug:` under `## Wiki`. It reads `CLAUDE.md` first, then the landed `AGENTS.md`. The other lifecycle skills resolve `wiki_root` and `project_slug` from the same files. The agent reads `<wiki>/projects/<slug>/architecture.md`, `state.md`, `filemap.md`, and scans `<wiki>/decisions/` for relevant prior decisions.

If you don't have a wiki, omit `wiki_root` from the orchestrator prompt and the agent skips this step gracefully.

### Post-land command

Read from the first of `CLAUDE.md` and the landed `AGENTS.md` that holds a `## Post-land command` section. That file is the only one read. Fence lines do not count. The section is exactly one non-blank line. spec-land runs it in the main checkout only when that checkout is on the default branch, and holds the landed commit after cleanup's fast-forward. A section with more lines is skipped with a warning.

```markdown
## Post-land command

python sync.py install
```

## Spec & brief layout

Skills assume:

- Briefs at `docs/specs/TODO/<TICKET-ID>.brief.md` (loose: just enough to get started). That path is the canonical *location*, but alternate directories and `<TICKET-ID>-slug.md` filenames are tolerated on input — spec artifacts still land in `docs/specs/TODO/` regardless.
- Specs at `docs/specs/TODO/<TICKET-ID>.spec.md` (`/spec-cycle` writes here)
- Reviews at `docs/specs/TODO/<TICKET-ID>.reviews/round-<N>/<lens>.md`
- The spec's recorded verdict at `docs/specs/TODO/<TICKET-ID>.reviews/verdict.md` (written by `/spec-cycle`, read by `/ship-spec` and `/spec-tickets`)
- Test output captured to `docs/specs/TODO/<TICKET-ID>.test-output.txt`
- The review gate's record at `docs/specs/TODO/<TICKET-ID>.review.md` (one file, written by `/ship-spec`; distinct from the `<TICKET-ID>.reviews/` directory `/spec-cycle` writes)
- Local ticket files at `docs/specs/TODO/<TICKET-ID>.ticket-<slug>.md` (spec-tickets, `local` mode)
- The reconciliation report at `docs/specs/TODO/<TICKET-ID>.reconciliation.md` (spec-close)
- The archive at `docs/specs/DONE/<TICKET-ID>/` (spec-close)

Adjust the layout in your fork if needed; the skills hardcode the spec/reviews/test-output paths today (brief location is tolerant on input per the bullet above).

A project may gitignore `docs/specs/`. The lifecycle still runs: the skills resolve those paths from the repo root on disk. `/ship-spec` classifies the test output and the review record per path; an ignored one is kept locally and copied into the primary checkout beside the spec, and the PR body says so. `/spec-close` archives on disk, and it prints a target-repo commit suggestion only for paths it staged. The wiki, or whatever knowledge layer the project uses, is the durable record.

## Plane.so integration

spec-brief, spec-tickets, ship-spec, spec-land, and spec-close read the issue tracker. spec-cycle does not read the ticket; the brief is its only statement of the ticket. ship-spec and spec-land are the two that move a ticket's state, both through `skills/ship-spec/states.json`. Configure the tracker connection per your host's docs.

`/ship-spec` flips a ticket to a review-equivalent state after PR open. The skill reads the installed `states.json` and uses the `review_state_id` field for the project. If your project isn't in `states.json` or has no `review_state_id`, the skill skips the flip and reports the available state names so you can update manually. `/spec-land` moves the ticket to Done or Post-merge Checklists from the same file; `skills/spec-land/scripts/land_check.py` holds the routing rule. With no entry for the project, or no state id for the target, it moves nothing and prints the manual steps. To add a new project, call the tracker's state-list capability for the project and add an entry to `states.json`.

## Executors

`skills/ship-spec/states.json` may carry an `executors` object with four roles, `build`, `gate`, `spec` and `review`. A top-level `executors` applies to every project. A project's entry may carry its own, and for each role the project's value wins. A value is a model line: an optional provider, a line or pin, and an optional effort (`"codex sol high"`). At the start of a run the skill resolves that line against the host's model list to one exact id, prints the id, and records it. The skills never write a model or effort setting anywhere.

With a builder set, `/ship-spec` cuts the worktree, hands the implementation to the builder, then runs the tests, the review, the commit, the pull request and the tracker update itself. With a gate set, the gate's review of the diff against the spec is the review gate, and the project's review command, when the session can run it, also runs as a bloat check. A build that came from a builder is always reviewed: with no gate and no review command, the run stops before the commit. With a builder set, `/spec-cycle` and `/spec-tickets` also start the next stage with `--unattended` when they end clean, so a green spec reaches an open pull request with no reply from you.

`spec` moves the whole spec-cycle stage: the session you start hands it over, then writes the verdict itself. `review` sets the lenses, and the author has to be able to start them, so keep it on a provider `spec` can reach. When `review` is unset, every lens dispatch names the host's configured default model; `_host_default` in the same file says where your host keeps it. When `spec` is unset, this session runs the stage. On `big` and `irreversible` work the gate also reads the green spec once before the build, unless it is the same model family as the author. The session you started does that read, because a handed-off author may not be allowed to start another provider.

The file in this repository ships with one fleet's default: `grok` builds, `codex sol high` gates, and `cursor grok high` writes and reviews specs. If you copy the file, change those values to executors your host can reach, or remove the key. A configured executor the host cannot reach stops the run and names it; nothing falls back to the session or to another executor. A pin the host no longer lists prints one warning and continues. The resolved id may change between two pull requests without an approval; the verdict and the pull-request `Executors:` line show the id that ran. Removing `executors`, or a missing or invalid file, restores the earlier behaviour: the session runs every stage and stops between them. In a project's entry, an empty string for a role turns that role off for that project: it reads as unset and does not fall back to the fleet value.

One line in your own words holds the chain or names a different executor for that run. It can follow the path in the invocation (`/spec-cycle docs/specs/TODO/PROJ-1.brief.md hold after the spec`) or arrive as a message while the run is going. Nothing is written to `states.json`.

## Lifecycle loop

`/lifecycle-loop` is the scheduled tick. The installed skill files are the same on every repo and every machine. What differs is the gitignored repo file, the gitignored machine file, and that prefix's entry in the installed `states.json`. Builder and gate come from `executors` in that file, not from the repo file. State ids stay in `states.json`. The tick reads the installed copy, `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/ship-spec/states.json`, not a copy in the target repo.

Run one schedule per repo, on one machine. Two checkouts of the same repo do not share a lock. The tick never deletes a lock it did not acquire in that invocation.

### Local files

`<repo>/.claude/lifecycle-loop.json` holds the dials. The checkout must ignore `.claude/` before the first tick (`git check-ignore` has to succeed). The tick does not edit `.gitignore`. There is no default for a missing key.

Required keys: `tracker_prefix`, `github_repo`, `intake_label`, `needs_operator_label`, `groomed_label`, `pr_label`, `parked_label`, `pr_cap` (integer at least 1), `ask_cap` (integer at least 1), `public` (boolean), `operator_name` (non-empty string), `never_do` (list of strings, may be empty), `test_commands` (non-empty list of `{package, command}`), `default_branch`, `ready_states` (non-empty list of state names), `claim_state`, `review_state`, `post_merge_state`, `schedule_id`, `queue_model`. When `public` is true, `client_names` is required and is a list of strings, which may be empty. Optional: `merge_preconditions`, one shell command.

`pr_cap` counts open pull requests, parked ones included. `queue_model` is the strong model the operator-queue thread is launched on. Nothing checks that model, or its family, at run time. `never_do` adds classes the groomer will not mark ready. It cannot remove the fixed core the skill names.

`pr_cap` and `ask_cap` below are examples you replace. The acceptance repos use 3 for `pr_cap`, because that cap is 3. `ask_cap` 12 is an example only. The state names are examples you replace with names from your tracker. The prefix is `PROJ` and the repo is `example/example`.

```json
{
  "tracker_prefix": "PROJ",
  "github_repo": "example/example",
  "intake_label": "loop-intake",
  "needs_operator_label": "needs-operator",
  "groomed_label": "groomed",
  "pr_label": "loop-pr",
  "parked_label": "parked",
  "pr_cap": 3,
  "ask_cap": 12,
  "public": true,
  "client_names": [],
  "operator_name": "the operator",
  "never_do": [],
  "test_commands": [
    {"package": "example", "command": "python -m unittest discover -s tests -p \"test_*.py\""}
  ],
  "default_branch": "main",
  "ready_states": ["Todo"],
  "claim_state": "In Progress",
  "review_state": "In Review",
  "post_merge_state": "Post-merge Checklists",
  "schedule_id": "lifecycle-loop-proj",
  "queue_model": "the strong model you choose for the second opinion"
}
```

The machine file is `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/lifecycle-loop-host.md`, one per machine, not in a repo. It is one capability-notes file: prose for how this host lists threads, reads a thread, launches a thread, resumes a thread, interrupts a thread, reads the pending-request count, sets a schedule interval, runs a schedule now, lists schedules, and how the tracker lists, retrieves, comments, updates state, and updates labels, and how the pull-request host lists, views, opens a pull request, comments, labels, sets a commit status, merges, and updates a pull request's body (`body update`, which the builder uses when a send-back makes a description line false). Include a shell note where the shell will not load a signed script. No required headings and no admission test. Also give the voice answer-prefix line, the question-prefix line, and the voice log path. A missing file stops the tick. A missing mapping stops only that capability.

The pause file is `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/lifecycle-loop-usage-pause`, one per machine. Every repo on that machine reads it. A body that is one integer unix time in the future rests the build lane. A time in the past leaves the lane open. The tick never deletes the file and never disables a schedule because of it. Grooming and gating do not read it.

The waiting file is `<repo>/.claude/lifecycle-loop-waiting`. The skill writes it while a resting tick is at the pull-request cap or the ask cap, and removes it otherwise. The skill does not place a call because the file exists.

### Cutover

Do this in order. The new tick never reads the old prompt files.

1. Install the skill.
2. Write the repo file.
3. Confirm `git check-ignore -q --no-index -- <repo>/.claude` exits 0. A repo may track a few files under an ignored `.claude/`; the check asks the ignore rules, not the index.
4. Read the tick procedure against the repo's live tracker state before you create the schedule: which tickets sit in the claim and review states, which of them carry the intake label or the needs-operator label, and which open pull requests carry `pr_label`. Tickets that carry neither label are not the loop's and stay untouched.
5. Disable the old schedule.
6. Wait until no thread whose title is the old loop's title is running or waiting.
7. Remove a leftover `lifecycle-loop.lock` directory only while that schedule is stopped.
8. Relabel each open pull request: add `pr_label`. Do this after the old schedule is disabled and before the new schedule is created. Until you add `pr_label`, the new tick does not see that pull request, so it does not gate it or move its ticket. Open pull requests keep the old label until you add `pr_label`.
9. Create the new schedule.

One schedule per repo. Creating the new schedule while the old one is still enabled double-ticks. Removing the lock while a schedule is running drops the claim mutex.

### Missing project

The tick stops, launching nothing and writing nothing in the tracker, when `tracker_prefix` is not a key in the installed `states.json`, when that value has no `states` object, or when a configured state name other than `post_merge_state` is not in that object. The log names the missing prefix or the missing state name. A missing `post_merge_state` is not this failure: a merged pull request that still has an unchecked line moves to Done.

Add the entry from the tracker's state list before the first tick on that prefix. Do not invent a state id. The Plane section above is the same instruction: call the tracker's state-list capability and add the entry. This repository does not ship a new project entry for you.

## Default branch

`/ship-spec` discovers your default branch via `git symbolic-ref refs/remotes/origin/HEAD` (with a `git remote show origin` fallback). Works for `main`, `master`, `trunk`, etc. — no hardcoding required.

## Worktree path

`/ship-spec` cuts a sibling worktree at `<project-root>/../<TICKET-ID>-worktree`. Your primary working tree is never touched. If you want a different convention, fork and adjust Phase 1 step 2 of the skill.
