# Login Page UI

**Category**: Interface
**Related Projects**: [[ac-module]]
**uses**: [[react]], [[react-router-dom]]
**Backend Features**: [[user-login]]

---

## Overview

Email/password login form wrapped in `PublicLayout`. Renders differently on desktop vs mobile — desktop shows "Forgot password?" link inline with the password field, mobile shows it below the submit button. Element ordering also differs between breakpoints. "Remember me" checkbox and "Create account" link are hidden in Fieldhouse OAuth mode.

**Key characteristics**:
- `PublicLayout` wraps the page and provides `ToastProvider`
- `checkDeviceIsDesktop()` from `libModule` drives conditional rendering (not CSS media queries)
- Desktop form width: `408px`, gap `16px` between fields (via `LoginPageForm.scss`)
- Positioned `absolute; top: 100px` within the page
- `bigMobScreen` class added to wrapper when `window.innerHeight > 800`
- All input components come from `uiModule` (`EmailInput`, `PasswordInput`, `Button`, `Checkbox`, `Label`)

---

## Layout Structure

### Desktop Layout

```
┌─────────────────────────────────────────┐
│  [PublicLayout]                         │
│    [PublicPageHeader]                   │
│      title: "Welcome back!"             │
│    ─────────────────────────────────    │
│    [Form - 408px wide]                  │
│      Label: "Sign in to Gipper"         │
│        EmailInput                       │
│      Label: "Password"                  │
│        PasswordInput                    │
│        [Forgot password? link] (abs.)   │
│      Checkbox: "Remember me"            │
│      Button: "Sign in"                  │
│      Support text + firewall link       │
│      Button: "Create an account"        │
└─────────────────────────────────────────┘
```

### Mobile Layout

```
  Button: "Sign in"
  Button: "Create an account"
  Link: "Forgot password?"
  Checkbox: "Remember me"
```

---

## Visual Elements

### Main Components

**PublicPageHeader**:
- **Location**: Above the form
- **Contains**: `onboardBlock={true}` (shows branding block), `title="Welcome back!"`
- **Purpose**: Consistent header with logo + welcome message

**EmailInput** (`uiModule`):
- **Location**: First field in form
- **Placeholder**: `"name@work-email.com"`
- **Ref-based**: `inputRef={emailRef}` — used on mount to read browser autofill values

**PasswordInput** (`uiModule`):
- **Location**: Second field
- **Placeholder**: `"Enter password"`
- **Ref-based**: `inputRef={passRef}`
- **Forgot password**: Absolute-positioned link inside the Password Label (desktop only)

**Remember me Checkbox** (`uiModule`):
- Hidden when `isExternalAuth` (Fieldhouse mode)
- Controls `user.remember_me` in the POST body

**Sign In Button**:
- Text changes to "Redirecting..." during `isExternalAuthForLoggedUser`
- Disabled when `isExternalAuthForLoggedUser || hasEmptyValues() || error || isLoading`

### Interactive Elements

**User Actions**:
- Email/password input: clears error state on change
- Submit: fires login API or external auth flow
- "Create an account": removes `subscriptionsPlanData` from localStorage before navigating to `/sign_up`
- "Forgot password?" → `/forgot_password` (desktop) or `/forgot_pass--linkword` (mobile — note different route)

**Visual States**:
- **Loading**: `isLoading = true` → submit disabled, shows spinner state
- **Error**: toast appears + error state set (disables submit)
- **External auth active**: "Remember me" and "Create account" hidden; button text = "Redirecting..."

---

## Responsive Behavior

**Desktop** (`checkDeviceIsDesktop()` returns true):
- Remember me → Sign in button → Support text → Create account
- "Forgot password?" inside password label (absolute position)

**Mobile** (`checkDeviceIsDesktop()` returns false):
- Sign in button → Create account → Forgot password? → Remember me
- No firewall support text shown

---

## User Flows

### Standard Login

1. User lands on `/login`
2. Email + password fields (may be pre-filled by browser autofill via refs)
3. Click "Sign in" → validates non-empty → POST to `/users/sign_in`
4. On success: stores `auth_token`, removes redirect data, navigates to redirect URL or app root

### Fieldhouse OAuth Login

1. `checkIsFieldhouseAuth()` returns true (URL indicates OAuth mode)
2. If already logged in: auto-confirms OAuth on mount, redirects immediately
3. If not logged in: user fills email/password → `doExternalAuth()` → redirects to OAuth provider

---

## Integration Points

**Backend Features Used**:
- [[user-login]] — form state, API calls, token storage

**Technologies**:
- [[react-router-dom]] — `useNavigate`, `Link`, `NavLink`

**Data Flow**:
- Input: `newUser.user.{ email, password, remember_me }`
- Output: `auth_token` stored in LocalStorage → navigation

---

## Component Hierarchy

```
LoginPage
└── PublicLayout (ToastProvider)
    └── LoginPageForm
        ├── PublicPageHeader (title: "Welcome back!")
        └── form
            ├── Label → EmailInput (ref)
            ├── Label → PasswordInput (ref) + "Forgot password?" Link
            ├── [desktop] Checkbox "Remember me"
            ├── Button "Sign in"
            ├── [desktop] Support text + firewall link
            └── [desktop/mobile] Link → Button "Create an account"
```

---

## Visual Design Patterns

**Spacing**:
- Form width: `408px`
- Gap between fields: `16px`
- Form positioned: `absolute; top: 100px`
- "Forgot password?" link: `position: absolute; right: 14px; bottom: 12px` within password label

**Color Usage**:
- Forgot password link: `var(--link_text)`

---

## Related

**UI Features**: [[public-layout]], [[sign-up-flow-ui]]
**Backend Features**: [[user-login]], [[password-reset]]
**Technologies**: [[react]], [[react-router-dom]]
**Projects**: [[ac-module]]
