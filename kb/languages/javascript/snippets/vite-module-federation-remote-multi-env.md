# Vite Module Federation Remote with Multi-Environment Remote URLs

**Language**: javascript
**Technology**: vite-plugin-federation
**Feature**: module-federation
**Source project**: ac-module
**Key files**: vite.config.js

---

## Overview

Configures a Vite app as a Module Federation **remote** that exposes 8 pages and consumes 3 remote modules (libModule, uiModule, proxyModule). Remote URLs are switched per environment (dev, staging, staging-2, staging-3, production) using a single `BUILD_ENV` environment variable. Sentry source-map upload is gated to production only using the same variable.

Use this pattern when you need a micro-frontend remote that must connect to different upstream remotes depending on the deployment environment, with no code branching at runtime.

## Code

```javascript
// vite.config.js
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import federation from '@originjs/vite-plugin-federation';
import { sentryVitePlugin } from '@sentry/vite-plugin';
import process from 'process';
import packageJson from './package.json';

const { version } = packageJson;
const branchName = 'main';

const awsLinks = () => ({
  proxyModule: `https://dzfa1uifb0sb6.cloudfront.net/builds-store/proxy-module/v${version}/assets/remoteEntry.js`,
  libModule:   `https://dzfa1uifb0sb6.cloudfront.net/builds-store/lib-module/v${version}/assets/remoteEntry.js`,
  uiModule:    `https://dzfa1uifb0sb6.cloudfront.net/builds-store/ui-module/v${version}/assets/remoteEntry.js`,
});

const stagingLinks = () => ({
  proxyModule: `https://dzfa1uifb0sb6.cloudfront.net/build-store-beta/staging/proxy-module/${branchName}/assets/remoteEntry.js`,
  libModule:   `https://dzfa1uifb0sb6.cloudfront.net/build-store-beta/staging/lib-module/${branchName}/assets/remoteEntry.js`,
  uiModule:    `https://dzfa1uifb0sb6.cloudfront.net/build-store-beta/staging/ui-module/${branchName}/assets/remoteEntry.js`,
});

const devLinks = () => ({
  proxyModule: `https://${branchName}.d2zobwe5uuao53.amplifyapp.com/assets/remoteEntry.js`,
  libModule:   `https://${branchName}.d2f9dlll2utalu.amplifyapp.com/assets/remoteEntry.js`,
  uiModule:    `https://${branchName}.d36696kjei9opm.amplifyapp.com/assets/remoteEntry.js`,
});

const remotes = {
  production: awsLinks(),
  staging:    stagingLinks(),
  // staging-2 and staging-3 follow the same pattern with different paths
  dev:        devLinks(),
};

export default defineConfig(() => {
  const buildENV = process.env.BUILD_ENV || 'dev';

  return {
    plugins: [
      react(),
      federation({
        name: 'accountsModule',
        filename: 'remoteEntry.js',
        exposes: {
          './LoginPage':               './src/pages/LoginPage',
          './SignUpFlowsPage':         './src/pages/SignUpFlowsPage',
          './ForgotPasswordPage':      './src/pages/ForgotPasswordPage',
          './ResetPasswordPage':       './src/pages/ResetPasswordPage',
          './SuccessResetPasswordPage':'./src/pages/SuccessResetPasswordPage',
          './SubscriptionsPage':       './src/pages/SubscriptionsPage',
          './UpgradePage':             './src/pages/UpgradePage',
          './PlansPage':               './src/pages/PlansPage',
        },
        remotes: remotes[buildENV],           // environment-switched remote map
        shared: ['mobx', 'react', 'react-dom', 'react-router-dom'],
      }),
      sentryVitePlugin({
        authToken: buildENV === 'production' ? SENTRY_AUTH_TOKEN : undefined,
        org: 'gipper-media-inc-01c776fb2',
        project: 'sentry-frontend',
        sourcemaps: { assets: './dist/**', ignore: ['**/*'] },
        release: { name: version },
        telemetry: false,
      }),
    ],
    build: {
      emptyOutDir: true,
      modulePreload: false,
      target: 'esnext',
      cssCodeSplit: false,
      sourcemap: buildENV === 'production',
    },
  };
});
```

## How It Works

1. **Remote URL maps per environment** — each helper function (`awsLinks`, `stagingLinks`, `devLinks`, etc.) returns an object of `{ moduleName: remoteEntryUrl }`. Production URLs are versioned via `package.json` version; staging URLs use a branch name; dev URLs point to AWS Amplify preview deployments.
2. **`BUILD_ENV` selects the map** — `process.env.BUILD_ENV` (set by the CI pipeline) indexes into the `remotes` lookup. Defaults to `'dev'` for local work.
3. **Exposes 8 pages as federation endpoints** — the `exposes` map makes each page importable by the host shell as `accountsModule/LoginPage`, etc.
4. **Shared singleton modules** — `shared: ['mobx', 'react', 'react-dom', 'react-router-dom']` prevents duplicate instances across the micro-frontend boundary.
5. **Sentry gating** — `authToken` is passed only in production, so staging builds do not upload source maps or trigger Sentry releases.

## Usage

```bash
# Local development (connects to Amplify preview remotes)
npm run dev

# Build for staging
BUILD_ENV=staging npm run build

# Build for production (versioned CloudFront URLs + Sentry source map upload)
BUILD_ENV=production npm run build
```

## Related

- Technology: [[vite-plugin-federation]]
- Technology: [[vite]]
- Technology: [[sentry]]
- Feature: [[module-federation]]
- Project: [[ac-module]]
