# Hybrid Commercial-Orchestrator + Local-5090 LLM Workflow (`local-llm`)

- **Skill:** [`local-llm/SKILL.md`](../local-llm/SKILL.md) + [`local-llm/scripts/delegate_llm.py`](../local-llm/scripts/delegate_llm.py) (renamed from `local-qwen` / `delegate_qwen.py`)
- **Date:** 2026-12-15 (updated 2026-12-20 for `Muse Glimmer 1.5` + `local-llm` rename)
- **Full A/B benchmark & raw telemetry:** [`llm-opensource-benchmark/docs/hybrid-orchestration.md`](https://github.com/akitaonrails/llm-opensource-benchmark/blob/main/docs/hybrid-orchestration.md)

## Motivation

Local 30B–35B open-weight coding models on an RTX 5090 (`127.0.0.1:8080` — `Muse Glimmer 1.5 30B NVFP4` on Basalt `v0.10-dev` at `100.0 / 100` [`99.96`] on `benchmark-v3` and `297–437 tok/s`, and previously `Qwen4-35B-A3B UD-IQ4_NL` at `99.9 / 100`) match frontier coding quality on bounded single-objective tasks, yet drift on long-horizon runs involving 5–20 tickets, cross-branch routing (`main` vs `release/*`), open-ended architectural reuse, and adversarial review of untrusted contributor diffs.

`local-llm` is a **composable execution modifier** designed to be prepended to existing multi-ticket or heavy coding prompts (`pr-audit`, `iss-audit`, `github-resolution`, `post-refactor`, `deepwork`, `rea-1to1-engine-port`) across Claude Code, Codex, and Antigravity:

- **Commercial deep-thinking model (Opus/Fable, Codex/Sol/Astra, Antigravity/Neon/Carbon):** owns planning, untrusted-input security review, claim verification, deduplication, branch routing, architectural invariants, zero-edit clean PR merges, and final `git show` sign-off.
- **Local RTX 5090 LLM worker (`delegate_llm.py`, defaulting to `Muse Glimmer 1.5`):** executes one bounded single-objective Work Order at a time via `opencode run --standalone --archived --auto`, absorbing the 20–50 turn file-read, edit, test-writing, and `cargo`/`pytest`/`godot`/linter compile-fix loop at `$0` marginal API cost and returning a `<2.2k`-character structured digest.

## Usage Scenario

Prepend `local-llm` to the exact prompt you normally run in a project repository:

```text
# Claude Code
/local-llm run pr-audit/iss-audit, github-resolution on correct branches, then push at the end (no release this time)

# Codex
$local-llm run pr-audit/iss-audit, github-resolution on correct branches, then push at the end (no release this time)

# Antigravity (or plain text in any harness)
use local-llm: run pr-audit/iss-audit, github-resolution on correct branches, then push at the end (no release this time)
```

### Runtime Flow

1. **1-second preflight (`--preflight`):** pings `http://127.0.0.1:8080/v1/models` without waking a sleeping model. If the local container is down (or you are on a laptop without the 5090), the orchestrator falls back to executing everything directly.
2. **Full-rigor audit:** `pr-audit` and `iss-audit` run with zero token shortcuts. Any `[BLOCKING]` or `[SHOULD-FIX]` gap uncovered during audit (missing control assertions on security-boundary tests, unpatched sibling call sites, stale docs) becomes work routed to the local LLM rather than skipped polish.
3. **Selective ROI routing:**
   - **Merged directly by the orchestrator (no delegation):** clean contributor PRs that pass audit as-is (`git merge` + trivial `CHANGELOG.md` keep-both conflicts) and `<15`-line single-file edits already in context.
   - **Delegated sequentially to the local LLM (`delegate_llm.py --stdin`):** standalone issue implementations, PR rework/`[SHOULD-FIX]` follow-up commits, diverged release-branch backports, bounded porting/reverse-engineering queue items, and multi-file refactors or test expansions requiring `>=3` edit/compile/test cycles.
4. **Reviewer gate:** after each worker run, the orchestrator inspects `git show <sha>` (amending `<5`-line nitpicks directly or passing `--resume-session <id>` for multi-step rework), runs the final cross-commit gate, and handles `git push` / `gh` closures itself.

## Measured A/B Results (`ai-memory`, 4 Logical Items / 7 Tickets — `Qwen4-35B-A3B` Baseline)

Tested on identical Btrfs CoW clones of `ai-memory` (`main` + `release/3.8`, covering PRs `#2910`, `#2949`, `#2921` and standalone flaky-test issue `#2890` inside 16,000-line `hook.rs`), comparing `Claude Opus 5.5` alone against `Claude Opus 5.5` + `local-llm` (originally named `local-qwen` with `Qwen4-35B-A3B`):

| Metric | Opus 5.5 Alone | Opus 5.5 + `local-llm` | Delta |
| --- | ---: | ---: | ---: |
| **Claude list-price equivalent** | `$3.47` | `$2.16` | **`-37.9%`** |
| **Claude Max 5-hour quota delta** | `+3%` | `+2%` | **`-33.3%`** |
| **Claude cache-read input tokens** | `8.21M` | `4.40M` | **`-46.4%`** |
| **Claude output tokens** | `30,884` | `20,241` | **`-34.5%`** |
| **Claude peak prompt context** | `163.2k` | `120.5k` | **`-26.1%`** |
| **Wall-clock duration** | `17.1 min` | `20.6 min` | `+3.5 min` (`+20.3%`) |

Even though 3 of the 4 items were clean PRs merged directly by Opus and only 1 item (`#2890`, 42 steps / 48 tool calls / `1.86M` local cached tokens) ran on the local 5090 model, offloading that single Rust implementation and `cargo t` + pinned `1.95` `clippy` verification loop eliminated `3.8M` cached input reads and `10.6k` output tokens on Opus, while producing virtually identical Rust code and unit tests with zero Opus rework.

## Key Implementation Guards in `delegate_llm.py`

- **Single-slot GPU serialization (`fcntl.flock` on `/tmp/local-llm-5090.lock`):** serializes local workers so background delegates never thrash VRAM or prefix caches.
- **Standalone OpenCode isolation (`--standalone --archived --auto`, `mcp: {}`):** avoids loading global MCP schemas (`~3.5k` vs `19k` cold prompt tokens), disables `task`/`web*` inside the worker, and keeps scripted sessions out of interactive OpenCode history (preventing 600K-token multi-day context bloat).
- **Out-of-repo, secret-scrubbed logs:** full NDJSON streams and metrics land under `/tmp/local-llm/<timestamp>-<task-id>/` with API-key/token regex redaction.
- **Untrusted-prose firewall:** Work Orders are written strictly in orchestrator-authored technical specs — raw untrusted issue/PR descriptions and comments are never pasted into the worker prompt.

## Worker Default: `Muse Glimmer 1.5` (`30B NVFP4` + `DFlash-2`, Basalt `v0.10-dev`)

The local RTX 5090 container behind `http://127.0.0.1:8080/v1` defaults to **`Muse Glimmer 1.5` (`30B` dense `NVFP4` + `DFlash-2` 16-token block speculation on Basalt `v0.10-dev`, `basalt-5090/muse-glimmer-1.5-30b-nvfp4`)**:
- **`100.0 / 100` (`99.96` unrounded) on `benchmark-v3` in `30.7 min` (`292k` tokens)** vs Qwen4's `99.9` in `63.0 min` (`747k` tokens), and `4.2 min` vs `18.7 min` on the 3× Hard Canary (`297–343 tok/s` canary decode, `437 tok/s` peak on code/tool turns).
- **`524,288` (`512K`) `int8` KV cache** (`muse-glimmer-1.5-30b-nvfp4`, `~715K` Qwen4-equivalent tokens) plus a **`1,048,576` (`1M`) `nvfp4` KV preset** (`muse-glimmer-1.5-30b-1m`, Meta's hybrid NVFP4 global + FP16 window cache recipe), `4` continuous-batching slots (`max-running: 4`), multi-call parallel tool grammar (`b8a7e0c99`), dynamic image + video vision, lazy on-demand startup (`0 MB` idle VRAM), and `1800 s` automatic idle unload (`~8.8–9.7 GiB` free desktop VRAM while loaded).
- `delegate_llm.py` defaults to `basalt-5090/muse-glimmer-1.5-30b-nvfp4` while retaining `basalt-5090/muse-glimmer-1.5-30b-1m` and `llamacpp-5090/*` definitions for `--model` overrides.
