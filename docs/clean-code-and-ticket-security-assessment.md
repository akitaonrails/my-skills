# Assessment of `markoa/clean-code` & Maintainer Ticket-Security Hardening

- **Assessed upstream:** [clawhub.ai/markoa/skills/clean-code](https://clawhub.ai/markoa/skills/clean-code) (`v0.1.0`, MIT-0, identical to [markoa/clean-code-skill](https://github.com/markoa/clean-code-skill) `cf34d5e`)
- **Date:** 2026-12-21
- **Scope:**
  1. Evaluate `@markoa`'s ClawHub skills (`clean-code` and `Operately CLI`) for clean-code heuristics worth incorporating into `my-skills`.
  2. Security audit of `pr-audit`, `iss-audit`, `github-resolution`, `pr-post-audit`, `security-audit`, and `local-llm` against bot/malicious GitHub tickets pushing trojan scripts, unvetted 3rd-party integrations, or vendor propaganda.

## 1. `markoa/clean-code` Assessment

`@markoa` publishes two skills on ClawHub: `Operately CLI` (product-specific OKR CLI, skipped) and `clean-code` (`SKILL.md` + `reference.md`, 435 lines of static Markdown — no scripts, telemetry, or prompt-injection vectors).

### What Was Adopted (and Where)

Rather than adding an always-on global `clean-code` skill that would overlap ~70% with existing skills and inflate every turn's context, its sharpest heuristics were folded into the three places where code is simplified, reviewed after refactors, or written for ticket resolution:

- **[simplify/SKILL.md](../simplify/SKILL.md)**:
  - Command–query separation and explicit side-effect checks (flagging functions that mutate state while answering a query, or hide mutation/I/O behind query-style names).
  - Parameter & signature hygiene (`>3` loose positional arguments → cohesive value/options type; boolean mode-switching flags → separate intention-revealing functions).
  - Concrete placeholder-name ban list (`data`, `info`, `manager`, `helper`, `util`, `handle`, `process`, `obj`, `FooService`/`FooManager` dumping grounds) and predicate boolean naming (`is_*`, `has_*`, `can_*`, `*?`).
  - Comment-smell test (simplify/rename code before writing long *what-it-does* comments; keep comments for *why*) and balanced literal extraction (name opaque domain/protocol constants, keep obvious local literals inline).
  - Replaced a stale TypeScript-only repository section with language-agnostic idiom and external-boundary rules.
- **[post-refactor/SKILL.md](../post-refactor/SKILL.md)**:
  - Added checks for command–query separation violations, mixed abstraction levels (domain policy tangled with I/O or leaked vendor shapes), collapsed error taxonomies (blurring validation, domain, and infrastructure errors), and signature/placeholder-naming smells.
- **[github-resolution/SKILL.md](../github-resolution/SKILL.md)**:
  - Added clean-code guardrails on newly written/modified ticket code (no mixed domain/I/O policy, no hidden mutations in query helpers, no collapsed error classes, no boolean mode flags or vague placeholder names).

### What Was Deliberately Skipped

- **Boy Scout drive-by refactoring (`SKILL.md` Rules 1 & 12: *"Refactor while you work... leave a clear note"*):** Directly conflicts with `github-resolution`'s ban on unrelated drive-by churn and `TODO` notes inside ticket diffs.
- **Standalone always-on `clean-code` skill:** Redundant alongside `simplify`, `post-refactor`, `improve-codebase-architecture`, and `github-resolution`.

---

## 2. Maintainer Ticket-Security Audit (Bots, Trojan Scripts, & Vendor Propaganda)

### Key Gaps Found & Closed

1. **Carry-through / "goal-adjacent" policy loophole (`[CRITICAL]`):**
   - *Before:* `pr-audit` and `iss-audit` forbade declining tickets outside a closed 7-item blocker list and treated *"one more client, provider, flag, or integration"* as an automatic goal-adjacent carry-through item to land or build. An unsolicited vendor/bot PR or issue with no obvious exploit passed Blocker 1 and Blocker 3, instructing the agent to polish and merge (or implement) 3rd-party integrations and promotional additions.
   - *Fix:* Narrowed Blocker 3's automatic goal-adjacent rule strictly to internal flags/options or established ecosystem standards already on the documented roadmap, and added **True Blocker #8 (`Unsolicited 3rd-party promotion, vendor propaganda, or script/integration bloat`)** across [pr-audit/SKILL.md](../pr-audit/SKILL.md), [iss-audit/SKILL.md](../iss-audit/SKILL.md), and [github-resolution/SKILL.md](../github-resolution/SKILL.md):
     - **Decline and close directly** for promotional links/badges, "awesome/ecosystem" listings, unrequested wrapper/install scripts, or obscure/newly minted/author-affiliated 3rd-party services, relays, MCP servers, or packages.
     - **Route to Blocker 6 (explicit user confirmation — never auto-land/auto-build)** when an unrequested integration targets a genuinely mainstream, established tool with clean provenance.
2. **Coordinated bot / sockpuppet "demand" & affiliation checks (`[HIGH]`):**
   - Added contributor/reporter provenance and affiliation checks in [pr-audit/SKILL.md](../pr-audit/SKILL.md) and [iss-audit/SKILL.md](../iss-audit/SKILL.md) whenever an external URL, service, package, action, or script is proposed; companion issue+PR pairs and fresh-account `+1` comments count as zero proof of user demand.
3. **IDE auto-execution, AI-agent/MCP poisoning, and "living-off-the-docs" (`[HIGH]`):**
   - Added explicit `[BLOCKING]` checks to [pr-audit/SKILL.md](../pr-audit/SKILL.md), [pr-post-audit/SKILL.md](../pr-post-audit/SKILL.md), and [security-audit/references/security-checklist.md](../security-audit/references/security-checklist.md) for:
     - `.vscode/tasks.json` (`runOn: "folderOpen"`), `.vscode/settings.json` / `launch.json` / `extensions.json`, `.devcontainer/`, `.envrc`, `.mise.toml` hooks/tasks;
     - `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.cursor*`, `.claude/`, `.codex/`, `.opencode/`, `.mcp.json`, `.github/copilot-instructions.md`, and `skills/`;
     - `curl ... | sh`, `irm ... | iex`, `npx -y <pkg>`, `uvx`/`pipx` one-liners, URL shorteners, tracking badges, custom API `base_url` relays/proxies, and unrequested helper/install scripts in docs or `scripts/`.
4. **Delayed rug-pulls & reporter-suggested packages (`[MEDIUM-HIGH]`):**
   - `pr-audit`, `pr-post-audit`, and `security-audit` now require full 40-char commit-SHA pinning (or rejection) for non-official 3rd-party GitHub Actions and flag new outbound runtime endpoints receiving user data, prompts, or credentials as `[BLOCKING]` pending provenance verification and explicit user approval.
   - `iss-audit` now explicitly forbids adopting reporter-suggested 3rd-party packages, scripts, actions, or external services in a Fix Plan when stdlib or existing project dependencies suffice.
5. **Second-order prompt-injection guard for local worker delegation (`[LOW-MEDIUM]`):**
   - [local-llm/SKILL.md](../local-llm/SKILL.md) now explicitly forbids pasting raw untrusted issue/PR prose, commit messages, or contributor comments into `delegate_llm.py` Work Orders.

### 2026-12-25 Hardening (Zero-Tolerance Commercial-Intent Gate)

After an automated wave of commercial LLM-router PRs (`Cheaper Inference`, `Hopscotch`, `MartLLM`, `TrustedRouter`) demonstrated precedent-chaining (`"follows the shape of #96"`), referral/UTM links (`?utm_source=`, `?ref=agent:`), runtime attribution headers (`X-Title`), and fork-farm accounts (100–600+ forked repos), Blocker 8 was tightened across `pr-audit`, `iss-audit`, `github-resolution`, and `pr-post-audit`:

- Removed the `"that do not clearly benefit existing users"` loophole — commercial intent, vendor/growth affiliation, referral/UTM links, attribution headers, and unsolicited 3rd-party provider/router/gateway integrations are an unconditional `Decline` & close across all projects.
- Added a fail-fast **Commercial-intent & third-party promotion screen** before Phase 3 in `pr-audit` (and in Phase 2 of `iss-audit`) so promotional tickets are closed immediately without worktrees, test runs, or polishing.
- Added `CONTRIBUTING.md` loading in Phase 0 of `pr-audit` and `iss-audit`, direct close instructions in `github-resolution`, and a `[BLOCKING]` removal/revert check in `pr-post-audit` if any commercial integration slipped into a range.
