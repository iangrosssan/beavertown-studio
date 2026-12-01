---
name: project-skillset
description: Specializes a freshly copied `.agents` skill set into the repository that now hosts it — deciding which skills to keep, which to delete, and which to add, then rewriting every kept skill in place against the real codebase. Use on first boot in a new project, when `README_Agent.md` hands off initialization, or whenever the skill set no longer matches what the repository actually is.
---

# Project Skillset

You have just landed in a repository that received the full generic skill set.
Every skill here is code-agnostic and written for no project in particular.
Your job is to make this set belong to **this** repository.

Assume no context was given to you. Everything you need is in the repository.
Read `references/catalog.md` for the tier model and the per-tier triage tests.

Three rules govern everything below:

1. **Edit in place.** Rewrite `SKILL.md` directly. Do not create `.proposed`,
   `.new`, or backup copies — the repository is under version control and the
   diff is the review.
2. **Every skill gets exactly one verdict.** `KEEP`, `ADAPT`, or `DELETE`.
   Leaving a skill untouched because you were unsure is the failure mode this
   skill exists to prevent.
3. **A generic skill that survives is worse than a missing one.** It teaches the
   agent an architecture this project does not have.

## Scope

This skill owns the **skills** only. It does not rename the directory and does
not touch persona, queue, or chat configuration; `README_Agent.md` covers those.

## Neighbouring skills

- `skill-creator` — the authoring standard. Every skill you write or rewrite must satisfy it. Invoke it for each new skill rather than inventing a format.
- `agentic-retroalimentation` — flows the other way. That skill lifts proven local improvements **up** into the template; this one pushes the template **down** into a project. If you discover a rule worth having everywhere, that is a retroalimentation finding, not a local edit.

---

## Phase 1 — Reconnaissance

Never select or reject a skill from the project's name, its folder, or an
assumption. Read the repository first.

- [ ] List the repository root and read `README.md`.
- [ ] Identify language and runtime from the real manifest: `package.json`, `requirements.txt`, `pyproject.toml`, `go.mod`, `Cargo.toml`.
- [ ] Identify the entry points and what kind of program this is: CLI, GUI, TUI, pipeline, library, service, notebook-driven research.
- [ ] List the top-level packages and name the concern each one owns.
- [ ] Find the test story: framework, location, and what the tests actually assert. "There are tests" is not an answer; "the tests pin numerical invariants" is.
- [ ] Find the documentation baseline: which files are maintained, which are stale.
- [ ] Find the real commands: test, lint, build, run. Quote them exactly.
- [ ] Name the project's **dominant failure mode** in one sentence — the thing that, when it breaks, makes the project worthless. Everything in Tier 5 follows from this answer.
- [ ] Write the findings to `.agents/fingerprint.md`.

## Phase 2 — Triage

Walk every skill folder present. Assign one verdict using the tier tests in
`references/catalog.md`, and record a one-line justification citing a real path
in this repository. A verdict with no citable path is not a verdict.

| Verdict | Meaning |
|---|---|
| `KEEP` | Tier 1 meta-skill. Stays byte-identical to the template. |
| `ADAPT` | The concern applies here. Rewrite against the real codebase in Phase 3. |
| `DELETE` | The concern does not exist in this repository. Remove in Phase 4. |

Produce the full triage table before editing anything. Deciding skill by skill
while editing produces a set that does not hang together.

## Phase 3 — Adapt in place

For each `ADAPT`, rewrite `SKILL.md` directly. A rewrite is done when the skill
could not be dropped into a different repository unchanged.

- [ ] Replace every generic placeholder with a real path, module, or command from Phase 1.
- [ ] Replace illustrative commands with the project's exact ones.
- [ ] Rewrite the `description` so its trigger names this project's real subsystems — the description is what decides whether the skill ever fires.
- [ ] Rewrite `Decision Rules` so each `IF` names something that can actually occur here.
- [ ] Add a `Boundaries` section stating what this project is **not**, so the skill cannot drift back toward generic architecture.
- [ ] Localize the skill's `examples/` and `references/` files too. A specialized `SKILL.md` pointing at a generic template is only half-adapted.
- [ ] Keep what already worked. Adapting means **adding** the project's constraints to a sound procedure, not replacing the procedure with a checklist.

