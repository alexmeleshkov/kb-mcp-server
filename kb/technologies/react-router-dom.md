# React Router DOM

**Category**: Library / Client-Side Routing
**Website**: https://reactrouter.com
**Documentation**: https://reactrouter.com/en/main

---

## Overview

React Router DOM v6 provides client-side routing for React SPAs, including declarative route definitions, programmatic navigation, and link components.

---

## ac-module Implementation

**Role**: Client-side routing for the accounts module. Routes are defined declaratively and driven by a combination of auth state, user metadata, and remote page list from the `proxyModule` federation remote.

**Version**: v6 (uses `useRoutes`, `useNavigate`, `Navigate` — v6 API). Declared as `shared` in `vite.config.js` so the same instance is shared across all Module Federation remotes.

**Files**:
- `src/main.jsx` — mounts `<BrowserRouter as Router>` wrapping `<App>`; single router for the entire module
- `src/App.jsx` — calls `useRoutes(routes(userToken, currentUser, meta))` to render the active route
- `src/Routs.jsx` — builds route config arrays; `routes()` function returns one of three route sets depending on state
- `src/pages/LoginPage/components/LoginPageForm/LoginPageForm.jsx` — uses `useNavigate` to redirect after login; uses `Link` for forgot-password and sign-up navigation
- `src/pages/ForgotPasswordPage/components/ForgotPasswordContent/ForgotPasswordContent.jsx` — uses `useNavigate` for post-form redirect
- `src/pages/SubscriptionsPage/components/CompletePurchaseModal/CompletePurchaseModal.jsx` — uses `useNavigate` to redirect after successful purchase modal close

**Route config pattern** (`Routs.jsx`): `routes()` computes one of three outcomes:
1. **Restricted routes**: onboarding in progress → only `/onboarding`; Stripe user needs org type → only `/sign_up_stripe_user`; Fieldhouse external auth → only `/login`
2. **Authenticated routes**: page list from `proxyModule/pagesList['private']`, merged with local page components
3. **Public routes**: page list from `proxyModule/pagesList['public']`, merged with local page components; default `*` → `/sign_up`

**Remote page list integration**: `pagesList` is imported from `proxyModule/pagesList` (a Module Federation remote). Local pages override remote elements by key match: `let Element = localPages[key] || routObject.element`. This means the host shell's route definitions control paths and fallbacks while this module provides the components.

**`React.Suspense` wrapping**: All route elements are wrapped in `<React.Suspense fallback={<div>Loading...</div>}>` in `getRoutes()` to handle lazy-loaded remote components.

**Redirect defaults**:
- Authenticated with no restricted routes → `<Navigate to="/graphics" />` (main app)
- Unauthenticated → `<Navigate to="/sign_up" />`
- Post-login → redirects to `custom_redirect` LocalStorage value if set, else `/graphics`

**Integration Points**:
- [[vite-plugin-federation]]: `react-router-dom` is in the `shared` array — same router instance used by all remotes
- [[mobx]]: `App.jsx` reads `userStore` to build `routes()` arguments; route rendering is inside an `observer()` component
- All page-level navigations via `useNavigate` post-API-call

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[user-login]], [[user-registration]], [[password-reset]], [[module-federation]]
**Technologies often used with**: [[react]], [[mobx]], [[vite-plugin-federation]]
