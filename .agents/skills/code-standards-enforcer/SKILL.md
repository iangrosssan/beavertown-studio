---
name: code-standards-enforcer
description: Performs deterministic audits for coding standards, security compliance, and code hygiene. Use when checking whether code changes satisfy the project's technical standards.
---

# Code Standards Enforcer

Use this skill for deterministic enforcement of the repository's technical standards.

## Goal
- Ensure all code adheres to the repository's security and architecture rules.
- Verify consistent naming, formatting, and typing.
- Maintain general project hygiene (Consolidated imports, clean structure).

## Standard Rules

### 1. Security & Integrity
- **Sanitization**: Ensure inputs are validated and sanitized.
- **Path Integrity**: Path manipulations should be safe and confined to allowed spaces.

### 2. Hygiene
- **Imports**: All imports must be flushed to the top of the file.
- **Formatting**: Adhere to the established styling (e.g. strict mode, standard loops).
- **No Console Leakage**: Avoid leaving rogue debug logs in production logic.

## Execution Workflow
- [ ] **Manual Audit**: Inspect code for violations of standard practices.
- [ ] **Dependency Audit**: Review new dependencies for safety and relevance.
- [ ] **Consistency Check**: Verify that naming and logic flows match adjacent code.



## Decision Rules

- **IF** a linter rule is violated, **THEN** mandate a fix.
- **IF** test coverage drops, **THEN** reject the PR.

## Output Standards

- MUST provide actionable fix commands (e.g. `npm run lint:fix`).
- MUST output a checklist of violated standards.
