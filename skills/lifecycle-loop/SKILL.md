---
name: lifecycle-loop
description: "Scheduled tick for one repo: take one labelled ticket to an open, gated, unmerged pull request, and after a merge move the tracker ticket only. The same installed files run on every repo and every machine. A gitignored repo file and a gitignored machine file are what differ. Names capabilities and does not name a host's tools."
user_invocable: true
requires:
  shell: true
  filesystem: [read, write]
  network: true
  subagents: optional
  services: [issue-tracker, vcs-host]
---

# /lifecycle-loop

A tick is one invocation in the target repo's primary checkout. It launches at most one of builder, gate, or groomer, then ends. A label change, a comment, and a state move are not that launch. The operator queue is a separate invocation, not a tick launch.

The same installed files run everywhere. The tick reads the gitignored repo file and the gitignored machine file.

## Invocation

- `/lifecycle-loop` runs one tick.
- `/lifecycle-loop queue` runs the operator queue once, on `queue_model`. It is not a tick.

Anything else prints `Usage: /lifecycle-loop [queue]` and stops with nothing written.

While a tick is working, the schedule interval is 30 minutes. While it is resting, the interval is 3 hours. A tick is resting only when it launched nothing, it changed nothing in the tracker or on the pull-request host, and it found no builder, gate, or groomer thread of this repo running or waiting. A failed tracker or pull-request call is working, so the next tick is soon. Ending sets that interval and changes no other field of the schedule: it does not disable the schedule and it does not replace the prompt.

The tick does not record downtime and does not catch up a missed interval. The scheduler's next fire is the next tick.

## Files

Repo file: `<repo>/.claude/lifecycle-loop.json`. The tick reads the JSON itself. There is no validator script and no default that fills a missing key.

Machine file: `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/lifecycle-loop-host.md`. One per machine, not in a repo. Prose that maps each capability, including a shell note for a command the shell will not load as a signed script. No required headings and no admission test.

Installed states: `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/ship-spec/states.json`. Not the copy in the target repo. `executors` at the top level is the fleet default. A project entry's own `executors` wins for that prefix. Builder and gate come from `executors`, not from the repo file. State ids stay in `states.json`.

Pause file: `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/lifecycle-loop-usage-pause`. One per machine. Every repo on that machine reads it. The tick never deletes it and never disables a schedule because of it. Grooming and gating do not read it.

Waiting file: `<repo>/.claude/lifecycle-loop-waiting`. The skill writes and removes it. Who places a call because the file exists is outside this repo.

Log: `<repo>/.claude/lifecycle-loop.log`. Each tick appends one line and does not read the log back. Nothing in this skill reads that log to file findings. The line is UTC time `YYYY-MM-DDTHH:MM:SSZ`, the tracker prefix, `working` or `resting`, and one clause. No ticket body and no secret.

Lock: `<repo>/.claude/lifecycle-loop.lock/`. The claim mutex. The tracker state move is not the mutex.

Helper: `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/lifecycle-loop/scripts/loop_rules.py`. The tick uses this script for the stop line and the lock. It does not reimplement either.

Prompts, beside this file: `builder.md`, `gate.md`, `groomer.md`, `operator-queue.md`.

Before any write under `<repo>/.claude/`, run `git check-ignore -q --no-index -- <repo>/.claude`. Exit 0 is required. `--no-index` asks the ignore rules alone, so a repo that tracks a few files under an ignored `.claude/` still passes. Any other exit: write nothing, including the log, and the tick's one sentence is `lifecycle-loop: this checkout does not ignore .claude/`. Do not edit `.gitignore`.

## Capabilities

The machine file says how this host performs each of these. A mapping is present when the file says how. If you cannot tell how, the mapping is missing.

- List threads, read a thread, launch a thread, send a message that resumes an existing thread, interrupt a thread, read the pending-request count.
- Set a schedule interval, run a schedule now, list schedules.
- Tracker: list, retrieve, comment, state update, label update.
- Pull-request host: list, view, open, comment, label, commit status, merge, body update. The builder uses `body update` when a send-back makes a pull-request description line false. The tick and the gate do not use `body update`.

