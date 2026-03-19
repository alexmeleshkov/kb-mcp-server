# User Login

**uses**: [[react]], [[react-router-dom]], [[mobx]]

---

## Overview

Email/password login with support for two distinct authentication modes: standard API-based login and Fieldhouse OAuth (external SSO). Token is stored in `LocalStorage` under the key `auth_token`. On success, the user is redirected either to a stored `custom_redirect` URL or to the app root.

**Key characteristics**:
- Detects external Fieldhouse OAuth auth via `checkIsFieldhouseAuth()` from `libModule`
- If already logged in and on a Fieldhouse auth URL, auto-confirms OAuth via `/oauth/confirm_auth` and redirects
- Validates email/password non-empty before any network call
- Uses `releaseVersionsApi` localStorage value appended as query param to the sign-in API URL
- Remember-me checkbox controls `user.remember_me` in request body
- Desktop vs mobile layouts render different element ordering (forgot password link position)

---

## File Structure

```
src/
  pages/LoginPage/
    index.jsx                              # Page shell: wraps LoginPageForm in PublicLayout
    components/LoginPageForm/
      LoginPageForm.jsx                    # All login logic: form state, submit, external auth
      LoginPageForm.scss                   # Form width 408px, absolute top:100px positioning
  Hooks/
    useEternalAuth.jsx                     # Fieldhouse OAuth helper hook
  helpers/
    isUserAuthorized.js                    # Checks LocalStorage for auth_token
```

---

## Implementation Patterns

### 1. LoginPageForm (`LoginPageForm.jsx`)

**Purpose**: Handles both standard login and Fieldhouse OAuth login in a single component.

**API endpoint**: `POST https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/users/sign_in?releaseVersionsApi={version}`

**Complete Flow**:

1. **Standard login**:
   - User fills email + password (refs used to pre-populate from browser autofill on mount)
   - Empty field check → inline error + toast warning variant
   - `POST /api/v*/users/sign_in` with `{ user: { email, password, remember_me, captcha_token: null } }`
   - On success: stores `auth_token` in LocalStorage, removes `custom_redirect` + `redirect_page`, navigates via `getRedirectProjectUrl(queryParams)`
   - On API error (`data.error`): shows toast + sets inline error state
   - On network failure: parses error JSON from response body

2. **Fieldhouse OAuth (external auth)**:
   - `checkIsFieldhouseAuth()` determines mode from URL
   - If already logged in (`isExternalAuthForLoggedUser`): on mount calls `POST /oauth/confirm_auth` with `{ state }` query param → redirects to returned `link`
   - If not logged in: calls `doExternalAuth({ email, password, state })` → `POST /oauth/confirm_authentication` → redirects to `link`

**All Behaviors**:
- Submit button disabled when: `isExternalAuthForLoggedUser || hasEmptyValues() || error || isLoading`
- External auth flow hides "Remember me" checkbox and "Create account" link
- Desktop layout: remember-me before submit button; mobile layout: submit button first, forgot-password link at bottom
- `bigMobScreen` class added when `window.innerHeight > 800`
- `custom_redirect` stored in LocalStorage is parsed as URLSearchParams and passed to `getRedirectProjectUrl()`

**Error Handling**:
- Empty fields: local error state + toast, returns early without API call
- API `data.error`: sets error + shows warning toast
- Network/HTTP error: reads `.json()` from error response, falls back to `'Authentication error'`

**Integration Points**:
- `useExternalAuth` hook → Fieldhouse OAuth (libModule)
- `getRedirectProjectUrl(queryParams)` → determines post-login navigation target
- `LocalStorage` from `libModule` → stores/reads `auth_token`, `custom_redirect`, `redirect_page`
- `uiModule`: `Label`, `EmailInput`, `PasswordInput`, `Button`, `Checkbox`, `useToast`

### 2. useEternalAuth (`Hooks/useEternalAuth.jsx`)

**Purpose**: Encapsulates Fieldhouse OAuth logic. Currently adapted only for Fieldhouse.

**Exports**: `{ doExternalAuth, isExternalAuthForLoggedUser, isExternalAuth }`

**Behavior**:
- `isExternalAuth`: result of `checkIsFieldhouseAuth()` from `libModule`
- `isExternalAuthForLoggedUser`: `isExternalAuth && isUserLogged`
- On mount: if `isExternalAuthForLoggedUser`, calls `POST /oauth/confirm_auth` with `state` query param → redirects `window.location.href`
- `doExternalAuth({ password, email, onBeforeRedirect })`: calls `POST /oauth/confirm_authentication` with `{email, password, state}`, calls `onBeforeRedirect(data)` if provided, then redirects

### 3. isUserAuthorized (`helpers/isUserAuthorized.js`)

Returns `Boolean(LocalStorage.get('auth_token'))`. Used by `trackAnalyticsEvents` to decide which fetch function to use.

---

## Dependencies

**Frontend NPM packages**:
- `react` + `react-dom` — component rendering
- `react-router-dom` — `useNavigate`, `Link`
- `mobx` / `mobx-react-lite` — app-level auth state (via `libModule/userStore`)

**libModule remotes**:
- `checkIsFieldhouseAuth` — OAuth mode detection
- `LocalStorage` — token persistence
- `getENV` — VITE_API_SERVER, VITE_API_VERSION env vars
- `fetchWithAuth`, `fetcher` — authenticated/unauthenticated HTTP

**uiModule components**: `Label`, `EmailInput`, `PasswordInput`, `Button`, `Checkbox`, `ToastProvider`

---

## Integration Points

### How Other Modules Use This Feature

**App routing** (`src/Routs.jsx`):
- Route `/login` renders `LoginPage`
- Route is accessible to unauthenticated users

**Subscriptions/redirect flow**:
- After purchase initiation, `custom_redirect` stored in LocalStorage directs user back to subscription page after login

---

## ac-module Implementation

Login is exposed as a Module Federation remote at `./LoginPage`. The page shell (`LoginPage/index.jsx`) wraps `LoginPageForm` in `PublicLayout` (which provides `ToastProvider`). API base URL is constructed at module-load time using `getENV.VITE_API_SERVER` and `getENV.VITE_API_VERSION` from the `libModule` remote — no static env file needed.

---

## Related

**Features**: [[password-reset]], [[user-registration]], [[stripe-user-signup]]
**UI Features**: [[login-page-ui]], [[public-layout]]
**Technologies**: [[react]], [[react-router-dom]], [[mobx]]
**Projects**: [[ac-module]]
