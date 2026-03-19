# react-google-recaptcha

**Category**: Library / Bot Protection
**Website**: https://github.com/dozoisch/react-google-recaptcha
**Documentation**: https://github.com/dozoisch/react-google-recaptcha#readme

---

## Overview

`react-google-recaptcha` is a React wrapper for Google reCAPTCHA v2 (checkbox). It renders the reCAPTCHA widget and provides a token on successful human verification.

---

## ac-module Implementation

**Role**: Bot protection on the email sign-up screen. Integrated exclusively via the `useCaptcha` hook — no other file imports from `react-google-recaptcha` directly.

**File**: `src/Hooks/useCaptcha.jsx` — sole integration point. Wraps `<ReCAPTCHA>` and provides a hook API: `{ render, token, reset, isDummy }`.

**Configuration**:
- Site key: `getENV.VITE_CAPTCHA_KEY` (environment variable)
- Theme: `"light"` (hardcoded)
- Size: `"normal"` (standard checkbox widget)
- Language: `hl="en"` (hardcoded)

**`isDummy` mode**: The hook accepts `isDummy` parameter, defaulting to `!isProd()` (from `libModule/isProd`). When `isDummy` is true:
- `render()` returns `null` — no widget rendered
- `token` is `undefined` — callers can treat undefined as a passing token in non-production
- `reset()` is a no-op
- The `isDummy` flag is returned so callers can conditionally skip token checks

This means captcha is disabled by default in all non-production environments without any environment-specific code comments or conditional renders at the call site.

**ref-based imperative API**: The hook stores a `useRef` to the `<ReCAPTCHA>` instance and exposes `reset()` which calls `ref.current.reset()` via the internal `callUtil` helper. Error cases (uninitialized ref or missing function) log to console without throwing.

**Token lifecycle**: `onChange` prop on `<ReCAPTCHA>` fires with a token string on completion. Hook calls `setToken(token)` and the caller-provided `onChange` callback. On `reset()`, token is set back to `null`.

**Integration Points**:
- [[user-registration]]: `useCaptcha` is called in the email sign-up screen to gate form submission until a valid token is obtained
- [[react]]: widget is a standard React component rendered inside the hook's `render()` function

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[user-registration]]
**Technologies often used with**: [[react]]