A missing machine file: log `machine file missing`, launch nothing, write nothing in the tracker, set the resting interval, release the lock if this tick holds it, and do not write or delete the waiting file.

A capability this tick needs with no mapping: log `host file missing <capability>`, and take that same stop. Do not invent a tool name. `subagents` is optional: when the host has no native subagent tool, the builder prompt does that step inline. The tick's own launches use the launch capability above.

Thread titles start with `lifecycle-loop <tracker_prefix>` so two repos on one machine do not see each other's threads.

- Builder: `lifecycle-loop <tracker_prefix> builder <TICKET-ID>`
- Gate: `lifecycle-loop <tracker_prefix> gate <TICKET-ID> r<N>`
- Groomer: `lifecycle-loop <tracker_prefix> groomer`
- Queue: `lifecycle-loop <tracker_prefix> queue`

The queue thread does not make a tick working and does not trip the running-thread stop. Builder, gate, and groomer threads do.

## Repo file

Required keys:

| Key | Value |
|---|---|
| `tracker_prefix` | non-empty string |
| `github_repo` | non-empty string |
| `intake_label` | non-empty string |
| `needs_operator_label` | non-empty string |
| `groomed_label` | non-empty string |
| `pr_label` | non-empty string |
| `parked_label` | non-empty string |
| `pr_cap` | integer ≥ 1. Parked pulls count toward the open-pull-request cap. Follow the file. |
| `ask_cap` | integer ≥ 1 |
| `public` | boolean |
| `operator_name` | non-empty string. Prompts say "the operator" and use this name only where a sentence would otherwise have no subject. |
| `never_do` | list of strings. It may be empty. It can add classes. It cannot remove the fixed core. |
| `test_commands` | non-empty list of objects with non-empty string `package` and `command` |
| `default_branch` | non-empty string |
| `ready_states` | non-empty list of state names |
| `claim_state` | non-empty state name |
| `review_state` | non-empty state name |
| `post_merge_state` | non-empty state name |
| `schedule_id` | non-empty string. One schedule per repo. |
| `queue_model` | one non-empty string, the model the operator-queue thread is launched on |

When `public` is true, `client_names` is required and is a list of strings, which may be empty. When `public` is false, `client_names` is not required.

Optional: `merge_preconditions`, one non-empty shell command.

A boolean is not an integer. A number with a fractional part is not an integer. A file that cannot be parsed logs `unreadable`. A missing required key, a value of the wrong type, an empty string or empty list where the key must be non-empty, a cap below 1, or `public` true with `client_names` absent, logs that key. Then `stop-quiet`, after the ignore check.

## States and the fixed core

Look up `ready_states`, `claim_state`, `review_state`, and `post_merge_state` by name in the prefix entry's `states` object. For `executors.build` and `executors.gate`, use the prefix entry's value when the prefix entry has that key, otherwise the top-level value. A value that is not a non-empty string is missing; a project value that is present but empty does not fall back to the top-level value. Resolve each value with `${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/spec-cycle/scripts/resolve_model.py`, as its docstring says; its `family:` line is the family, and a value that does not resolve is missing. The tick does not read `spec` or `review`.

A prefix that is not a key, a value with no `states` object, or a configured name other than `post_merge_state` that is not in that object: log the missing prefix or the missing state name, launch nothing, write nothing in the tracker, and `stop`. A missing `post_merge_state` name is not this failure. A merged pull request with an unchecked line then moves to Done.

Do not add a project entry and do not invent a state id.

The fixed core, which `never_do` cannot remove:

- anything that changes what a customer or a caller hears or receives
- stored data: a migration, a delete, a backfill
- secrets
- production infrastructure

The groomer never marks a core ticket ready on its own. The builder stops with `fork` when an unsettled choice would change this list. An intake label on a core ticket is the operator asking for the ticket, not for an unsettled core fork.

