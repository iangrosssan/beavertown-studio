---
name: skill-creator
description: Creates, audits, or updates high-quality skills with precise trigger metadata, concise instructions, reusable resources, and the correct folder placement. Use when a user asks to build or improve a skill for this repository under `.agents/skills/`.
---

# Skill Creator

Create skills that are focused, reusable, and aligned with this repository's
actual conventions.

Use `examples/template.md` when you need a concrete skeleton for a new skill.

## Location Policy

- [ ] Inspect the repository and existing skill folders before creating
      anything.
- [ ] If the repository already uses project-local skills under
      `.agents/skills/`, create or update the skill there.
- [ ] Keep the skill inside `.agents/skills/<skill-name>/`.
- [ ] Do not move an existing skill to a new location unless the user asks for
      that migration explicitly.

## Core Principles

1. **Build for a repeatable task**: Skills work best when they encode a process
   that should be followed consistently.
2. **Keep scope narrow**: Prefer small building blocks over one massive
   catch-all skill.
3. **Make triggering reliable**: Put both the capability and the activation
   context in the `description`.
4. **Use progressive disclosure**: Keep `SKILL.md` lean and move bulky material
   into `scripts/`, `references/`, `examples/`, or `assets/`.
5. **Stay grounded in the real repo**: Reference actual file paths, module
   names, and conventions instead of generic placeholder architecture.
6. **Default to English**: Write skill artifacts in English unless the user
   explicitly asks for another language.

## Creation Workflow

### 1. Understand the Skill

- Ask only for information that is truly missing.
- Clarify:
  - the job to be done,
  - the typical inputs,
  - the expected output,
  - and the quality bar or guardrails.
- If the request is already specific, do not over-question the user.

### 2. Choose the Correct Location

- Store every skill for this repository in `.agents/skills/<skill-name>/`.
- Follow the existing local structure instead of introducing alternate folders
  or external installation targets.
- State the chosen location clearly when handing work back to the user.

### 3. Plan the Reusable Contents

- Add `scripts/` when deterministic, repeated execution matters.
- Add `references/` or `examples/` when the skill needs templates, schemas, or
  examples that should not bloat `SKILL.md`.
- Add `assets/` only when files are meant to be copied or used in outputs.
- Do not create extra docs like `README.md`, `CHANGELOG.md`, or installation
  guides unless the user explicitly requests them.

### 4. Write the Frontmatter

- Use YAML frontmatter at the top of `SKILL.md`.
- Prefer minimal frontmatter:
  - `name`
  - `description`
- Do not add platform-specific metadata files or extra fields unless the user
  explicitly requests them for this repository.

#### `name`

- Must match the parent folder name exactly.
- Use lowercase letters, digits, and hyphens only.
- Do not start or end with a hyphen.
- Do not use consecutive hyphens.
- Keep it short and descriptive.

#### `description`

- Explain both:
  - what the skill does,
  - and when it should be used.
- Be specific enough that the skill can trigger correctly.
- Keep trigger information in the `description`, because it is the first thing
  read when deciding whether the skill applies.

Example:

```yaml
---
name: code-reviewer
description: Reviews code changes for bugs, style issues, and performance risks. Use when reviewing diffs, pull requests, or recently modified files before merge.
---
```

### 5. Write the Skill Body

Use imperative language. Keep the instructions action-oriented and easy to
scan.

Recommended structure:

1. Short context or goal
2. Checklist or ordered workflow
3. Decision rules using `IF` / `THEN`
4. Output standards
5. Pitfalls or non-goals

Good body characteristics:

- references real repository paths when relevant,
- avoids repeating trigger metadata unnecessarily,
- tells the agent how to use bundled resources,
- and stays concise enough to remain useful in context.

### 6. Add Optional Resources Carefully

- **`scripts/`**: Prefer executable helpers over repeatedly rewriting the same
  code. If a script supports `--help`, instruct the agent to use that instead of
  reading the whole file.
- **`references/`**: Use for detailed docs, schemas, or standards that should
  be loaded only when needed.
- **`examples/`**: Use for templates and ideal output skeletons.
- **`assets/`**: Use only for files that the skill copies or transforms.
- Do not add platform-specific metadata files unless the repository explicitly
  defines and uses them.

### 7. Audit Before Finalizing

Check every new or updated skill against this list:

- [ ] The skill solves one coherent, repeatable task.
- [ ] The folder location is `.agents/skills/<skill-name>/`.
- [ ] The folder name and frontmatter `name` match exactly.
- [ ] The `description` says what the skill does and when to use it.
- [ ] The skill has a valid YAML frontmatter block (crucial for trigger logic).
- [ ] The body is concise and operational, not essay-like.
- [ ] The skill is an actionable workflow, not merely a passive reference document or layout guide.
- [ ] The skill avoids using hardcoded absolute file paths (which break across environments) in favor of relative repo paths or real resources.
- [ ] Large supporting material lives outside `SKILL.md`.
- [ ] No stale platform names, outdated specs, or generic boilerplate remain.
- [ ] No unnecessary files were added.

### 8. Iterate After Real Use

- If the skill struggles on real tasks, refine it.
- Prefer improving trigger precision, structure, or bundled resources over
  adding long prose.
- When auditing an existing skill, fix incorrect folder assumptions, vague
  descriptions, stale references, and oversized instructions first.

## Anti-Patterns

- Missing YAML frontmatter, making the skill invisible to Swarm routing logic
- Using hardcoded absolute paths (e.g. `/home/user/Desktop/...`) instead of relative paths
- Writing passive reference documents (like layout dimensions) instead of actionable workflows
- Building a giant "do everything" skill
- Using vague descriptions like "helps with coding"
- Suggesting global, external, or platform-specific skill locations
- Treating `index.md` and `SKILL.md` as interchangeable without target-specific
  need
- Writing examples that do not match the repository's real structure
- Forcing agents to read long scripts instead of running them
- Adding README-style overhead that does not help the repository workflow
