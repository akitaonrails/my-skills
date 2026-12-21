# simplify/

## Responsibility

- Provide a language-agnostic, behavior-preserving refactoring skill contract that constrains code cleanup to clarity-focused, low-risk changes.
- Define explicit quality gates (understand-before-edit, behavior parity, command–query separation, signature/naming hygiene, incremental simplification, and scoped diffs) for any simplification task.
- Ship only declarative skill metadata (`SKILL.md`, `README.md`, `codemap.md`); no runtime scripts or local state live in this directory.

## Design

- Contract layer (`SKILL.md`):
  - Five core principles (preserve behavior, follow project conventions, clarity over cleverness, maintain balance, scope to what changed).
  - Step-by-step process including concrete clean-code signals (deep nesting, mixed abstraction levels, hidden side effects / CQS violations, boolean flags & `>3` loose parameters, placeholder names, comment smells, and balanced literal extraction).
  - Language & idiom balance and final verification checklist.
- Documentation layer (`README.md`): records intent, upstream provenance (Addy Osmani's `agent-skills` + Marko Anastasov's `clean-code-skill`), and symlink layout across harnesses.
