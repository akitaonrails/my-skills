#!/usr/bin/env python3
"""Dispatch one bounded coding Work Order to the local RTX 5090 LLM via OpenCode.

Built to be invoked by a commercial orchestrator (Claude Code, Codex, Antigravity)
from a single Bash heredoc (`--stdin`). Enforces:
1. Fast preflight check against http://127.0.0.1:8080/v1/models (<2s fail-fast if
   the local Basalt / llama.cpp container is stopped, without waking a sleeping model).
2. Exclusive GPU file lock (/tmp/local-llm-5090.lock) so the local 5090 server
   is never thrashed by overlapping background workers.
3. Lean isolated OpenCode config (`opencode run --standalone --archived --auto`)
   with empty MCP servers (`mcp.servers = {}`) and no web/subagent tools, keeping
   the worker's cold system prompt around ~3.5k tokens and out of interactive history.
4. Secret-scrubbed logs under /tmp/local-llm/<timestamp>-<task-id>/ (never inside
   the target repository) and a compact <2.2k-char stdout digest for the caller.

Stdlib only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8080/v1"
DEFAULT_MODEL = "basalt-5090/muse-glimmer-1.5-30b-nvfp4"
LOCK_FILE = Path("/tmp/local-llm-5090.lock")
DEFAULT_OUT_ROOT = Path("/tmp/local-llm")

SECRET_SHAPES = [
    re.compile(r"sk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"),
]

WORKER_PREAMBLE = """You are a bounded local implementation worker executing ONE specific Work Order from a senior maintainer orchestrator.

STRICT OPERATING RULES:
1. Scope discipline: stay strictly inside the Work Order's target branch, listed files/modules, and stated design. Do NOT wander across unrelated packages or add speculative abstractions.
2. Remote safety: NEVER run `git push`, `git remote set-url/add/remove`, or mutating `gh` commands (`gh pr merge/close/comment/edit/review/create`, `gh issue close/comment/edit/create`, `gh release`). Local git commands (`git checkout`, `git switch`, `git merge`, `git cherry-pick`, `git rebase`, `git add`, `git commit`, `git status`, `git diff`, `git log`, `git stash`) are allowed when requested by the Work Order.
3. Testing standard: every behavioral change must be covered by a test that fails without the fix (or locks in the exact contract) and passes with it, matching the repository's existing test style.
4. Verification loop: run the exact test, formatter, and linter commands specified in the Work Order. Iterate until green, or stop after 3 failed repair attempts and report the exact blocker rather than looping indefinitely.
5. Output format: end with a concise structured report using these exact headings:
   - STATUS: DONE | BLOCKED
   - BRANCH_AND_COMMIT: current branch and commit SHA(s) (or uncommitted if asked not to commit)
   - CHANGES: bullet list of files changed and what changed
   - VERIFICATION: exact test/lint commands run and pass/fail counts
   - NOTES: any edge case, baseline failure, or toolchain detail the reviewer should check

