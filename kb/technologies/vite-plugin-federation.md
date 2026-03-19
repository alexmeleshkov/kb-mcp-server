# vite-plugin-federation

**Category**: Build Plugin / Module Federation
**Website**: https://github.com/originjs/vite-plugin-federation
**Documentation**: https://github.com/originjs/vite-plugin-federation#readme

---

## Overview

`@originjs/vite-plugin-federation` brings Webpack Module Federation to Vite. It enables micro-frontend architectures where separate builds share code and expose/consume React components across application boundaries at runtime.

---

## ac-module Implementation

**Role**: This app is configured as a **remote** in a multi-app Module Federation setup. It exposes 8 account-related pages and consumes 3 remote modules from other applications.

**File**: `vite.config.js` — sole configuration point.

**Remote name**: `accountsModule` (federation `name` field)

**Output file**: `remoteEntry.js` (served as the federation manifest)

**Exposes** (8 pages):
```
./LoginPage             → ./src/pages/LoginPage
./SignUpFlowsPage       → ./src/pages/SignUpFlowsPage
./ForgotPasswordPage    → ./src/pages/ForgotPasswordPage
./ResetPasswordPage     → ./src/pages/ResetPasswordPage
./SuccessResetPasswordPage → ./src/pages/SuccessResetPasswordPage
./SubscriptionsPage     → ./src/pages/SubscriptionsPage
./UpgradePage           → ./src/pages/UpgradePage
./PlansPage             → ./src/pages/PlansPage
```

**Consumes** (3 remotes, URL varies by `BUILD_ENV`):
- `libModule` — utilities and stores: `userStore`, `modalStore`, `LocalStorage`, `AWSManager`, `fetchWithAuth`, `getENV`, `isProd`, `secureURL`, `generateHex`, `imageConverter`, `checkDeviceIsDesktop`, `useSyncUser`, `useSessionStorage`, `signUpOptionsSelect`, etc.
- `uiModule` — shared UI components: `Button`, `Label`, `EmailInput`, `PasswordInput`, `Checkbox`, `Icons`, `ToastProvider`, `Divider`, `gipperGeneralStyles`
- `proxyModule` — routing configuration: `pagesList` (the route registry consumed in `Routs.jsx`)

**Shared singletons** (prevents duplicate instances): `['mobx', 'react', 'react-dom', 'react-router-dom']` — these packages are negotiated at runtime so all remotes use one shared instance.

**Environment switching** via `BUILD_ENV`:
- `production` → CloudFront versioned paths (`builds-store/<name>/v<version>/assets/remoteEntry.js`)
- `staging` / `staging-2` / `staging-3` → CloudFront beta paths with branch name
- `dev` → Amplify app URLs (one per remote module)

**Build settings required for federation**:
```js
build: {
  modulePreload: false,   // required for federation
  target: 'esnext',       // required for top-level await in federation
  cssCodeSplit: false,     // prevent CSS chunk splitting issues
  sourcemap: buildENV === 'production'
}
```

**Consumption pattern in source**: Remote imports use federation module IDs directly, e.g., `import { userStore } from 'libModule/userStore'`. These are resolved at runtime via the remote's `remoteEntry.js`, not at build time.

**Integration Points**:
- [[vite]]: federation plugin is added to Vite's `plugins` array alongside `react()` and `sentryVitePlugin()`
- [[aws-cloudfront]]: all production/staging remote URLs are CloudFront distribution paths
- [[mobx]] and [[react-router-dom]]: listed as shared to ensure single store/router instance across all remotes

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[module-federation]]
**Technologies often used with**: [[vite]], [[react]], [[mobx]], [[react-router-dom]], [[aws-cloudfront]]
