---
name: local-qwen
description: Use when the user prepends `/local-qwen`, `$local-qwen`, or `use local-qwen:` (or asks to delegate implementation/coding loops to the local 5090 LLM — Muse Glimmer 1.5 / Qwen4) alongside multi-ticket maintainer workflows (`pr-audit`, `iss-audit`, `github-resolution`, `post-refactor`, `deepwork`) or multi-step coding tasks in Claude Code, Codex, or Antigravity.
---

# Local Qwen4 Delegation Modifier (`local-qwen`)

This skill modifies **how** you execute the rest of the user's request — it does
not replace domain skills like `pr-audit`, `iss-audit`, `github-resolution`,
`security-audit`, or `post-refactor`. Load and follow every requested domain
skill normally, while applying the division of labor below.

You are the commercial deep-thinking **Orchestrator and Reviewer** (Opus/Fable,
Codex/Sol/Astra, Antigravity/Neon/Carbon). Local **`Muse Glimmer 1.5` (`30B`
dense `NVFP4` + `DFlash-2` on Basalt `v0.10-dev`)** (`512K` `int8` KV,
`297–343 tok/s` / `437 tok/s` peak, $0 marginal token cost — upgraded from
`Qwen4-35B-A3B`) runs on the RTX 5090 behind `http://127.0.0.1:8080/v1` via
`~/.agents/skills/local-qwen/scripts/delegate_qwen.py`.

The local 5090 worker excels at **bounded coding, multi-file subsystem slices,
and test-runner loops** (`100.0` [`99.96`] on `benchmark-v3`, `2.05–4.4×` faster
than Qwen4), while frontier models stay sharper on **open-ended multi-ticket
maintainer triage**, ambiguous product priorities, untrusted contributor diffs,
and cross-branch release coordination. Keep global state, priorities, and trust
decisions in your own head; hand the local worker one well-scoped Work Order at
a time.

## 0. Preflight Once at Session Start

Before planning delegation, run a 1-second preflight check (this does not wake a
sleeping model):

```bash
python3 ~/.agents/skills/local-qwen/scripts/delegate_qwen.py --preflight
```

If it prints `UNAVAILABLE` (container stopped or running on a machine without
the 5090 endpoint), note that briefly and execute the user's request directly
without retrying local delegation.

## 1. Audit & Judgment Firewall (Never Economize Here)

Do **not** reduce thoroughness during planning, `pr-audit`, `iss-audit`, or
`security-audit` in order to save tokens:

- Inspect untrusted PR/issue bodies and `git diff BASE...HEAD` yourself before
  executing untrusted code or handing a branch to Qwen4.
- Perform full claim verification, hostile-change gates, sibling/class-bug
  checks, cross-ticket deduplication, and branch routing (`main` vs `release/*`)
  at 100% normal rigor.
- **Route audit polish to Qwen4 instead of dropping it:** when an audit uncovers
  a `[BLOCKING]` or `[SHOULD-FIX]` gap — such as a missing adversarial/control
  assertion on a security-boundary test, an unpatched sibling call site, or
  stale docs — do not skip the polish; send Qwen4 a Work Order to add and verify
  that maintainer follow-up commit.

## 2. ROI Gate: Where to Use Qwen4 vs. Where Not To

Delegate **only** where multi-turn file reads, code/test writing, and test/lint
iterations burn commercial context and output tokens (measured at `-38%` to
`-65%` commercial cost/quota and `-26%+` peak orchestrator context):

### DELEGATE to `delegate_qwen.py` (High Measured Gain)
1. **Standalone issue fixes & bounded feature slices:** writing production code
   + failing-first regression tests + iterating against `cargo`, `pytest`,
   `go test`, `npm test`, `fmt`, and `clippy`/linters until green.
2. **PR adjustments & `[SHOULD-FIX]` follow-up commits:** applying an audited PR
   that requires code fixes, sibling call-site sweeps, stronger regression/control
   tests, or non-trivial doc updates + test verification.
