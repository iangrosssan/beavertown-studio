# Tier Catalog and Triage Tests

The tier decides **which question you ask** to know whether this repository
should have a skill. Asking the wrong question is the most common triage error:
a meta-skill judged by local evidence always looks generic, and a heavily
localized skill judged by vocabulary always looks agile-flavoured.

Verdicts: `KEEP` (byte-identical), `ADAPT` (rewrite in place), `DELETE` (remove
the folder).

---

## Tier 1 — Meta

**Test:** none. Always `KEEP`, always byte-identical.

| Skill | Purpose |
|---|---|
| `skill-creator` | The single authoring standard: location policy, frontmatter rules, progressive disclosure, audit checklist, anti-patterns. |
| `agentic-retroalimentation` | The feedback loop upward: scans `.agents/` folders across projects and nurtures the template. |
| `project-skillset` | This skill. Specializes the template downward into a project. |

These operate **on** the skill system, so a single repository never contains
evidence of their workflow. Adapting them is a category error. If the project
needs a local variant, name it differently — `solver-change-retro`,
`pipeline-run-retro` — so it coexists.

---

## Tier 2 — Universal process

**Test:** does this repository have code and documentation? Then `ADAPT`.
These are never deleted and never kept as-is.

| Skill | Adapt by anchoring to |
|---|---|
| `architecture-reviewer` | The real package boundaries and the architecture doc that describes them. |
| `detailed-planner` | Where plans are stored, and what counts as a validation step here. |
| `requirements-builder` | What a testable requirement looks like in this domain. |
| `docs-updater` | Which docs are the maintained baseline, which are generated. |
| `docstring-generator` | The language's convention and the constraints worth documenting. |
| `code-style` | The naming, ordering, and import rules this project actually enforces. |
| `git-workflow-manager` | Branch naming, plus the pre-merge gates this project's risk demands. |

Git mechanics are legitimately generic — branch naming, Conventional Commits,
rebase hygiene apply everywhere. Adapting this one means **adding** the project's
merge gates, never replacing the mechanics with a checklist.

---

## Tier 3 — Delivery cadence

**Test:** does the repository show bounded delivery cycles with artifacts on
disk? `ADAPT` all three, or `DELETE` all three. Never split the group.

| Skill |
|---|
| `sprint-planning` |
| `sprint-implementation` |
| `sprint-closing` |

Evidence that justifies keeping: a planning directory tree, dated cycle
documents, baseline commits recorded per cycle, a changelog organized by
iteration. Solo and continuous-flow projects should delete all three rather than
inherit vocabulary nobody uses.

When kept, the `examples/template.md` files must be localized too — they are the
part that carries the project's real file names and structure.

---

## Tier 4 — Stack-bound

**Test:** does the fingerprint show this concern exists here? `ADAPT` if yes,
`DELETE` if no. This is where most deletions happen.

| Skill | Keep when | Delete when |
|---|---|---|
| `code-standards-enforcer` | Any project — but the rules and fix commands must become this stack's. | Never deleted; always heavily adapted. |
| `ui-view-scaffolder` | There is a UI of any kind. Name the actual toolkit and layout model. | Headless library, service, or batch pipeline. |
| `service-util-router` | Three or more packages with distinct concerns. Must state the layer taxonomy with real package names. | Flat or single-module project. |
| `refactor-specialist` | Large modules or kernels where refactoring carries regression risk. | Small or young codebase. |
| `systematic-debugger` | Failures are diagnostic rather than obvious — numerical, concurrent, or external-process. | Failures are immediately legible from a stack trace. |
| `api-integrator` | The project consumes external HTTP APIs. | No outbound integrations. |
| `database-schema-manager` | A real database with migrations. | File-based or in-memory state. |

Common additions at this tier, absent from the template because they depend on
the stack:

- `test-standards` — add when the suite asserts something specific enough to have rules of its own.
- `dataset-schema-manager` — the file-based counterpart to `database-schema-manager`, when data lives in directories rather than tables.

---

## Tier 5 — Domain

**Test:** name the dominant failure mode, then ask what skill would have caught
it. There is no catalog here; these are always written, never inherited.

The template ships none of these, which is why a bootstrap that only keeps and
deletes has done half the job.

Worked examples:

| Project shape | Dominant failure mode | Domain skills |
|---|---|---|
| Scientific solver driven by an external quantum-chemistry binary | A silent numerical error yields a plausible but wrong physical result. | `numerical-verification`, `orca-interface`, `calibration-campaign` |
| Privileged system-monitoring TUI | Host data leaks to screen or disk, or an unvetted command runs with privilege. | `process-telemetry-hardening`, `safe-command-review` |
| AI content pipeline publishing to live accounts | Malformed or off-brand content reaches a real account. | `platform-config-validation`, `pipeline-state-tracker` |

A set with a full Tier 2 and Tier 4 and an empty Tier 5 knows how the project is
built and nothing about what makes it valuable.

---

## Sanity checks before writing the manifest

- Every surviving skill cites at least one real path in this repository.
- No surviving skill would read identically in a different project of the same language.
- Tier 1 skills are byte-identical to the template.
- Tier 3 is all-in or all-out.
- At least one Tier 5 skill exists.
- Every `SKILL.md` frontmatter `name` matches its folder exactly.
- No two surviving descriptions compete for the same trigger.
- No `.proposed` or backup files remain anywhere under `.agents/skills/`.
