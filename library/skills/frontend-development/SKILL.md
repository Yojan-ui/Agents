---
name: frontend-development
description: 'Workflow for building or changing user interfaces: states, accessibility, speed, a look in a real browser. Use for pages, components, forms, animation and 3D.'
---

# Front-end development

1. **Find the pattern.** Locate the design tokens, the closest component, the data-fetching method and the tests. Reuse them.
2. **Specify.** Cover loading, empty, partial, error, success and no-permission states. For substantial design choices, `ui-ux-design-specialist` writes the specification first.
3. **Agree the contract.** Fix request and response types with the back end before building.
4. **Build.** `frontend-architect` owns the code. Use semantic HTML, server rendering by default and client code only for interaction.
5. **3D and motion.** Lazy-load, pause off screen, dispose of resources, give a static fallback and respect reduced motion.
6. **Look at it.** `python3 ~/.claude/skills/frontend-development/scripts/page_look.py <address or file> --out <folder>` opens the page in a real browser at 360 and 1440 pixels. It photographs the page and reports script errors, sideways scroll, contrast, missing labels, hidden keyboard focus and layout shift. Fix every ERROR, then open the pictures. Say what looks dull, crowded or uneven, change it and look again. Two rounds are normal. Add `--dark` if there is a dark theme, and photograph the page before you start when you are improving an old one.
7. **Check.** Type check, lint and affected tests, every state with real data, and before and after numbers for any speed claim. Without a browser, `page_audit.py` beside it reads static HTML only.

Not done until somebody has seen it. Say so if nobody could.