## Phase 4 — Delete

- [ ] Delete the whole skill folder for each `DELETE`, including its `scripts/`, `examples/`, and `references/`.
- [ ] Deleting is the expected outcome for several skills in any given project. A triage that deletes nothing has almost certainly mistaken "could imagine a use" for "this repository has this concern".
- [ ] Record every deletion with its reason in the manifest, so a later run does not reinstate it.

## Phase 5 — Add

The template ships no domain skills, because domain skills cannot be written in
advance. This is where the set earns its keep.

- [ ] Ask what skill would have caught the dominant failure mode. That is the first skill to add.
- [ ] Add a skill for any convention this repository enforces that no kept skill covers.
- [ ] Invoke `skill-creator` for each addition and place it at `.agents/skills/<skill-name>/`.
- [ ] Do not add speculatively. A skill for work this project has never done is the same dead weight you just deleted.

## Phase 6 — Manifest

- [ ] Write `.agents/skillset.md`: every skill, its tier, its verdict, and the path that justifies it.
- [ ] List the deletions and the deliberate non-additions with reasons. This is what stops the next run from re-litigating settled decisions.

---

## Decision Rules

- **IF** a skill is Tier 1 meta, **THEN** keep it byte-identical. Meta-skills are judged by consistency across the ecosystem, not by evidence inside one repository; divergent copies of `skill-creator` mean divergent standards.
- **IF** this project needs a local variant of a Tier 1 concern, **THEN** create it under a different name so it coexists with the meta-skill instead of replacing it.
- **IF** a skill's concern cannot be tied to a real path, module, or command here, **THEN** `DELETE` it — do not keep it "in case it becomes useful".
- **IF** a skill describes a database, service layer, HTTP API, or web UI this repository does not have, **THEN** `DELETE` it rather than softening its wording.
- **IF** the repository shows no delivery cadence and no cycle artifacts on disk, **THEN** delete the whole Tier 3 group; keeping one of the three is worse than keeping none.
- **IF** a rewritten skill would read identically in any project of this language, **THEN** it is not adapted yet. Return to Phase 3.
- **IF** two surviving skills overlap in trigger conditions, **THEN** narrow one `description` or merge them; ambiguous triggers are why skills fail to fire.
- **IF** the dominant failure mode has no skill covering it, **THEN** the set is incomplete no matter how many skills survived.
- **IF** more than ~15 skills survive, **THEN** triage again. A set that does not fit in the agent's attention is a set that does not fire.
- **IF** a skill is genuinely good as written and needs no project-specific anchor, **THEN** it belongs in Tier 1 or Tier 2; anywhere else, re-examine the verdict.

## Output Standards

- MUST write `.agents/fingerprint.md` and `.agents/skillset.md`.
- MUST edit `SKILL.md` files in place; no `.proposed` or parallel copies.
- MUST leave every remaining skill at `.agents/skills/<skill-name>/SKILL.md`, with frontmatter `name` matching the folder exactly.
- MUST justify every verdict with a path that exists in this repository.
- MUST record deletions and deliberate omissions alongside what was kept.

## Anti-Patterns

- Keeping the full template and calling the project configured.
- Triaging from the project's description instead of its files.
- Adapting a meta-skill, which fragments the authoring standard across projects.
- Deleting nothing, which means the triage test was never really applied.
- Adapting `SKILL.md` while leaving its `examples/` generic.
- Adding a domain skill before the dominant failure mode has been named.
- Replacing a working procedure with a shorter checklist and calling it localization.
- Leaving a manifest with no omissions recorded, so every later audit starts over.
