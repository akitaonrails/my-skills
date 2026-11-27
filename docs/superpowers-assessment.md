# Assessment of `obra/superpowers`

- **Assessed upstream:** [obra/superpowers](https://github.com/obra/superpowers) `v7.0.2` (`22f0b46`, 2026-11-03)
- **Date:** 2026-11-27
- **Scope:** Non-interactive engineering workflows — PR management, issue management, security audits, release practices, subagent orchestration, worktrees, verification, and skill authoring. Interactive/bootstrap skills (`brainstorming`, `writing-plans`, `using-superpowers`, `executing-plans`) were deliberately excluded.

## Summary

On maintainer-grade workflows (**PR auditing, issue triage, security audits, and release management**), `my-skills` is already substantially ahead of `superpowers`. `superpowers` is primarily an author-side feature-delivery methodology (brainstorm → plan → TDD → subagent loop → open PR) and has no dedicated security audit, issue triage, hostile-change/supply-chain PR audit, or release skill.

What `superpowers` *does* contribute is a set of sharp, battle-tested **tactical mechanics** (reviewer-subagent guards, compaction-resilient orchestration ledgers, version-drift auditing, worktree safety checks, and empirical skill-authoring guidance), which were selectively adopted into `my-skills` in commit `49301ca`.

## Domain Comparison

| Domain | `superpowers` | `my-skills` | Outcome |
| --- | --- | --- | --- |
| **PR management** | `requesting-code-review`, `receiving-code-review`, `finishing-a-development-branch`, PR template | `pr-audit`, `pr-post-audit`, `github-resolution`, `pr-bump` | Author-side only in `superpowers` (no trust boundary, hostile-change gate, supply-chain review, claim ledger, or carry-through rule). Adopted small reviewer and reply mechanics. |
| **Issues management** | None (only `diagnosing-superpowers/references/github-issues.md` for filing bug reports against superpowers) | `iss-audit` | Nothing to adopt; `iss-audit` already covers advisories/alerts inventory, untrusted-data boundaries, safe reproduction, regression-history checks, and a closed true-blocker list. |
| **Security audits** | None (single bullet in `code-reviewer.md`) | `security-audit` | Nothing to adopt; `security-audit` already covers threat modeling, binary triage, GitHub security alerts, adversarial refutation, and `needs-validation` discipline. |
| **Release practices** | No release skill; repo utility `scripts/bump-version.sh` | `release` | Adopted the post-bump repo-wide grep for the previous version string and safer worktree cleanup. |
| **Orchestration & worktrees** | `subagent-driven-development`, `using-git-worktrees`, `systematic-debugging`, `verification-before-completion` | `deepwork`, `worktrees`, `verification-planning` | Adopted pre-flight conflict table, file-path handoff, 3-attempt escalation/architectural breaker, `Ruling:` ledger, submodule guard, and fresh-evidence completion gate. |

## Adopted into `my-skills`

- **[release/SKILL.md](../release/SKILL.md)**: Post-bump grep for the *previous* version string to catch forgotten hardcoded references (inspired by `scripts/bump-version.sh --audit`); safer worktree removal (inspect/confirm before `--force` when dirty); trigger-focused frontmatter description.
- **[pr-audit/SKILL.md](../pr-audit/SKILL.md)**: Optional `Declined to judge` section so out-of-scope concerns aren't silently dropped; inline GitHub review-thread reply API (`gh api .../pulls/{pr}/comments/{id}/replies`); subagent reviewer guards (no pre-judging findings, no nested subagents).
- **[pr-post-audit/SKILL.md](../pr-post-audit/SKILL.md)** & **[post-refactor/SKILL.md](../post-refactor/SKILL.md)**: Same compact reviewer-subagent guards (file/range handoff, no pre-judging, one-line out-of-scope list, no nested subagents).
- **[github-resolution/SKILL.md](../github-resolution/SKILL.md)**: 3-fix architectural breaker (stop after 3 failed attempts on the same bug and re-examine the design/boundary); trigger-focused description; aligned `pr-post-audit` timing (after local commits, before `git push`) and `Left open` blocker categories with `pr-audit` and `iss-audit`.
- **[deepwork/SKILL.md](../deepwork/SKILL.md)**: Pre-flight conflict table for shared files/interfaces; file-path handoff and reviewer guards; 3-attempt fix-loop escalation to a fresh worker or stronger model; `Ruling: <decision> — <why> — <cost if wrong>` ledger entries surfaced in the final summary.
- **[worktrees/SKILL.md](../worktrees/SKILL.md)**: Existing-isolation (`GIT_DIR != GIT_COMMON`) + submodule (`git rev-parse --show-superproject-working-tree`) pre-flight guard to avoid nesting worktrees while still treating submodules as normal repos.
- **[verification-planning/SKILL.md](../verification-planning/SKILL.md)**: Fresh-evidence completion gate (never claim pass/fixed without fresh verification output from the current tree and inspected subagent diffs).

## Skill-Authoring Takeaways (from `writing-skills`)

Not turned into a separate skill, kept as reference for maintaining `my-skills`:

- **Match form to failure:** Prohibitions + rationalization tables work for *discipline* failures (skipping a rule under pressure), but backfire on *output-shaping* problems — use a positive recipe/contract instead, and avoid nuance clauses ("don't X unless it matters") that reopen negotiation.
- **Trigger-only descriptions:** Keep YAML `description` focused on *when* to invoke the skill rather than summarizing the full workflow, so agents load `SKILL.md` instead of acting on the summary.
- **Invoke bundled scripts via interpreter:** Call `bash scripts/...` or `python3 scripts/...` rather than bare paths in case executable bits are stripped.

## Deliberately Skipped

- **`brainstorming`, `writing-plans`, `using-superpowers`, `executing-plans`**: Interactive hand-holding and harness bootstrap machinery.
- **`test-driven-development`**: Dogmatic "delete any code written before tests" rule; `pr-audit`, `iss-audit`, and `github-resolution` already enforce the pragmatic equivalent (every behavior change needs a regression test that fails without the fix and passes with it).
- **`diagnosing-superpowers`**: Superpowers-specific session transcript forensics.
