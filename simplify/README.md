# Simplify Skill

Behavior-preserving code simplification and readability-focused refactoring.

## Overview

This skill helps agents review and simplify code without changing behavior. It
focuses on readability, maintainability, and reducing unnecessary complexity.

## Source

Adapted from Addy Osmani's
[`code-simplification` skill](https://github.com/addyosmani/agent-skills/blob/main/skills/code-simplification/SKILL.md),
with language-agnostic clean-code signals (command–query separation, signature
hygiene, placeholder-name bans, comment-smell and literal balance) incorporated
from Marko Anastasov's
[`clean-code` skill](https://github.com/markoa/clean-code-skill).

## Installation

Lives in the `my-skills` master repo and is symlinked into each harness's
skills directory (Claude Code, Codex, opencode, shared `.agents`). See the
repo README for the linking recipe.