## Helpers

```bash
RULES="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/lifecycle-loop/scripts/loop_rules.py"
command -v python3 >/dev/null 2>&1 && python3 -c '' >/dev/null 2>&1 && PY=python3 || PY=python
"$PY" "$RULES" claim-lock <repo>/.claude/lifecycle-loop.lock <owner>
"$PY" "$RULES" release-lock <repo>/.claude/lifecycle-loop.lock <owner>
"$PY" "$RULES" classify-message <<'EOF'
<message>
EOF
```

The owner is this invocation's thread id. `claim-lock` prints `claimed` or `held`. `release-lock` prints `released` or `not-owner`. `classify-message` prints `kind`, a tab, and the reason.

`claimed`: this tick holds the lock. The owner file is written only after the directory is created. `held`: the directory already exists. Append the log clause `overlap: lock held`, write nothing in the tracker, launch nothing, release nothing, and `stop-quiet`. Do not delete the directory. A missing or old owner file is still held. There is no takeover. `not-owner`: do not remove the directory. The tick never deletes a lock it did not acquire in this invocation.

A missing helper script logs `script missing` and takes the missing-machine-file stop.

## Two stops

`stop` is only for a tick that holds the lock. It runs Ending, which releases the lock.

`stop-quiet` does not set the interval, does not write or delete the waiting file, and does not release a lock. It may append the log line only when the ignore check has passed.

## Tracker reads

One tick reads the ready list (tickets in `ready_states`), the claimed list (tickets in `claim_state` that carry `intake_label` or `needs_operator_label`), the review list (tickets in `review_state` that carry either label), the ask list (tickets carrying `needs_operator_label`), and the one ticket it is about to touch, plus the pull-request list for `github_repo`. The groomer adds at most 10 retrieves. No tick iterates repos. No prompt accumulates the log.

Ready count: tickets in a `ready_states` name that carry `intake_label` and do not carry `needs_operator_label`.

The loop's tickets are the ones that carry `intake_label`, or `needs_operator_label` while an ask is open. A ticket in `claim_state` or `review_state` with neither label belongs to someone else: the tick does not read it as claimed, does not move it, does not comment on it, and does not file an ask on it. Every step below that names a ticket in `claim_state` or `review_state` means a ticket from the claimed list or the review list. The ask list is separate: **Ask, re-arm, and hold** applies to every ticket that carries `needs_operator_label`, whatever its state.

Ask count: tickets that carry `needs_operator_label`.

Open-pull count: open pull requests that carry `pr_label`, parked included.

Build priority among ready tickets: urgent, high, medium, low, none, then the lowest sequence id. The sequence id is the integer after the hyphen. Compare integers. A missing priority sorts as none.

## Tick procedure

Do these in order.

