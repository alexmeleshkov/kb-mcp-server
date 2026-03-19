# CSS

**Version**: CSS3 (custom properties / variables)
**Ecosystem**: No preprocessor — plain CSS, single file
**Typing**: n/a

---

## Overview

CSS is used for all visual styling in [[db-chat-nl-master]]. The entire stylesheet is a single file at `frontend/src/styles/index.css`, imported once in `App.tsx`. No CSS modules, no Tailwind, no preprocessor — all selectors are global class-based. The design is built around Ipswich Town Football Club branding (navy primary colors).

---

## Characteristics

**Paradigms**:
- Component-scoped classes (`.sidebar`, `.chat-container`, `.message-bubble`)
- CSS custom properties (variables) for the entire design token system
- BEM-adjacent naming (e.g., `.sidebar-header`, `.logo-circle`, `.user-menu`)

**Strengths**:
- Zero build step, no compilation required
- CSS variables make theme changes a one-line edit in `:root`
- Works without JS — layout is pure CSS flexbox/grid

**Weaknesses**:
- Global namespace — no isolation between components
- No scoping means class name collisions possible at scale
- All styles in one large file (single `index.css`)

**Learning Curve**: easy
**Community Size**: very-large
**Job Market**: good

---

## Conventions & Style

### Naming Conventions

Hyphenated lowercase class names. Component containers are nouns (`.sidebar`, `.chat-messages`, `.message-bubble`), modifiers are suffixed (`.message-bubble.user`, `.message-bubble.assistant`, `.btn-primary`, `.btn-danger`).

### Design Token System

All colors, spacing, radius, and transitions defined as CSS custom properties in `:root`:

```css
:root {
  /* Ipswich Town Colors */
  --color-primary: #1a365d;        /* navy — sidebar background */
  --color-primary-dark: #142850;
  --color-primary-light: #2c5282;

  /* Accent */
  --color-accent: #3182ce;          /* blue — buttons, links */
  --color-accent-hover: #2b6cb0;

  /* Status */
  --color-success: #38a169;
  --color-error: #e53e3e;
  --color-warning: #d69e2e;

  /* Spacing scale */
  --spacing-xs: 0.25rem;
  --spacing-sm: 0.5rem;
  --spacing-md: 1rem;
  --spacing-lg: 1.5rem;
  --spacing-xl: 2rem;

  /* Border Radius */
  --radius-sm: 0.25rem;
  --radius-md: 0.5rem;
  --radius-lg: 1rem;
  --radius-full: 9999px;   /* pill shape */

  /* Transitions */
  --transition-fast: 150ms ease;
  --transition-normal: 300ms ease;
}
```

### Best Practices

- All color and spacing references use CSS variables — no hardcoded hex values outside `:root`
- `box-sizing: border-box` applied globally via `*, *::before, *::after`
- System font stack used (`-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, ...`) — no external font load

---

## Package Management

No package manager required for CSS. The file is directly imported in `App.tsx`:

```typescript
import './styles/index.css';
```

Vite handles the CSS processing in the build pipeline.

---

## Common Patterns

### Two-Panel App Layout

```css
.app {
  display: flex;
  height: 100vh;
}

.sidebar {
  width: 300px;           /* fixed 300px navy sidebar */
  background-color: var(--color-bg-sidebar);  /* #1a365d */
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
}

.main-content {
  flex: 1;
  overflow: hidden;
}
```

No responsive breakpoints — layout assumes desktop viewport (`body { overflow: hidden }`).

### Chat Message Bubble Styling

User and assistant messages distinguished via class modifiers on `.message-bubble`:
- `.message-bubble.user` — right-aligned, accent blue (`var(--color-accent)`) background
- `.message-bubble.assistant` — left-aligned, white background with border

### Sidebar Navigation Tabs

`.sidebar-tabs` uses flex column layout. Active tab state uses a `.active` modifier class applied by React state, toggling `background-color` and `color` to highlight the selected tab against the navy sidebar.

### Loading and Streaming Indicators

`.thinking-indicator` and `.progress-stage` classes animate text display during Claude's extended thinking phase. `.loading-spinner` is a CSS keyframe animation used on the loading gate page (`AuthWrapper` while `isLoading`).

---

## Testing

No CSS-specific testing tooling. Visual review only.

---

## Performance Tips

1. **Single file**: All ~1000+ lines of CSS loaded in one request — no multiple stylesheet round-trips.

2. **No @import**: CSS variables avoid repetitive value declarations; no `@import` chains that would block rendering.

3. **Transitions scoped to properties**: `transition: background-color var(--transition-fast)` instead of `transition: all` to avoid layout-triggering transitions.

---

## Common Libraries by Domain

**Styling**:
- Vanilla CSS only — no Tailwind, no CSS Modules, no styled-components
- Vite handles the bundling and inlining for production build

---

## Related

**Technologies in this language**: [[react]], [[vite]]
**Projects using this**: [[db-chat-nl-master]]
**Code snippets**: See `snippets/css/`
