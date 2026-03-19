# Password Reset

**uses**: [[react]], [[react-router-dom]]

---

## Overview

Two-step password reset: step 1 sends a reset email, step 2 submits a new password using the token from the email link. Successful reset stores the returned `auth_token` in LocalStorage and navigates to `/`.

**Key characteristics**:
- Step 1 (`ForgotPasswordContent`): email validation with regex client-side, blocks `@yopmail.com` addresses
- Step 2 (`ResetPasswordContent`): extracts token from `?reset_password_token=` query param
- Password fields validated via `libModule/useForm` with `minLength: 8`, `maxLength: 72`, `matched` (confirmation must match)
- Mobile vs desktop device detection via `checkDeviceIsDesktop()` included in reset payload as `mobileorweb`
- Successful reset logs user in automatically by storing returned `auth_token`
- Step 1 shows privacy-neutral toast: "If an account with that email exists..." (no account enumeration)

---

## File Structure

```
src/
  pages/
    ForgotPasswordPage/
      index.jsx                              # Shell: wraps ForgotPasswordContent in PublicLayout
      components/ForgotPasswordContent/
        ForgotPasswordContent.jsx            # Email submission form (step 1)
        ForgotPasswordContent.scss
    ResetPasswordPage/
      index.jsx                              # Shell: wraps ResetPasswordContent in PublicLayout
      components/ResetPasswordContent/
        ResetPasswordContent.jsx             # New password form (step 2)
        ResetPasswordContent.scss
    SuccessResetPasswordPage/
      index.jsx                              # Success confirmation page (after step 1 email sent)
```

---

## Implementation Patterns

### 1. ForgotPasswordContent (`ForgotPasswordContent.jsx`)

**API endpoint**: `POST https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/users/password`

**Request body**: `{ user: { email: userEmail } }`

**Client-side validation**:
- Email regex: `/^(([^<>()\[\]\\.,;:\s@"]+(\.[^<>()\[\]\\.,;:\s@"]+)*)|(".+"))@...{2,}$/`
- Blocks emails ending in `@yopmail.com`
- Submit button disabled until regex passes

**Success**: Shows toast "If an account with that email exists, you'll receive a password reset link shortly." (success variant)

**Error**: Parses error response JSON, strips the word "address" from message before display, re-enables submit button.

**State**: `userEmail`, `error`, `disable` — error clears when userEmail changes.

### 2. ResetPasswordContent (`ResetPasswordContent.jsx`)

**API endpoint**: `PUT https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/users/password`

**Token extraction**: `location.search.replace('?reset_password_token=', '')` — reads raw query string.

**Request body**:
```json
{
  "user": {
    "password": "...",
    "password_confirmation": "...",
    "reset_password_token": "<token>",
    "mobileorweb": "web|mobile"
  }
}
```

**Form validation** (via `libModule/useForm`):
- `password`: minLength 8, maxLength 72, required, maxSpacesInString 1
- `password_confirmation`: must `matched.to: 'password'`, same length constraints

**On success**: Sets `LocalStorage('auth_token')` from `result.auth_token`, navigates to `/` with `{ replace: true }`.

**Error handling**: Catch logs to console, shows toast "Error: on reset your new password" (warning variant). No detailed error from API is surfaced.

---

## Dependencies

**libModule remotes**:
- `useForm` — form state with `matched`, `minLength`, `maxLength`, `required` validations
- `checkDeviceIsDesktop` — determines `mobileorweb` payload field
- `LocalStorage` — stores returned auth token on success
- `getENV` — API host/version

---

## Integration Points

**After successful reset**: User is immediately logged in (token stored) and redirected to `/`. The flow does not go through the normal login page.

**Email link format**: Backend sends email containing URL with `?reset_password_token=<token>`. The `ResetPasswordPage` is the landing target for that link.

---

## ac-module Implementation

Both `ForgotPasswordPage` and `ResetPasswordPage` are exposed as Module Federation remotes. `SuccessResetPasswordPage` is also exposed but only shown as an intermediate state after the forgot-password form submission. The pages use `PublicLayout` (which provides `ToastProvider`) as their shell.

---

## Related

**Features**: [[user-login]], [[user-registration]]
**UI Features**: [[public-layout]]
**Technologies**: [[react]], [[react-router-dom]]
**Projects**: [[ac-module]]