1. Read the repo file. A parse failure, a missing required key, a wrong type, or a missed bound is `stop-quiet` after the ignore check. The log says `unreadable` or names the key. Do not claim the lock.
2. Ignore check. Failure is `stop-quiet` with `lifecycle-loop: this checkout does not ignore .claude/` and no log write.
3. Claim the lock. `held` is `stop-quiet` with the log clause `overlap: lock held`.
4. Read the machine file. A missing file, or a capability this tick needs with no mapping, takes the missing-file stop in **Files**.
5. Read `states.json` for the prefix and the configured state names. Failure logs the missing prefix or name and is `stop`. A missing `post_merge_state` name is not this failure.
6. Move each merged ticket, before any launch and before a stop for a running thread. Start from the tickets in `review_state` and `claim_state`, and for each look up a merged pull request that belongs to it; do not page through every merged pull request. The pull request carries `pr_label`, belongs to the ticket by the id test, and the ticket is in `review_state` or `claim_state`. If the body has an unchecked line `- [ ]`, move the ticket to `post_merge_state` when that name is in the project's `states` object, otherwise to Done. If the body has no such line, move the ticket to Done. Comment once, `lifecycle-loop: moved to <state name>`. Keep `pr_label`. Do not touch a worktree, a branch, or the wiki. Do not start `/spec-land` or `/spec-close`. Carry on.
7. Threads of this repo, as **Threads**. A thread that is actually working is `stop`. Stuck threads are interrupted, then the tick carries on.
8. Reconcile before any gate launch. For each ticket in `claim_state` that has an open pull request carrying `pr_label` and belonging to it, move it to `review_state` and comment `lifecycle-loop: pull request open`.
9. Open pull requests with `pr_label` and without `parked_label`, oldest first, plus one addition: a pull request that still has `parked_label`, whose current head has no `lifecycle-loop-gate` status, and that has an active `SEND-BACK:` comment. No other parked pull request enters the set. A round is a comment whose first non-blank line starts with `lifecycle-loop gate r`. A `SEND-BACK:` comment is not a round. A send-back does not reset the round count. The count is the number of those round comments. The gate status is the commit status on the current head for context `lifecycle-loop-gate`.

   A `SEND-BACK:` comment is active for a pull request when it is the newest comment on the ticket that starts with `SEND-BACK:` and whose `Pull request:` line equals that pull request's url, and either its create time is newer than the newest round comment on that pull request or that pull request has no round comment, and the current head sha differs from the sha on the `Head:` line. A comment that names another pull request is not active for this one. While the current sha equals the `Head:` line, the comment is not active and this step does not launch a gate for it. `lifecycle-loop: send-back not delivered` does not start with `SEND-BACK:` and is not a decision. The recorded sha is the sha on the `Head:` line of the newest `SEND-BACK:` comment whose `Pull request:` line equals this pull request's url.

   - No status and an active `SEND-BACK:` comment, including when the parked label is still on: launch the gate at round count + 1 even when that count is already 3 or more. When `executors.build` or `executors.gate` is missing, or the two families are the same, do not launch, leave `parked_label` on, file the same ask as the fewer-than-3 launch, and carry on to step 10. When `parked_label` is on, remove it before the launch, so a later fail that sends is not left parked. If that removal fails, do not launch. That launch is the tick's one launch, then `stop`. The pull request does not jump ahead of an older pull request already in the walk. The fewer-than-3 launch does not also launch this head. The gate comment this launch posts is a round and counts the next time. After it, the `SEND-BACK:` comment is no longer newer than the newest round comment, so the same comment does not authorize a second extra round.
   - No status and fewer than 3 rounds: launch the gate at round count + 1 and `stop`. This launch does not fire for a head whose sha equals the `Head:` line of a `SEND-BACK:` comment that is otherwise the newest for that url. That head waits on the gap rule below, or on the builder. When `executors.build` or `executors.gate` is missing, or the two families are the same, do not launch the gate. File one ask on that ticket unless it already carries `needs_operator_label`. This ask adds the labels and comments the block but leaves the ticket in `review_state`. Launch no gate for the rest of this tick, and carry on to step 10.
   - No status and already 3 rounds, when no `SEND-BACK:` comment is active: add `parked_label` and comment `lifecycle-loop: the head has no gate after three rounds`.
   - A failure status parks only when that ticket's builder thread is not running, not waiting, and not queued: add `parked_label` and comment `lifecycle-loop: the builder did not push a fix`. If the builder thread is in one of those states, `stop` and do not park.
   - Send-back gap, and no other failure rule: it applies when the current head is still the recorded sha, the builder thread is not running, not waiting, and not queued, and a `SEND-BACK:` comment for this pull request names that sha. The comment's age is measured from its create time to the tick's start. The bound is 30 minutes, the same bound a stuck running thread uses and the same length as the working interval. While the comment is younger than 30 minutes and the parked label is off: do not add the parked label, do not launch a gate, do not comment `lifecycle-loop: the builder did not push a fix`, and do not apply the failure-status park above or the success-status relabel below. Log `send-back waiting on the builder` and `stop` as working. Ending sets the 30-minute interval even though this tick launched nothing and changed nothing. This wait is the exception to the resting rule, so the next tick is the working interval rather than the resting one. Do not compare the thread's update time with the comment. The queue's resume send is not evidence that the builder finished. When the comment is 30 minutes old or older and the sha is still the recorded sha, add the parked label if it is missing and comment `lifecycle-loop: the builder did not push a fix`. Do not launch a gate for that sha. That timeout is this sha's failure-status park, so do not comment it a second time. A parked pull request whose sha is still the recorded sha stays parked.
   - A success status with the parked label missing: add `parked_label`.
   - Walk oldest first. Parking is not a launch. The first launch is the tick's one launch, then `stop`.