3. **Non-trivial branch backports / conflict adaptation:** porting a commit onto
   a diverged release branch where surrounding code differs and requires compile
   and test verification.
4. **Mechanical multi-file refactors or test-suite additions** expected to take
   `>=3` edit/compile/test cycles or `>15` lines of new code/tests.

Replace paid commercial coding subagents (`Task` / `fixer` implementation lanes)
with `delegate_qwen.py` for all four cases above.

### DO NOT DELEGATE (Handle Directly Yourself — Delegating Loses Tokens & Time)
1. **Zero-code-edit "merge-as-is" PRs:** when a contributor PR passes audit
   unchanged, run `git merge` (plus trivial `CHANGELOG.md` keep-both conflict
   resolution) and its quick check yourself. Writing a 500-token Work Order and
   spinning up a worker costs more commercial tokens than merging directly.
2. **Tiny `<15`-line single-file edits** when you already have the exact lines
   in context and no compile-debug loop is expected.
3. **Untrusted input inspection, architecture/product decisions, final
   cross-commit gates (`pr-post-audit`), and all remote actions** (`git push`,
   `gh pr merge/comment/close`, `gh issue close/comment`, releases).

## 3. How to Write High-Signal Work Orders (Without Doing the Work Twice)

Once your audit or diagnosis identifies the root cause, target branch, and
affected files/functions:

- Stop reading entire multi-thousand-line files or pre-writing the exact patch
  yourself — let Qwen4 read surrounding helpers, edit, and debug compiler/test
  output locally.
- Dispatch **one Work Order at a time** via `--stdin` heredoc (one `Bash` call,
  no temporary spec file needed). The RTX 5090 `llama-server` runs `--parallel 1`
  for 380K context, and `delegate_qwen.py` enforces an exclusive `flock` — never
  fan out parallel local workers:

```bash
python3 ~/.agents/skills/local-qwen/scripts/delegate_qwen.py \
  --cwd "$PWD" \
  --task-id "issue-2890" \
  --timeout 900 \
  --stdin <<'EOF'
Target branch: `main` (already checked out, or instruct exact `git checkout` / `git merge` step).
Goal: <1-2 sentences stating the exact root cause / PR adjustment and required outcome>.

Required changes:
1. In `<path/to/file>` around `<symbol>`: <exact invariant, edge cases, and any sibling sites to sweep>.
2. Tests: add/update `<test_name>` in `<path>` verifying <failing case + positive control>.
3. Docs / CHANGELOG: <exact file/section to update, or "none (internal/test-only)">.
4. Verification: run `<focused test command>`, `<formatter check>`, and `<linter/clippy check with any pinned toolchain note>`. Confirm zero new failures vs baseline.
5. Commit: stage only intended files and commit with `<type(scope): summary (Fixes #NNN)>` (never push).
EOF
```

- Default model is `basalt-5090/muse-glimmer-1.5-30b-nvfp4` (`512K` `int8` KV,
  `4` continuous-batching slots, parallel tool-call grammar, `1800 s`
  idle-unload); for ultra-long single-repo or huge-log Work Orders up to `1M`
  tokens, pass `--model basalt-5090/muse-glimmer-1.5-30b-1m` (`1,048,576`
  `nvfp4` KV).

## 4. Mandatory Reviewer Sign-Off After Every Worker Call

`delegate_qwen.py` returns a compact `<2.2k`-character digest plus `git status`
and `git log -n 2` so your context stays small. Before moving to the next
ticket:

1. Run `git show <commit>` (or `git diff`) and review every hunk yourself
   against the Hard Quality Bar (no slop, test genuinely bites on the bug, no
   weakened boundaries, clean formatting).
2. If only a `<5`-line tweak is needed, edit and `git commit --amend` directly.
   If deeper compile/test rework is needed, re-invoke `delegate_qwen.py` with
   `--resume-session <session_id>` so Qwen4 reuses its warm KV prefix cache.
3. At the end of the batch, run your final cross-commit review / full project
   gate and execute any user-requested `git push` or `gh` closures yourself.
