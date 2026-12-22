# Vigil Skills

Cross-machine skills and subagents for Claude Code. A Plane.so-aware brief → spec → review → (optional tickets) → ship → close workflow with a bounded design interview and parallel reviewers, plus a CodeRabbit triage handler.

## What's here

### Skills

- **`/spec-brief <TICKET-ID>`** — Produce the brief `/spec-cycle` consumes. Resolves the ticket, and the read includes the ticket's comments (tracker optional — degrades to conversation), grounds against your repo and wiki, runs a bounded design interview (three rounds, seven items each, fenced to decisions that change the brief), runs or explicitly skips a fresh-context cross-model doubt pass on the draft, confirms, then writes `docs/specs/TODO/<TICKET-ID>.brief.md`.
- **`/spec-cycle <brief-path> [--attest "<reason>" | [--full] [--unattended]]`** — Author a spec from a brief, then run a parallel review loop (correctness / edge-cases / repo-conventions, plus an optional scalability lens) until findings clean or `round_cap` passes complete (2 for `small`, 4 otherwise). Authors live-verify runtime claims, and each dispatched round carries a ground-truth ledger sampled by correctness. Halts at a session boundary with a structural drift-check checklist before any implementation. Records its verdict at `docs/specs/TODO/<TICKET-ID>.reviews/verdict.md`; `--attest` records a green verdict reached by hand; `--full` forces a full review on a re-run. A green NEXT may recommend `/spec-tickets`. Pair with `/ship-spec`.
- **`/spec-tickets <spec-path> [--unattended]`** *(optional)* — Invoking it files verifiable pieces with blocking edges as children of the spec's ticket, after its draft checks pass. A one-piece spec files nothing and points at `/ship-spec`. Any existing child of the parent, or a matching local `<PARENT-ID>.ticket-*.md` file, stops it; split the spec by hand when those children are unrelated. The dependency graph lives in the tracker (blocked-by relations, or a `Blocked by` section), or in one local file per piece when no tracker is connected. Red halts; any other verdict is recorded and filing continues, except in a chain-started run, which files only on green.
- **`/ship-spec <spec-path> [--build-only | --from-review <worktree-path>] [--unattended]`** — Take a green-lit spec through implementation, test gate, PR, and Plane update. Cuts an isolated git worktree from your default branch (your primary working tree is never touched), implements + tests in a tight loop, captures test output for the PR audit trail, and pushes a PR. Reads the spec's verdict marker in preflight: green passes, red halts, anything else warns and continues with an unchecked PR-body line. An optional pre-commit review gate runs when the project declares a review command.
- **`/spec-land <PR-number | PR-URL | spec-path>`** — After the PR merges, confirm the landed code matches the recorded head and patch-id, move the Plane ticket, write the wiki merge line and filemap delta, and clean up the worktree and branch. A verified match lands with no second reply, and a land that finishes clean starts `/spec-close`. Never merges and never commits.
- **`/spec-close <spec-path | TICKET-ID | docs/specs/TODO/<TICKET-ID>/>`** — After `/spec-land`, close the spec in one pass: reconcile it against shipped code, propose wiki entries, archive artifacts from `TODO/` to `DONE/<TICKET-ID>/`, and prepend the wiki's `log.md` entry. A ticket with artifacts but no spec gets an archive-only close. Plane state gates full vs. partial close.
- **`/grill-me <topic>`** — Ad-hoc bounded interview on a plan, decision, or idea. Same design-tree interview `/spec-brief` runs, with no lifecycle artifact — the summary is the deliverable.
- **`/review-pr [<num>]`** — Process one round of CodeRabbit review findings on a GitHub PR. Triages by severity, fixes real issues, pushes, posts per-thread replies, and leaves threads for CodeRabbit to resolve.
- **`/key-rotation`** — Guide a credential-exposure response. The operator performs every provider action. The skill keeps a gitignored record of names and dispositions and never prints or stores a secret value.

- **`/design-loop <surfaces>`** — Redesign a user interface through a designer/reviewer loop. The agent designs in an isolated working copy on synthetic data and proves each round with screenshots and scripted browser checks; an outside reviewer in a fresh context scores design, usability and conventions without being told the target; the loop exits when every score reaches it (default 8 of 10) on the build that will ship. Bundles a reviewer brief template, the score schema, harness guidance, and a stdlib gate script.

**Executors.** `skills/ship-spec/states.json` can name a builder, a gate, a spec author and reviewers under `executors`. A value is a model line, resolved to one exact id. With a builder set, a green spec carries on through `/spec-tickets` and `/ship-spec` to an open PR without stopping between stages; remove the key to get the stage-by-stage stops back. See `docs/customizing.md`.

