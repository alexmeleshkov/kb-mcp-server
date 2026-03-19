# Vite

**Category**: Build Tool / Dev Server
**Website**: https://vitejs.dev
**Documentation**: https://vitejs.dev/guide

---

## Overview

Vite is the frontend build tool and development server. It bundles the React TypeScript SPA and provides a dev proxy that forwards API calls to the FastAPI backend.

---

## db-chat-nl-master Implementation

**Role**: Frontend build and dev server with API proxy to FastAPI.

**File**: `frontend/vite.config.ts`

**Configuration**:
```typescript
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
})
```

**Dev Proxy**: All requests to `/api/*` are forwarded to `http://127.0.0.1:8000` (FastAPI dev server). This allows the React dev server (`localhost:5173`) and the FastAPI backend (`localhost:8000`) to appear as the same origin during development — matching the production setup where FastAPI serves the built SPA.

**Path Alias**: `@` maps to `frontend/src/` — enables imports like `import { useAuth } from '@/hooks/useAuth'`.

**Production Build**: Vite outputs to `frontend/dist/`; `build.sh` copies the output to `backend/static/` where FastAPI serves it.

---

---

## ac-module Implementation

**Role**: Build tool for a Module Federation remote. Unlike the db-chat-nl-master setup (simple SPA + dev proxy), this configuration is substantially more complex: three plugins, five environment targets, and federation-specific build constraints.

**File**: `vite.config.js`

**Plugins** (in order):
1. `@vitejs/plugin-react` — JSX transform
2. `@originjs/vite-plugin-federation` — Module Federation remote config (see [[vite-plugin-federation]])
3. `@sentry/vite-plugin` — production source map upload (see [[sentry]])

**Environment dispatch**: `process.env.BUILD_ENV` selects remote URLs. Possible values: `production`, `staging`, `staging-2`, `staging-3`, `dev`. No default — falls back to `'dev'` via `|| 'dev'`.

**Build constraints required for federation**:
- `modulePreload: false` — federation requires this to prevent double-loading
- `target: 'esnext'` — needed for top-level `await` in federation runtime
- `cssCodeSplit: false` — prevents CSS chunk splitting that breaks federation consumers
- `sourcemap: buildENV === 'production'` — source maps only in production (for Sentry)

**No dev proxy**: Unlike the `db-chat-nl-master` setup, there is no `server.proxy` config. API calls use full absolute URLs constructed from `getENV.VITE_API_SERVER` at runtime. The dev server (`dev.js`) handles local development with different remote URLs.

**Version injection**: `import packageJson from './package.json'` — `version` is used in both the production CloudFront remote URLs and the Sentry release name.

---

## Related

**Used in projects**: [[db-chat-nl-master]], [[ac-module]]
**Technologies often used with**: [[react]], [[typescript]], [[vite-plugin-federation]], [[sentry]]
