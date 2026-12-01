---
name: detailed-planner
description: Builds or extends implementation plans with explicit steps, file paths, reasons, and verification goals.
---

# Detailed Planner

## Goal

Produce implementation plans that are unambiguous enough for a developer to
execute directly.

## Guidance

1. Start from the existing repository structure, not generic assumptions.
2. Reference real file paths and current module names.
3. Include action, reason, detailed implementation notes, and verification for
   each substantial step.
4. Keep the plan aligned with existing documentation when naming or
   placement rules are involved.

## Decision Rules

- **IF** the feature is highly complex, **THEN** break it into multiple smaller phases.
- **IF** security is involved, **THEN** mandate a security review step.

## Output Standards

- MUST output a Markdown checklist with exact file paths.
- MUST include a Verification section for testing the plan.
