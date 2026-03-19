# Authentication Page

**Category**: Interface
**Related Projects**: [[db-chat-nl-master]]
**uses**: [[react]], [[react-hooks]], [[typescript]]
**Backend Features**: [[authentication]]

---

## Overview

Login form with Ipswich Town branding. Self-contained centered card shown when the user is not authenticated. Registration is disabled in the current build (hardcoded `mode = 'login'`). Includes show/hide password toggle and client-side form validation.

**Key characteristics**:
- Login-only mode (registration form code present but disabled via hardcoded `mode: AuthMode = 'login'`)
- "IT" logo circle + "Ipswich Town" / "Fan Data Insights" branding
- Show/hide password toggle button (eye/monkey emoji)
- Minimum 6-character password enforced via `minLength={6}` HTML attribute
- Error messages shown inline above submit button

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────────────────────────────┐
│                                                 │
│           ┌───────────────────────┐             │
│           │  ┌─────┐             │             │
│           │  │ IT  │             │             │
│           │  └─────┘             │             │
│           │  Ipswich Town         │             │
│           │  Fan Data Insights    │             │
│           │                       │             │
│           │  Sign In              │             │
│           │  [error message]      │             │
│           │  Email ______________ │             │
│           │  Password _________ 👁│             │
│           │  [Sign In button]    │             │
│           └───────────────────────┘             │
│                                                 │
└─────────────────────────────────────────────────┘
```

**Components**:
- **`AuthPage`**: full-page wrapper (`.auth-page`)
- **`.auth-container`**: centered card
- **`.auth-logo`**: logo circle + title
- **`.auth-form`**: form with email, password, submit
- **`.password-input-wrapper`**: password field + toggle button

---

## Visual Elements

### Main Components

**Logo Circle** (`.logo-circle`):
- **Location**: Top of form card
- **Contains**: "IT" text initials
- **Visual style**: Styled as circular badge in Ipswich Town navy

**Form Fields**:
- Email: `type="email"` with HTML5 validation, placeholder `"your@email.com"`
- Password: `type="password"` (or `"text"` when shown), placeholder `"Min 6 characters"`, `minLength={6}`

**Show/Hide Password Toggle**:
- Button with `tabIndex={-1}` (skipped in tab order)
- Shows `'🙈'` when password visible, `'👁️'` when hidden

**Submit Button**:
- Disabled and shows "Please wait..." while `isSubmitting`
- Shows "Sign In" (or "Create Account" if mode changes)

### Interactive Elements

**User Actions**:
- Submit form → `handleSubmit()` → `useAuth().login(email, password)` → on success, global auth state updates → `App.tsx` renders main app
- Toggle password visibility → `setShowPassword(!showPassword)` → `input.type` changes

**Visual States**:
- **Default**: All fields enabled, "Sign In" button active
- **Submitting**: All inputs `disabled`, button shows "Please wait...", no spinner (CSS-only)
- **Error**: `.auth-error` div shows error message above submit button

---

## User Flows

### Login Flow

1. User sees centered auth card on `.auth-page` background
2. Types email and password
3. Clicks "Sign In" (or submits via Enter)
4. `isSubmitting = true` → all fields disabled
5. `useAuth().login()` called → `POST /auth/login` → JWT token stored in `localStorage`
6. On success: `useAuth` state updates `isAuthenticated = true` → `App.tsx` switches to main view
7. On error: `setError(message)` → error shown in `.auth-error` div

---

## Integration Points

**Backend Features Used**:
- [[authentication]] — `POST /auth/login` called via `api.ts:login()`

**Technologies**:
- [[react-hooks]] — `useAuth()` custom hook manages auth state
- [[typescript]] — `AuthMode = 'login' | 'register'` type, `FormEvent` handler

**Data Flow**:
- Input: email/password strings from controlled inputs
- Output: JWT token stored in `localStorage` via `useAuth().login()`

---

## Visual Design Patterns

**Color Usage**:
- `.logo-circle`: Ipswich Town navy background
- `.auth-error`: error state color
- `.auth-submit`: primary button color

**Spacing**:
- `.auth-container`: centered card with padding
- `.form-group`: label + input with margin between

---

## Notes

- Registration path exists in code (`mode === 'register'` branch, `useAuth().register()` available) but not accessible — `mode` is hardcoded as `const mode: AuthMode = 'login'`
- `toggleMode` function commented out: "toggleMode hidden - sign up disabled for now"
- Error cleared on next submit attempt via `setError('')` at start of `handleSubmit`
