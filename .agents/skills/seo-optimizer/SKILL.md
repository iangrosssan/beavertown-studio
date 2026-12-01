---
name: seo-optimizer
description: Analyzes and enhances social media content generation pipelines (specifically prompts and agent logic) to maximize online exposure, algorithmic reach, and SEO optimization for the generated posts. Focuses heavily on hashtag strategy and content structure. Use when the user requests SEO improvements for the generated content, hashtags, or ways to increase organic reach for social media posts.
---

# Social Media Content SEO Optimizer

This skill focuses on optimizing the AI agent pipelines and prompts used to generate social media posts to ensure the resulting content achieves maximum algorithmic reach and online exposure. It focuses on optimizing the actual content produced (text, hashtags, metadata) rather than traditional web codebase SEO.

## Core Responsibilities

1. **Prompt Optimization**: Review and enhance AI prompts (e.g., `config/prompts/content.md`, `config/prompts/hashtags.md`) to instruct the LLMs to generate highly discoverable, engaging, and algorithm-friendly text.
2. **Hashtag Strategy**: Implement and refine features for intelligent hashtag generation, including mixing trending tags, balancing broad/niche tags, and formatting them optimally for specific platforms.
3. **Alternative Content Structures**: Propose alternative ways to format or "build" the post content (e.g., adding hooks, calls to action, keyword density, spacing, or utilizing different media formats) to improve user retention and platform distribution.

## Execution Steps

### 1. Analyze Current Content Prompts
- Review the existing prompt files (e.g., `config/prompts/content.md`, `config/prompts/hashtags.md`) used for content generation.
- Identify weaknesses in how the prompt instructs the LLM to handle discoverability, keywords, and engagement hooks.

### 2. Hashtag & Keyword Enhancement
- Update the hashtag generation logic/prompt to include specific constraints:
  - Mix of high-volume, medium-volume, and hyper-niche hashtags.
  - Ensuring deep relevance to the post's core topic and visual assets.
  - Avoiding generic, banned, or shadow-banned hashtags.
- Inject instructions for the text generator to naturally weave in primary keywords within the first few lines (the "hook").

### 3. Structural Improvements for Exposure
- Suggest alternative ways to assemble the final post. For example:
  - Formatting captions for better readability (bullet points, clear line breaks).
  - Injecting strong Call-to-Actions (CTAs) to drive engagement signals (saves, shares, comments), which heavily influence algorithmic exposure.
  - Incorporating alt-text strategies for image assets if supported by the publishing pipeline.

### 4. Implementation
- Edit the corresponding `.md` prompt files or Python agent modules.
- Ensure any changes maintain the required JSON output schemas or pipeline compatibility.
- Summarize the strategic changes and their expected impact on social media SEO.

## Output Expectations
- A detailed breakdown of the changes made to the prompts or agent logic.
- An explanation of why these changes will improve online exposure and algorithm performance for the generated posts.

## Decision Rules

- **IF** hashtags are too generic, **THEN** replace them with niche-specific tags.
- **IF** the hook is weak, **THEN** rewrite the first line to be engaging.

## Output Standards

- MUST output a refined prompt or content block.
- MUST include a mix of broad and niche keywords.
