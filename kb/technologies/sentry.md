# Sentry

**Category**: Error Monitoring / Observability Service
**Website**: https://sentry.io
**Documentation**: https://docs.sentry.io

---

## Overview

Sentry captures unhandled errors and performance traces in production applications. The Vite plugin automates source map upload so stack traces in Sentry point to original source lines.

---

## ac-module Implementation

**Role**: Production error tracking with automatic source map upload on production builds. Integrated exclusively via the Vite build plugin — no runtime SDK calls appear in application source files.

**File**: `vite.config.js` — only integration point.

**Plugin**: `@sentry/vite-plugin` — added to Vite's `plugins` array alongside `react()` and `federation()`.

**Configuration**:
- `authToken`: only set when `buildENV === 'production'`; value: stored in environment variable (not in source code)
- `org`: `'gipper-media-inc-01c776fb2'`
- `project`: `'sentry-frontend'`
- `sourcemaps.assets`: `'./dist/**'`
- `sourcemaps.ignore`: `['**/*']` — uploads source maps but ignores all actual source files (source map reference only, not full source)
- `release.name`: `version` from `package.json`
- `telemetry`: `false`

**Source maps**: `build.sourcemap` is set to `buildENV === 'production'` — source maps are only generated in production builds, ensuring Sentry can map minified errors to original lines.

**Non-production behavior**: `authToken` is `undefined` for staging/dev builds. The plugin is still instantiated but won't upload anything without a valid token — no separate conditionals needed.

**Integration Points**:
- [[vite]]: plugin is part of the Vite build pipeline
- [[vite-plugin-federation]]: both plugins in the same `plugins` array; source maps cover the federated build output in `./dist/**`

---

## Related

**Used in projects**: [[ac-module]]
**Technologies often used with**: [[vite]], [[vite-plugin-federation]]
