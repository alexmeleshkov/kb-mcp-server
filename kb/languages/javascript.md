# JavaScript

**Version**: ES2022+ (build target: esnext)
**Ecosystem**: npm
**Typing**: dynamic (no TypeScript — plain `.js` / `.jsx` throughout)

---

## Overview

JavaScript is the only language in this codebase. All source files are `.jsx` (React components) or `.js` (helpers, config). The project uses ES Modules (`"type": "module"` in `package.json`) and targets `esnext` in the Vite build, meaning no downleveling — browsers must support native ESM.

---

## Characteristics

**Paradigms**:
- Functional (hooks, helper functions as named exports)
- Reactive / observer pattern via MobX

**Strengths**:
- Native ESM with top-level imports — no bundler workarounds needed
- React JSX colocated in `.jsx` files — no separate template files
- Dynamic typing speeds up iteration on UI state

**Weaknesses**:
- No compile-time type checking — prop types are not declared (no PropTypes or TypeScript)
- Cross-federation imports (`libModule/*`, `uiModule/*`) are unresolved at lint time

**Learning Curve**: easy-medium
**Community Size**: very-large
**Job Market**: excellent

---

## Conventions & Style

### Naming Conventions

- **Files/folders**: PascalCase for components (`LoginPageForm.jsx`), camelCase for hooks (`useStepper.jsx`) and helpers (`trackAnalyticsEvents.js`)
- **Components**: PascalCase function names matching the filename
- **Hooks**: `use` prefix, camelCase (`useCommonUserSignUpForm`, `useStepperSession`)
- **Helper exports**: `export const camelCaseName = ...` — named exports only, no default exports from helpers
- **Pages**: default export from each page's `index.jsx`, named via the folder (e.g., `LoginPage`)

### Code Style

- ESLint 8 with `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`
- Lint command: `eslint . --ext js,jsx --report-unused-disable-directives --max-warnings 0`
- Arrow functions preferred for component definitions
- `observer()` wrapper from `mobx-react-lite` applied at the component level, not HOC chain

### Best Practices

- All helpers are pure named-export functions — no class-based utilities
- Auth-aware fetch: call `isUserAuthorized()` at dispatch time, not at import time, to pick `fetchWithAuth` vs `fetchWithoutAuth`
- Environment values accessed via `getENV` federation remote — no direct `import.meta.env` calls in components
- URL-based flow detection via `window.location.pathname.includes(...)` in `getFlowInfo.js`

---

## Package Management

**Primary Tool**: npm

```bash
npm install
npm run dev           # Vite dev server on port 5002
npm run devBuild      # watch-mode build + preview server (dev.js)
npm run build         # BUILD_ENV=dev vite build
npm run build:production
npm run build:staging
npm run build:staging-2
npm run build:staging-3
npm run lint
```

**Alternative Tools**: none (no yarn/pnpm lockfile present)

---

## Common Patterns

### Auth-Aware Fetch Dispatch

`src/helpers/trackAnalyticsEvents.js` — the tracking helper selects the fetch function at call time:

```js
const fetchFn = isUserAuthorized() ? fetchWithAuth : fetchWithoutAuth;
fetchFn(URL, 'POST', body);
```

`fetchWithoutAuth` (`src/helpers/fetchWithoutAuth.js`) handles 401 by clearing `auth_token` from LocalStorage and hard-redirecting to `/sign_up`.

### URL-Path Flow Router

`src/helpers/getFlowInfo.js` determines which sign-up sub-flow to run by inspecting `window.location.pathname`:

```js
// stripe → onboarding → invited → plan-name-based free/paid
const isStripe = window.location.pathname.includes('sign_up_stripe_user');
```

Returns `{ screenIndex, name }` used to seed stepper initial state.

### MobX Observer Component

All stateful top-level components are wrapped with `observer()`:

```js
import { observer } from 'mobx-react-lite';
const App = observer(() => { ... });
```

Stores are imported directly from federation remotes (`libModule/userStore`).

### Federation Remote Imports

Non-local modules are imported as Module Federation specifiers — resolved at runtime, not bundled:

```js
import { userStore } from 'libModule/userStore';
import { ToastProvider } from 'uiModule/ToastProvider';
import { pagesList } from 'proxyModule/pagesList';
```

These resolve to `libModule`, `uiModule`, `proxyModule` remotes declared in `vite.config.js` — URLs differ per `BUILD_ENV`.

### React Suspense for Lazy Pages

All routes in `Routs.jsx` wrap the page element in `React.Suspense`:

```jsx
<React.Suspense fallback={<div>Loading...</div>}>
  <Element />
</React.Suspense>
```

### b64 to File Conversion

`src/helpers/b64ToFile.js` — converts base64 data URLs to `File` objects for S3 upload:

```js
export const b64ToFile = async (b64, name) => {
  const res = await fetch(b64);
  const blob = await res.blob();
  return new File([blob], name, { type: 'image/png' });
};
```

---

## Testing

**Recommended Framework**: none configured (no test scripts in `package.json`, no test files in source)

---

## Performance Tips

1. **esnext target, no modulePreload**: `vite.config.js` sets `modulePreload: false` and `target: 'esnext'` — avoids preload link injection, letting the host shell manage loading order.
2. **CSS code split disabled**: `cssCodeSplit: false` produces a single CSS bundle — required for Module Federation remotes to avoid style injection races.
3. **Shared dependencies**: `mobx`, `react`, `react-dom`, `react-router-dom` are declared `shared` in the federation config — loaded once across all remotes, not duplicated per remote.

---

## Common Libraries by Domain

**UI Framework**:
- `react` ^18.2.0 — component model
- `react-dom` ^18.2.0 — DOM rendering via `createRoot`
- `mobx` ^6.7.0 — observable state
- `mobx-react-lite` ^3.4.0 — `observer()` hook binding

**Routing**:
- `react-router-dom` ^6.23.1 — `useRoutes`, `useNavigate`, `NavLink`, `Navigate`

**Payments**:
- `@stripe/react-stripe-js` ^2.7.3 — `Elements`, `CardElement`, `useStripe`, `useElements`
- `@stripe/stripe-js` ^4.1.0 — `loadStripe` promise

**Auth / Bot Protection**:
- `react-google-recaptcha` ^3.1.0 — reCAPTCHA v2 widget

**Build**:
- `vite` ^5.2.0 — dev server and bundler
- `@vitejs/plugin-react` ^4.2.1 — React Fast Refresh
- `@originjs/vite-plugin-federation` ^1.3.5 — Module Federation remote
- `@sentry/vite-plugin` ^3.2.2 — source map upload on production builds

**Linting**:
- `eslint` ^8.57.0
- `eslint-plugin-react` ^7.34.1
- `eslint-plugin-react-hooks` ^4.6.0
- `eslint-plugin-react-refresh` ^0.4.6

---

## Related

**Technologies in this language**: [[react]], [[mobx]], [[vite]], [[stripe]], [[react-router-dom]], [[react-google-recaptcha]], [[vite-plugin-federation]], [[sentry]]
**Projects using this**: [[ac-module]]
**Code snippets**: See `snippets/javascript/`
**Experts**: none documented
