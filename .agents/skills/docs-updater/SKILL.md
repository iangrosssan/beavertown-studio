---
name: docs-updater
description: Updates repository documentation after structural, architectural, or feature changes. Use when READMEs or technical docs must be synchronized with the real codebase.
---

# Docs Updater

Use project READMEs and `docs/` as the baseline.

## Update Goal
- Keep documentation accurate against the live repository state.
- Keep architectural diagrams and models aligned.
- Prevent drift between capabilities and documentation.

## Update Workflow
- [ ] Always check the current code state to accurately summarize what has changed since the last documentation update.
- [ ] Inspect the actual changed files, not only the requested wording.
- [ ] Identify every document impacted by the change.
- [ ] Refresh command lists, configurations, and examples together.
- [ ] Remove stale references to legacy code.
- [ ] Preserve concise, professional English.

## Decision Rules
- **IF** a core dependency or architecture changes, **THEN** update technical specs immediately.
- **IF** a new project feature is added, **THEN** add it to the general overview table.
- **IF** a document cannot be verified from the codebase, **THEN** state the uncertainty instead of guessing.

## Output Standards

- MUST use clear markdown formatting.
- MUST align with existing doc style guides.
