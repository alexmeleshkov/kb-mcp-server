# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Module Federation Remote with Environment-Switched Remote URLs

**Category**: Architecture
**Location**: `vite.config.js`
**Description**: The project is configured as a Vite Module Federation remote that exposes 8 pages (`remoteEntry.js`) and consumes three external remotes (`libModule`, `uiModule`, `proxyModule`). Remote URLs are selected at build time by reading `BUILD_ENV` from `process.env`, with separate URL generators for `production`, `staging`, `staging-2`, `staging-3`, and `dev`. Shared packages (`mobx`, `react`, `react-dom`, `react-router-dom`) are declared once so each environment only loads them once across all federated modules. Sentry source-map upload is gated to the production build so staging builds stay fast.

```javascript
// vite.config.js
const awsLinks = () => ({
  proxyModule: `https://dzfa1uifb0sb6.cloudfront.net/builds-store/proxy-module/v${version}/assets/remoteEntry.js`,
  libModule:   `https://dzfa1uifb0sb6.cloudfront.net/builds-store/lib-module/v${version}/assets/remoteEntry.js`,
  uiModule:    `https://dzfa1uifb0sb6.cloudfront.net/builds-store/ui-module/v${version}/assets/remoteEntry.js`,
});

const stagingLinks = () => ({
  proxyModule: `https://dzfa1uifb0sb6.cloudfront.net/build-store-beta/staging/proxy-module/${branchName}/assets/remoteEntry.js`,
  // ... libModule, uiModule same pattern
});

const remotes = {
  production: awsLinks(),
  staging:    stagingLinks(),
  'staging-2': staging2Links(),
  'staging-3': staging3Links(),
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
          './SignUpFlowsPage':          './src/pages/SignUpFlowsPage',
          './ForgotPasswordPage':       './src/pages/ForgotPasswordPage',
          './ResetPasswordPage':        './src/pages/ResetPasswordPage',
          './SuccessResetPasswordPage': './src/pages/SuccessResetPasswordPage',
          './SubscriptionsPage':        './src/pages/SubscriptionsPage',
          './UpgradePage':              './src/pages/UpgradePage',
          './PlansPage':               './src/pages/PlansPage',
        },
        remotes: remotes[buildENV],
        shared: ['mobx', 'react', 'react-dom', 'react-router-dom'],
      }),
      sentryVitePlugin({
        authToken: buildENV === 'production' ? SENTRY_AUTH_TOKEN : undefined,
        // ...
      }),
    ],
    build: {
      modulePreload: false,   // required for federation
      target: 'esnext',
      cssCodeSplit: false,
      sourcemap: buildENV === 'production',
    },
  };
});
```

**Reuse potential**: Any Vite-based micro-frontend that needs to expose pages to a shell application and consume shared remote libraries. The multi-environment URL table pattern avoids duplicating config files or relying on `.env` files per environment.

---
