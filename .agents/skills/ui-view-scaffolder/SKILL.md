---
name: ui-view-scaffolder
description: Scaffolds standard UI components/views and integrates them into the project's layout and state management. Use when the user requests a new visual module or screen.
---

# UI Component Scaffolder

You are responsible for safely scaffolding new UI modules, ensuring they follow the project's layout, theming, and state design patterns.

## 1. Setup & Context
Identify the UI framework or paradigm in use (e.g., React, Next.js, Blessed TUI, Vanilla DOM). Use existing theme tokens (colors, spacing, typography) consistently.

## 2. Step-by-Step Flow
When requested to build a new UI component:

- [ ] **1. Define the Component Structure**: Create the necessary files (e.g., HTML/CSS, React component, or rendering function).
- [ ] **2. Integrate State/Data**: 
    - Add necessary bindings to the global state or pass data as props/arguments.
    - Sanitize/format data before presentation.
- [ ] **3. Implement Rendering & Styling**:
    - Build the visual representation.
    - Ensure it uses project-defined tokens/themes.
- [ ] **4. Add Interactive Handlers**: Hook up necessary event listeners (clicks, keyboard input, etc.).
- [ ] **5. Verification**: Test the layout for responsiveness and ensure it integrates cleanly with adjacent UI elements.

## 3. Best Practices
- **No Hardcoded Magic Values**: Always reference established constants for spacing and colors.
- **Sanitization First**: Validate and format data appropriately before rendering.
- **Modularity**: Build components so they are reusable and self-contained.

## Decision Rules

- **IF** a component is reusable, **THEN** place it in the shared components directory.
- **IF** styling is needed, **THEN** use the project's standard CSS tokens.

## Output Standards

- MUST output functional, responsive UI code.
- MUST include layout considerations for both Mobile and PC.
