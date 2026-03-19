# Module Federation

**uses**: [[vite]], [[vite-plugin-federation]], [[react]]

---

## Overview

This app is a Webpack Module Federation remote (implemented via `@originjs/vite-plugin-federation`) that exposes 8 page components. It consumes 3 shared remotes: `libModule`, `uiModule`, `proxyModule`. Remote URLs are environment-switched at build time via `BUILD_ENV` env variable with 5 supported environments.

**Key characteristics**:
- Federation name: `accountsModule`
- Output file: `remoteEntry.js`
- Exposes 8 pages as named exports (see below)
- Consumes: `libModule` (utilities/stores), `uiModule` (UI components), `proxyModule` (API proxy)
- Shared dependencies (singleton): `mobx`, `react`, `react-dom`, `react-router-dom`
- Remote URLs are version-locked in production (using `package.json` version), branch-locked in staging
- Sentry source maps uploaded only in production build

---

## File Structure

```
vite.config.js                            # Federation config + Sentry plugin + build settings
src/
  App.jsx                                 # Root: useRoutes routing + auth guard + release version fetch
  Routs.jsx                               # Route definitions keyed by auth state + user meta
```

---

## Implementation Patterns

### 1. vite.config.js — Federation Configuration

**Exposed pages**:
```
'./LoginPage'                → src/pages/LoginPage
'./SignUpFlowsPage'          → src/pages/SignUpFlowsPage
'./ForgotPasswordPage'       → src/pages/ForgotPasswordPage
'./ResetPasswordPage'        → src/pages/ResetPasswordPage
'./SuccessResetPasswordPage' → src/pages/SuccessResetPasswordPage
'./SubscriptionsPage'        → src/pages/SubscriptionsPage
'./UpgradePage'              → src/pages/UpgradePage
'./PlansPage'                → src/pages/PlansPage
```

**Remote URL strategy by environment**:

| `BUILD_ENV` | URL pattern |
|---|---|
| `production` | `https://dzfa1uifb0sb6.cloudfront.net/builds-store/{module}/v{version}/assets/remoteEntry.js` |
| `staging` | `https://dzfa1uifb0sb6.cloudfront.net/build-store-beta/staging/{module}/{branch}/assets/remoteEntry.js` |
| `staging-2` | `build-store-beta/staging-2/...` |
| `staging-3` | `build-store-beta/staging-3/...` |
| `dev` | AWS Amplify URLs: `{branch}.d2zobwe5uuao53.amplifyapp.com` (proxy), `d2f9dlll2utalu.amplifyapp.com` (lib), `d36696kjei9opm.amplifyapp.com` (ui) |

**Build settings**:
- `modulePreload: false` — required for MFE remotes
- `target: 'esnext'`
- `cssCodeSplit: false`
- `sourcemap: BUILD_ENV === 'production'`

**Sentry**: `@sentry/vite-plugin` with `authToken` only in production. Org: `gipper-media-inc-01c776fb2`, project: `sentry-frontend`.

### 2. App.jsx — Runtime Bootstrap

**Release version**: On mount, fetches `GET /api/release_versions` (no-store cache) → stores `version_number` in `LocalStorage('releaseVersionsApi')`. This is appended to API calls like plans and sign-in to ensure version-appropriate responses.

**Auth guard**: If `userToken` exists but `userStore.userInfo.id` is not yet loaded, shows loading state.

**Can-use-site guard**: If user has no workspace or `can_use_site === false`, shows a dev alert (this check is only for development module context).

**Routing**: `useRoutes(routes(userToken, currentUser, meta))` — routes function takes auth state and user meta to return appropriate route config.

**Toast**: `ToastProvider` wraps the routing output at app root level.

---

## Dependencies

**NPM packages**:
- `@originjs/vite-plugin-federation` — Module Federation for Vite
- `@sentry/vite-plugin` — source map upload

**Shared modules** (singleton across host + remotes):
- `mobx`
- `react` + `react-dom`
- `react-router-dom`

---

## Integration Points

**Host app**: The host application loads `accountsModule/remoteEntry.js` and lazily imports page components (e.g., `import('accountsModule/LoginPage')`).

**libModule**: Provides: `LocalStorage`, `userStore`, `getENV`, `checkDeviceIsDesktop`, `fetcher`, `fetchWithAuth`, `useSessionStorage`, `AWSManager`, `imageConverter`, `checkIsFieldhouseAuth`, `useSyncUser`, and more.

**uiModule**: Provides: `Button`, `EmailInput`, `PasswordInput`, `Label`, `Checkbox`, `TabItem`, `TabsContainer`, `ToastProvider`, `Icons`, `ColorPicker`, `SignUpLogoCard`, `IconButton`, `Divider`.

**proxyModule**: API proxy functions (e.g., `proxyModule` in remote URLs).

---

## ac-module Implementation

The `branchName` variable is hardcoded as `'main'` in `vite.config.js` — staging remotes always pull from the `main` branch of sibling modules. `BUILD_ENV` must be set at build time; defaults to `'dev'` if not set. The production CloudFront bucket `dzfa1uifb0sb6.cloudfront.net` hosts all built remote artifacts.

---

## Related

**Technologies**: [[vite]], [[vite-plugin-federation]], [[aws-cloudfront]], [[sentry]], [[react]]
**Projects**: [[ac-module]]
