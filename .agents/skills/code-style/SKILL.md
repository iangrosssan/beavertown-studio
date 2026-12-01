---
name: code-style
description: Audits and enforces aesthetic coding standards such as top-down ordering, consolidated import grouping, and style consistency.
---

# Code Style Guidelines

These guidelines maintain a consistent aesthetic across the codebase. Focus on professional readability and maintainability.

## 1. Top-Down Ordering
Ensure source files are organized for top-to-bottom readability:
1.  **Imports**: All import statements must be flushed to the top.
2.  **Constants & Config**: Global themes, constants, variables.
3.  **Setup / Init**: Initialization of models, views, or logic structures.
4.  **Main Logic**: Core logic or classes.
5.  **Helpers**: Smaller utility functions and event handlers.

## 2. Import Grouping & Order
Imports should be grouped logically:
1.  Standard Library/Core
2.  Third-Party Libraries
3.  Local/Project Modules

**Rule**: Always move imports to the very top. 

## 3. Aesthetic Standards
- **Consistency**: Use the same casing conventions (camelCase, snake_case) as the surrounding file.
- **Modularity**: Avoid huge files; break logic down clearly.

## 4. Commenting Standards
- **Intent-First**: Comments should explain *why* a specific decision was made.
- **Header Blocks**: Major sections should be demarcated with a standard separator comment line.



## Decision Rules

- **IF** imports are scattered, **THEN** group them at the top of the file.
- **IF** variable naming is inconsistent, **THEN** enforce standard casing (camelCase/snake_case).

## Output Standards

- MUST not alter the AST logic, only aesthetics.
- MUST output cleanly formatted code.