10. A ticket still in `claim_state`: run **Pull-request identity**, then classify the builder thread's last message and act on **Result kinds**. Carry on. Do not leave a `pr` result in `claim_state`.
11. Re-arm `ANSWER:` and apply `HOLD:` as **Ask, re-arm, and hold**. When both are newer than the newest `OPERATOR ASK:`, apply only the newer one.
12. Build, unless the pause file says the lane is resting, or open `pr_label` pulls are at or above `pr_cap`, or the ready count is 0. Otherwise pick the ready ticket, comment `lifecycle-loop: started (was <state name>)` before the move, move it to `claim_state` only while this tick holds the lock and only after a fresh read still shows a `ready_states` name, launch the builder, and `stop`. If the comment or the move fails, do not launch. A failed call is working: `stop`. Claim at most one ticket. If the fresh read shows the ticket left the ready state, do not claim it; pick the next candidate or continue.
13. Groom when the ready count is below 3, the ask count is below `ask_cap`, and this tick launched nothing. The floor of 3 is fixed. No unsorted ticket (no `intake_label`, `needs_operator_label`, or `groomed_label`, and in a ready state): log `backlog fully sorted` and `stop`. Otherwise launch the groomer and `stop`.

A tick that still holds the lock when the procedure finishes `stop`s. That covers a pass that launched nothing and did not groom.

A failed tracker or pull-request call: do not invent success, do not launch, log a clause that names the capability, and `stop` as working.

## Ending

Set the interval from the working or resting rule. Write or delete the waiting file from **Caps, pause, and the waiting file**. Append the one log line. Release the lock if this tick owns it. `release-lock` returns `not-owner` when it does not: do not remove the directory.

The tick's final message is one or two sentences: what this tick did, and, when resting, what it waits for.

On the missing-machine-file stop and a states-entry stop that did not list pull requests and asks: set the resting interval, append the log, release the lock if this tick owns it, and do not write or delete the waiting file.

## Result kinds

Classify the builder thread's last message with `classify-message`. The script walks lines from the bottom, strips up to three leading spaces and one leading `> `, and treats fences as ordinary lines. The later result line wins. The tick summary includes the reason. Do not infer a usage limit from other prose.

