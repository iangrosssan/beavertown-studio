---
name: agentic-retroalimentation
description: Scans all `.agents` folders across the ecosystem to extract successful skill patterns and anti-patterns, using these insights to continuously nurture and update the agent template. Use when the user requests to improve the agent ecosystem, update skill guidelines, or perform retroalimentation.
---

# Agentic Retroalimentation

This skill creates a feedback loop (retroalimentation) by learning from local project customizations and elevating those learnings to the active `.agents` template or starter repository. 

## The Goal
To ensure the skill set includes the most complete and battle-tested instructions on what makes a "good skill" versus a "bad skill", based on real-world usage in the repository's ecosystem.

## Workflow

### 1. Ecosystem Discovery
- [ ] Scan the git workspace ecosystem for all `.agents` folders.
- [ ] List all the customized skills found in `.agents/skills/` across these projects.

### 2. Analysis & Extraction
- [ ] Review the `SKILL.md` files of these local skills.
- [ ] **Identify successful patterns (Good Skills):**
  - Do they have YAML frontmatter with `name` and `description`?
  - Does the `description` contain clear trigger conditions (e.g., "Use when...")?
  - Are they referencing real, repository-relative file paths?
  - Do they have a clear step-by-step Execution Steps section?
- [ ] **Identify anti-patterns (Bad Skills):**
  - Are they missing YAML frontmatter entirely, making them invisible to Swarm routing logic?
  - Do they use hardcoded absolute paths that break across different environments?
  - Are they acting as passive reference documents rather than actionable workflows?
  - Are they bloated or referencing nonexistent project documentation files?

### 3. Nurturing the Starter / Active Template
- [ ] Locate the active template directory (`$AGENTS_STARTER_ROOT`, or the repository's `.agents/` directory).
- [ ] Update `.agents/skills/skill-creator/SKILL.md` with the newly discovered best practices and anti-patterns.
- [ ] Update `.agents/README_Agent.md` if any broader architectural improvements were discovered (such as path localizations or domain skill repurposing).
- [ ] Ensure guidelines explicitly define what constitutes a "good skill" and what should be avoided.

### 4. Downstream Alignment
- [ ] Identify local skills that exhibit anti-patterns (e.g., referencing stale/missing documentation paths).
- [ ] Automatically suggest or apply fixes for these local skills to align them with updated repository conventions.

## Decision Rules

- **IF** a skill lacks frontmatter, **THEN** flag it as an anti-pattern.
- **IF** a skill references a nonexistent file path (e.g. `project_context.md`), **THEN** rewrite the path to point to actual repository documentation.
- **IF** a skill lacks actionable steps, **THEN** rewrite it into a checklist.

## Output Standards

- MUST output updates directly to the active `.agents` skill set.
- MUST synchronize improvements across local project `.agents` folders.