`grilling` is the model-invocable interview primitive behind `/grill-me`, `/spec-brief`, and `/spec-cycle`'s red-halt option 4 — not a slash command.

### Subagents

The `spec-cycle` skill dispatches its reviewers in parallel — three by default, plus an optional fourth when the brief declares scale:

- **`spec-reviewer-correctness`** — Does the spec actually solve the brief's problem? Verifies every claim about current code by reading the actual files.
- **`spec-reviewer-edge-cases`** — Empty/null/zero-length inputs, concurrency, external-system failures, runtime preconditions, observability/tripwire requirements.
- **`spec-reviewer-conventions`** — Repo conventions (CLAUDE.md), prior decisions (your wiki, if any), premature abstractions, reuse vs. duplicate, unneeded backwards-compat.
- **`spec-reviewer-scalability`** *(optional — only when the brief declares scale a factor)* — Does the design hold at the brief's declared target N? Batching, algorithmic complexity, unbounded accumulation, per-instance state collision, uncapped fan-out, cost/latency/token budget.

## Install

```bash
git clone https://github.com/<your-username>/vigil-skills.git
cd vigil-skills
python sync.py install
```

This copies repo content into `~/.claude/skills/` and `~/.claude/agents/`. Files in those directories that aren't in this repo (e.g., third-party skills installed separately) are preserved by default.

## Sync workflow

| Command | Direction | Use case |
|---------|-----------|----------|
| `python sync.py install` (or `pull`) | repo → `~/.claude/` | Daily driver after `git pull`. |
| `python sync.py push` | `~/.claude/` → repo | When you've edited a skill in place and want to commit back. Only touches files already tracked in the repo. |
| `python sync.py status` | (none, diff only) | Show what differs between repo and `~/.claude/`. |

Flags: `--dry-run`, `--verbose`, `--prune` (install only — deletes files in `~/.claude/` not in repo, off by default), `--claude-dir <path>` (overrides `$CLAUDE_CONFIG_DIR` / `~/.claude`).

## Customizing for your project

These skills delegate project-specific rules (test commands, await guardrails, lint conventions) to your project's `CLAUDE.md` or `AGENTS.md`. The skills read them during preflight and respect what's there. See [`docs/customizing.md`](docs/customizing.md) for which file each key is read from.

## Cross-harness portability

Skills are authored once as Claude Code `SKILL.md` and meant to run on any harness in the fleet. [`docs/portability-contract.md`](docs/portability-contract.md) defines what makes a skill portable — the canonical source format, the portable frontmatter subset, the `requires:` capability declaration, the intent-over-implementation rule, and the behavioral-parity definition. It is the contract every cross-harness item targets.

[`docs/authoring-portable-skills.md`](docs/authoring-portable-skills.md) turns that contract into day-to-day authoring discipline, and `lint.py` mechanically guards it (`python lint.py` warn-only; `python lint.py --strict` to gate). Run it before committing a new or changed skill.

The engine that emits these canonical `SKILL.md` sources as per-harness packages is owned and kept in a separate repo — [`vigil-converter`](https://github.com/ziomancer/vigil-converter) (Bun/TypeScript, deliberately outside this stdlib-only tree). It is the converter every per-harness adapter builds on (VHS-19).

## Requirements

- **Python 3.8+** for `sync.py` (stdlib only — no pip install).
- **Claude Code** — skills and subagents are Claude Code features.
- For `/ship-spec` and `/spec-close`: a Plane.so workspace with the Plane MCP connector, and `gh` CLI authenticated. `/spec-close`'s wiki half additionally needs a wiki checkout.
- For `/spec-land`: `gh` CLI authenticated. Plane is optional; without it, spec-land prints the manual ticket steps.
- For `/spec-brief` and `/grill-me`: no external services required — `/spec-brief` reads the ticket, including its comments, through the issue tracker when present and degrades to conversation when not. Both need a harness that can dispatch a read-restricted subagent. `/spec-brief`'s doubt pass also needs a session-available, fresh-context mechanism that itself states a different model family or provider and offers the narrowest read-restricted agent class or a read-only sandbox mode; a shell or installed-skill bridge counts when it meets the same checks. Without one, the pass degrades by tier: `small` and `big` skip and record it, `irreversible` halts.
- For `/spec-tickets`: invoking it files; the tracker is optional (local files only when no issue-tracker integration is connected); `gh` is not required. A one-piece spec files nothing.
- For `/review-pr`: `gh` CLI authenticated, CodeRabbit configured on your repo.

## License

MIT — see [LICENSE](LICENSE).