| Kind | Action |
|---|---|
| `pr` | Add `pr_label` if it is missing. A belonging open pull request is in `review_state` (reconcile). A belonging merged one was moved in step 6. If none belongs, file an ask and move the ticket out of `claim_state`. Do not leave this result in `claim_state`. |
| `usage-limit` | Write the pause file. The body is one integer: three hours ahead (10800 seconds from the tick's start), or a future unix time the result line names after `until:`. If that time is missing or not in the future, use three hours ahead. Move the ticket back to the earlier state, keep `intake_label`, and comment `lifecycle-loop: usage pause until <unix>`. Never delete the pause file. |
| `spec-cycle-stop` | File an ask. A later tick does not launch a builder for it on its own. |
| `skill-stop` | File an ask. |
| `env-retry` | The class is the word after `STOPPED` (`denied` or `blocked`). If the ticket has no comment that starts with `lifecycle-loop: retry`, comment `lifecycle-loop: retry 1 after <class> — <why>`, move it back to the earlier state, and keep `intake_label`. The next stop of that ticket is an ask. |
| `ask` | File an ask. No result line is an ask, not a pause and not a retry. |

`spec-cycle-stop` covers an `UNATTENDED STOP:` whose skill token is `spec-cycle`, and `LOOP RESULT: STOPPED spec-red`. Any other skill token on `UNATTENDED STOP:` is `skill-stop`. The token is the field between ` · ` separators. `STOPPED denied` or `STOPPED blocked` whose reason contains the token `environment:` is `env-retry`. Without that token those classes are `ask`. Any other `STOPPED` is `ask`. `LOOP RESULT: PR <url>` with a non-empty url is `pr`.

The earlier state is the state name inside the newest comment `lifecycle-loop: started (was <state name>)`.

## Ask, re-arm, and hold

An ask adds `needs_operator_label`, removes `intake_label`, moves the ticket back to the earlier state, and comments an `OPERATOR ASK:` block. A ticket that already carries `needs_operator_label` gets no second ask. If no started comment matches, do not invent a state: leave the state, still apply the labels and the comment, and log `missing started state`.

The block, in the groomer, the tick, and the queue. The part above `Detail:` uses no ticket id as a name.

```text
OPERATOR ASK: <question>
Situation: <what is true>
Options: <the real options>
Recommendation: <one option and why>
What waits: <what does not proceed>
What the answer unblocks: <what the answer lets the loop do>
Detail:
<ticket id and the rest>
```

A comment starts with `ANSWER:`, `HOLD:`, `OPERATOR ASK:`, or `SEND-BACK:` only when the text, after leading whitespace, starts with that token. A mention later in the comment does not count.

An `ANSWER:` comment newer than the newest `OPERATOR ASK:` puts `intake_label` back, removes `needs_operator_label`, and comments `lifecycle-loop: re-armed on the operator's answer`. Only `ANSWER:` re-arms. `SEND-BACK:` does not re-arm, does not hold, and does not change which of `ANSWER:` or `HOLD:` applies. The tick does not edit the brief. The builder folds the answer on its next launch.

A `HOLD:` comment removes `needs_operator_label`, keeps `groomed_label`, does not add `intake_label`, and comments `lifecycle-loop: held off the loop`. Only `HOLD:` holds.

When both are newer than that ask, only the newer of the two applies.

## Threads

List threads and keep builder, gate, and groomer titles for this `tracker_prefix`.

Stuck, including when status is still running: the update time is 30 minutes or more behind the tick's start, and the pending-request count is 1 or more. Read the count. Do not answer the prompt. Interrupt the thread. Then a builder is an ask, a gate is parked with `parked_label` and a pull-request comment `lifecycle-loop: gate stuck on <prompt>`, and a groomer is nothing further.

A thread whose status is waiting and whose update time is 60 minutes or more behind the start is the same kind of stuck. 60 minutes is the pin for the waiting case, so a short wait does not become an ask. A waiting thread younger than 60 minutes ends the tick with no launch (`stop`).

A thread that is running, waiting, or queued, and is not stuck, is actually working: `stop`.

Interrupt every stuck thread first. If a non-stuck working thread remains, `stop`. If the only threads were stuck, carry on.

## Caps, pause, and the waiting file

Read the pause file at the build step only.

- Missing file: the build lane is open.
- The trimmed body is one integer unix time in the future: the lane is resting.
- That integer is in the past, or equal to now: the lane is open. Do not delete the file.
- Any other body: the lane is resting and the log clause is `usage pause file unreadable`. Do not delete the file.

The waiting file exists only while a resting tick is at the pull-request cap or the ask cap (`pr_cap` or `ask_cap`, greater or equal). The body is three lines:

```text
since=<UTC YYYY-MM-DDTHH:MM:SSZ>
prs=<n>
asks=<n>
```

An existing file is left as it is, so `since` stays, including when the body is partial. Every other tick that has read the pull-request list and the ask list deletes it. A tick that launched a groomer or a gate is not resting, so it does not leave the file.

## Pull-request identity

The first id in a string is the first match of `(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*-[0-9]+`, uppercased. A pull request belongs to a ticket only when the first id in the branch and the first id in the title both equal that ticket id. `PROJ-11` does not own a branch whose id is `PROJ-116`.

For a ticket still in `claim_state`, an open pull request with `pr_label` fails the id test when it does not belong to that ticket and either the branch id differs from the title id, or either id equals the ticket id. Failing the id test files an ask in this tick and moves the ticket out of `claim_state` the same way as any other ask. The pull request stays open.

## Launches

Read the prompt beside this file, substitute every `{{TOKEN}}` once, and launch that text as the whole message. Do not rescan a value that contains braces.

`{{ID}}` `{{TITLE}}` `{{PRIORITY}}` `{{BODY}}` `{{COMMENTS}}` (oldest first, create time then body) `{{SPEC_PATH}}` `docs/specs/TODO/<TICKET-ID>.spec.md` `{{BRIEF_PATH}}` `docs/specs/TODO/<TICKET-ID>.brief.md` `{{WORKTREE_PATH}}` the sibling `<project-root>/../<TICKET-ID>-worktree` `{{TEST_COMMANDS}}` one `package — command` line each `{{OPERATOR_NAME}}` `{{DEFAULT_BRANCH}}` `{{PR_LABEL}}` `{{PARKED_LABEL}}` `{{PUBLIC}}` `true` or `false` `{{CLIENT_NAMES}}` comma-separated, or `(none)` `{{NEVER_DO}}` one class per line, or `(none)` `{{GITHUB_REPO}}` `{{TRACKER_PREFIX}}` `{{INTAKE_LABEL}}` `{{NEEDS_OPERATOR_LABEL}}` `{{GROOMED_LABEL}}` `{{READY_STATES}}` in file order `{{READY_COUNT}}` `{{ASK_COUNT}}` `{{ASK_CAP}}` `{{ROUND}}` `{{HEAD_SHA}}` `{{BUILDER_THREAD}}` `{{PR_URL}}` `{{SCHEDULE_ID}}` `{{POST_MERGE_STATE}}` `{{MERGE_PRECONDITIONS}}` the command, or `absent`.

Launch the builder as the build executor and the gate as the gate executor, using the launch capability and the resolved model and effort. With `executors.build` missing, claim nothing: file the ask on the ticket step 12 picked and carry on. Launch the groomer with the launch capability and do not hand it to another provider. The gate's later findings go to the existing builder thread with the resume capability. The gate does not launch a thread.

The builder opens the pull request with `pr_label` already on it.

## Operator queue

`/lifecycle-loop queue` reads this repo's file only. It does not read another repo's file, does not take the claim lock, and does not launch a builder, a gate, or a groomer. When this session is not already the queue thread, list this repo's threads first. If a thread titled `lifecycle-loop <tracker_prefix> queue` exists, send the request to it with the resume capability and stop. Otherwise launch one thread on `queue_model` titled `lifecycle-loop <tracker_prefix> queue` with the filled `operator-queue.md` as its whole message, then stop. When this session is that thread, follow the prompt here and do not launch a second queue thread.

A reply that merged, answered, held, closed, or sent a pull request back sets `schedule_id` back to 30 minutes and runs that schedule once, unless the operator has disabled it, in which case leave it off and say so. Sent a pull request back means the queue's send-back wake step succeeded for at least one item. A not-delivered item, a comment that failed, a failed status post, and a failed label removal do not by themselves wake the tick. One reply wakes at most once.

## What a tick never does

- Merge, close, or force-push. The queue merges only from an operator reply.
- Start `/spec-land` or `/spec-close`, or edit the wiki, a worktree, or a branch after a merge.
- Dispatch a second thread in the same tick, or a thread for another repo.
- Delete the pause file, delete a lock it did not acquire, or take over a lock.
- Edit `.gitignore`, `states.json`, or another lifecycle skill.
- Read the tick log back, or write a secret or a ticket body into the log.
