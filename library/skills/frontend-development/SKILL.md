---
name: frontend-development
description: 'Workflow for building or changing user interfaces in the existing application, with states, accessibility, performance and a page audit. Use for pages, components, forms, animation and 3D.'
---

# Front-end development

1. **Find the pattern.** Locate the design tokens, the closest component, the data-fetching method and the tests. Reuse them.
2. **Specify.** Cover loading, empty, partial, error, success and no-permission states. For substantial design choices, `ui-ux-design-specialist` writes the specification first.
3. **Agree the contract.** Fix request and response types with the back end before building.
4. **Build.** `frontend-architect` owns the code. Use semantic HTML, server rendering by default and client code only for interaction.
5. **3D and motion.** Lazy-load, pause off screen, dispose of resources, give a static fallback and respect reduced motion.
6. **Check.**
   - Type check, lint and affected tests
   - `python3 ~/.claude/skills/frontend-development/scripts/page_audit.py <html files or build folder>`, fixing every ERROR
   - Keyboard-only pass, then 360px and 1440px widths if a browser is available
   - Before and after numbers for any speed claim

Not done until every state works with real data and no console errors. Say so if it was not checked in a browser. The audit reads static HTML only, so it cannot see contrast or client-rendered content.
