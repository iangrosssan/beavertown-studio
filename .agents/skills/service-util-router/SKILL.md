---
name: service-util-router
description: Routes content-generation tasks to the correct module in the social media pipeline without inventing a wider service architecture. Use when a feature or bug needs to map to `pipeline/`, `utils/`, or `config/` with the actual project structure.
---

# Service Utility Router — Social Pipeline

## Goal
Route a content task to the right file and helper in the repository without creating a generic backend service layer that this project does not have.

## Workflow
- [ ] Determine the stage of the pipeline: generation, background, hashtags, publishing, or carousel.
- [ ] Check the real module in `pipeline/` and the config files under `config/` before suggesting a route.
- [ ] Confirm whether the work belongs in `main.py`, a specific pipeline module, or a utility helper.
- [ ] Keep the fix localized to the existing system structure.

## Decision Rules
- **IF** the task is about content generation, **THEN** route it to `pipeline/content.py` or the active prompt manager.
- **IF** the task is about image rendering or publishing, **THEN** route it to `pipeline/text_overlay.py`, `pipeline/publisher.py`, or the relevant output helper.
- **IF** the task is about configuration, **THEN** route it to `config/` or the platform metadata files.
- **IF** the proposed route would add a new service layer or API boundary not present in the repo, **THEN** reject it.

## Output Format
Return a route table:
1. `Task`
2. `Target module`
3. `Reason`
4. `Validation check`

## Boundaries
- This is a content pipeline, not a generic microservice platform.
- Do not invent architectural abstractions that are not present in the actual repo.