=== WORK ORDER ===
"""


def scrub_text(text: str) -> str:
    for rx in SECRET_SHAPES:
        text = rx.sub("<REDACTED>", text)
    return text


def preflight_check(base_url: str, timeout_s: float = 3.0) -> tuple[bool, str]:
    url = base_url.rstrip("/") + "/models"
    req = urllib.request.Request(url, headers={"Authorization": "Bearer local"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
            models = [m.get("id") for m in (body.get("data") or []) if isinstance(m, dict)]
            statuses = {
                m.get("id"): (m.get("status") or {}).get("value", "ready")
                for m in (body.get("data") or [])
                if isinstance(m, dict)
            }
            return True, f"reachable at {url}; models={models}; status={statuses}"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return False, f"local endpoint {url} unreachable ({exc})"


def build_opencode_config(base_url: str, timeout_s: int) -> dict:
    timeout_ms = max(timeout_s * 1000, 1_800_000)
    return {
        "$schema": "https://opencode.ai/config.json",
        "autoupdate": False,
        "share": "disabled",
        "plugin": [],
        "mcp": {"servers": {}},
        "permission": {
            "*": "allow",
            "task": "deny",
            "webfetch": "deny",
            "websearch": "deny",
        },
        "provider": {
            "basalt-5090": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "Basalt (RTX 5090)",
                "options": {
                    "baseURL": base_url,
                    "apiKey": "local",
                    "timeout": timeout_ms,
                    "headerTimeout": timeout_ms,
                    "chunkTimeout": 300_000,
                },
                "models": {
                    "muse-glimmer-1.5-30b-nvfp4": {
                        "name": "Muse Glimmer 1.5 30B NVFP4 (512K int8 KV, RTX 5090)",
                        "reasoning": True,
                        "tool_call": True,
                        "limit": {"context": 524288, "output": 32768},
                    },
                    "muse-glimmer-1.5-30b-1m": {
                        "name": "Muse Glimmer 1.5 30B 1M Context (1M nvfp4 KV, RTX 5090)",
                        "reasoning": True,
                        "tool_call": True,
                        "limit": {"context": 1048576, "output": 32768},
                    },
                    "deepseek-v4.1-flash-1214": {
                        "name": "DeepSeek V4.1 Flash 1214 763B STQ (512K fp8 KV, RTX 5090 + DDR5/NVMe)",
                        "reasoning": True,
                        "tool_call": True,
                        "limit": {"context": 524288, "output": 32768},
                    },
                },
            },
            "llamacpp-5090": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "llama.cpp (RTX 5090)",
                "options": {
                    "baseURL": base_url,
                    "apiKey": "local",
                    "timeout": timeout_ms,
                    "headerTimeout": timeout_ms,
                    "chunkTimeout": 300_000,
                },
                "models": {
                    "qwen4-35b-a3b-ud-iq4_nl": {
                        "name": "Qwen4 35B-A3B UD-IQ4_NL (380K, RTX 5090)",
                        "reasoning": True,
                        "tool_call": True,
                        "limit": {"context": 389120, "output": 32768},
                    },
                    "qwen4-35b-a3b-re-q8kv": {
                        "name": "Qwen4 35B-A3B RE q8_0 KV (192K, RTX 5090)",
                        "reasoning": True,
                        "tool_call": True,
                        "limit": {"context": 196608, "output": 32768},
                    },
                },
            },
        },
        "tool_output": {"max_lines": 500, "max_bytes": 24576},
    }


def kill_tree(proc: subprocess.Popen) -> None:
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    try:
        proc.wait(timeout=8)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def parse_stream(lines: list[str]) -> dict:
    session_id = None
    steps = 0
    tokens_in = 0
    cache_read = 0
    tokens_out = 0
    tokens_reasoning = 0
    tool_uses = 0
    texts: list[str] = []
    errors: list[str] = []

    for raw in lines:
        raw = raw.strip()
        if not raw.startswith("{"):
            continue
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        t = ev.get("type")
        session_id = ev.get("sessionID") or session_id
        part = ev.get("part") or {}
        if t == "text":
            txt = (part.get("text") or "").strip()
            if txt:
                texts.append(txt)
        elif t == "tool_use":
            tool_uses += 1
        elif t == "step_finish":
            steps += 1
            tk = part.get("tokens") or {}
            tokens_in += tk.get("input") or 0
            cache_read += (tk.get("cache") or {}).get("read") or 0
            tokens_out += tk.get("output") or 0
            tokens_reasoning += tk.get("reasoning") or 0
        elif t == "error":
            errors.append(str(ev.get("error") or ev)[:400])

    return {
        "session_id": session_id,
        "steps": steps,
        "tool_uses": tool_uses,
        "tokens_in_uncached": tokens_in,
        "tokens_cache_read": cache_read,
        "tokens_out": tokens_out,
        "tokens_reasoning": tokens_reasoning,
        "final_text": scrub_text(texts[-1]) if texts else "",
        "errors": [scrub_text(e) for e in errors],
    }


def git_snapshot(cwd: Path) -> str:
    def run_git(*args: str) -> str:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
        return r.stdout.strip()

    status = run_git("status", "-sb")
    head = run_git("log", "-n", "2", "--oneline")
    diff_stat = run_git("diff", "--stat")
    out = f"Branch/status:\n{status}\nRecent commits:\n{head}"
    if diff_stat:
        out += f"\nUncommitted diff --stat:\n{diff_stat}"
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Delegate bounded implementation work to the local RTX 5090 LLM.")
    ap.add_argument("--preflight", action="store_true", help="Verify local 5090 OpenAI-compatible endpoint and exit")
    ap.add_argument("--cwd", help="Target git working directory (defaults to current working directory)")
    ap.add_argument("--task-id", default="task", help="Short slug, e.g. issue-2890 or pr-2949-test")
    ap.add_argument("--spec-file", help="Path to Markdown Work Order file")
    ap.add_argument("--spec", help="Inline Work Order string")
    ap.add_argument("--stdin", action="store_true", help="Read Work Order from stdin")
    ap.add_argument("--resume-session", help="Optional OpenCode session ID from an earlier worker call")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Default: {DEFAULT_MODEL}")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Default: {DEFAULT_BASE_URL}")
    ap.add_argument("--timeout", type=int, default=900, help="Hard wall-clock timeout in seconds (default: 900)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_ROOT), help="Scratch log directory outside git repos")
    args = ap.parse_args()

    ok, detail = preflight_check(args.base_url)
    if args.preflight:
        print(f"PREFLIGHT {'OK' if ok else 'UNAVAILABLE'}: {detail}")
        return 0 if ok else 1
    if not ok:
        sys.stderr.write(f"LOCAL_LLM_UNAVAILABLE: {detail} — fall back to implementing directly.\n")
        return 3

    cwd = Path(args.cwd or os.getcwd()).resolve()
    if not cwd.is_dir():
        sys.stderr.write(f"ERROR: --cwd {cwd} does not exist\n")
        return 2

    if args.spec_file:
        spec_text = Path(args.spec_file).read_text(encoding="utf-8")
    elif args.spec:
        spec_text = args.spec
    elif args.stdin:
        spec_text = sys.stdin.read()
    else:
        sys.stderr.write("ERROR: Provide one of --stdin, --spec, or --spec-file\n")
        return 2

    ts = time.strftime("%Y%m%d-%H%M%S")
    safe_slug = "".join(c if c.isalnum() or c in "-_." else "-" for c in args.task_id)[:48] or "task"
    run_dir = Path(args.out_dir).resolve() / f"{ts}-{safe_slug}"
    isolated_xdg = run_dir / "xdg-config"
    (isolated_xdg / "opencode").mkdir(parents=True, exist_ok=True)

    cfg_path = isolated_xdg / "opencode" / "opencode.json"
    cfg_path.write_text(json.dumps(build_opencode_config(args.base_url, args.timeout), indent=2), encoding="utf-8")

    full_prompt = spec_text.strip() + "\n" if args.resume_session else (WORKER_PREAMBLE + spec_text.strip() + "\n")
    (run_dir / "prompt.md").write_text(scrub_text(full_prompt), encoding="utf-8")

    cmd = [
        "opencode", "run",
        "--standalone",
        "--archived",
        "--auto",
        "--format", "json",
        "-m", args.model,
        "--title", f"local-worker-{safe_slug}",
    ]
    if args.resume_session:
        cmd += ["--session", args.resume_session]
    cmd.append(full_prompt)

    env = os.environ.copy()
    env["OPENCODE_CONFIG"] = str(cfg_path)
    env["XDG_CONFIG_HOME"] = str(isolated_xdg)
    env["OPENCODE_DISABLE_PROJECT_CONFIG"] = "true"
    env["OPENCODE_DISABLE_AUTOUPDATE"] = "true"
    env["OPENCODE_DISABLE_MODELS_FETCH"] = "true"

    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = open(LOCK_FILE, "w", encoding="utf-8")
    wait_start = time.monotonic()
    fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
    lock_wait_s = round(time.monotonic() - wait_start, 2)

    started = time.monotonic()
    stdout_lines: list[str] = []
    status = "ok"
    exit_code = None

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
            start_new_session=True,
        )
        assert proc.stdout is not None
        assert proc.stderr is not None

        with open(run_dir / "stream.ndjson", "w", encoding="utf-8") as stream_fh:
            while True:
                if time.monotonic() - started > args.timeout:
                    status = "timeout"
                    kill_tree(proc)
                    break
                line = proc.stdout.readline()
                if not line:
                    if proc.poll() is not None:
                        break
                    time.sleep(0.05)
                    continue
                stdout_lines.append(line)
                stream_fh.write(scrub_text(line))
                stream_fh.flush()

        stderr_text = scrub_text(proc.stderr.read())
        (run_dir / "stderr.log").write_text(stderr_text[-20000:], encoding="utf-8")
        exit_code = proc.returncode
        if status == "ok" and exit_code != 0:
            status = f"exit_{exit_code}"
    finally:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        lock_fh.close()

    duration_s = round(time.monotonic() - started, 1)
    parsed = parse_stream(stdout_lines)
    if parsed["errors"] and status == "ok":
        status = "model_error"

    git_info = git_snapshot(cwd)
    result = {
        "task_id": args.task_id,
        "status": status,
        "exit_code": exit_code,
        "duration_s": duration_s,
        "lock_wait_s": lock_wait_s,
        "model": args.model,
        "cwd": str(cwd),
        "run_dir": str(run_dir),
        **parsed,
    }
    (run_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (run_dir / "answer.md").write_text(parsed["final_text"], encoding="utf-8")

    answer_excerpt = parsed["final_text"].strip()
    if len(answer_excerpt) > 2200:
        answer_excerpt = answer_excerpt[:2200] + "\n...[truncated; see answer.md]"

    print(
        f"=== LOCAL LLM WORKER RESULT ({args.task_id}) ===\n"
        f"status: {status} | duration: {duration_s}s | steps: {parsed['steps']} | tools: {parsed['tool_uses']} | "
        f"session: {parsed['session_id']}\n"
        f"worker_tokens: in_uncached={parsed['tokens_in_uncached']} cache_read={parsed['tokens_cache_read']} "
        f"out={parsed['tokens_out']} reasoning={parsed['tokens_reasoning']}\n"
        f"artifacts: {run_dir}\n\n"
        f"--- WORKER REPORT ---\n{answer_excerpt or '(no final text emitted)'}\n\n"
        f"--- GIT STATE ---\n{git_info}"
    )
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
