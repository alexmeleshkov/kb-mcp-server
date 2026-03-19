# Stripe User Signup

**uses**: [[react]], [[react-router-dom]], [[stripe]], [[mobx]]

---

## Overview

Special sign-up flow for users who purchased a Stripe subscription before creating an account. These users arrive via a password-reset-style token link. The flow has 2 screens: password creation (using the reset token to authenticate) and profile info collection. The user's account already exists in the backend — this flow completes their profile.

**Key characteristics**:
- Entry via URL with `screenIndex` parameter passed from `SignUpFlowsPage` (supports deep-linking to screen 1)
- Uses `useStepper(0, 1, { init: screenIndex })` — starts at the screen indicated by `screenIndex`
- `LocalStorage('isStripeUser')` flag is removed on successful profile completion
- Profile info submission calls `userStore.fetchUpdateUserInfo()` (authenticated PUT), not the sign_up endpoint
- `StripeInfoScreen` is wrapped with MobX `observer` and reads `userStore.userInfo` directly

---

## File Structure

```
src/
  pages/SignUpFlowsPage/flows/Stripe/
    StripeFlowWrapper.jsx                  # 2-screen stepper: password → info
    StripeSubflow.jsx                      # Screen 1 wrapper (delegates to StripeInfoScreen)
    Screens/
      Password/
        StripePassword.jsx                 # Screen 0: set password via reset token
        StripePassword.scss
      StripeInfo.jsx                       # Screen 1: profile info (name, org, role)
```

---

## Implementation Patterns

### 1. StripeFlowWrapper (`StripeFlowWrapper.jsx`)

**Purpose**: Entry point. Reads `screenIndex` prop (from `SignUpFlowsPage` via `getFlowInfo().screenIndex`) to support resuming at screen 1 after password was already set.

Renders `screens[screensStepper.step]`:
- Screen 0: `StripePasswordScreen`
- Screen 1: `StripeSubflow`

### 2. StripeInfoScreen (`Screens/StripeInfo.jsx`)

**Purpose**: Collects first name, last name, org role, org name, org type from an already-authenticated Stripe user.

**API call**: `userStore.fetchUpdateUserInfo({ body })` — an authenticated PUT that updates user + workspace.

**Request body structure**:
```json
{
  "workspaceChanged": true|false,
  "user": {
    "completed_user": true,
    "email": "<from userStore>",
    "first_name": "...",
    "last_name": "...",
    "organization_role": "...",
    "custom_organization_role": "...",
    "workspace_attributes": {
      "id": "<workspace id>",
      "name": "...",
      "organization_name": "...",
      "organization_type": "...",
      "custom_organization_type": "..."
    }
  }
}
```

`workspaceChanged` is computed by comparing `userStore.userInfo.workspace.name` to submitted `organization_name`.

`addPropIfTrusty` from `libModule` is used to conditionally include `custom_organization_role` and `custom_organization_type` (only added if truthy).

**On success**: Removes `isStripeUser` flag from LocalStorage, calls `onSignUpDone()`.

---

## Dependencies

**libModule remotes**:
- `userStore` — `userStore.userInfo` (authenticated user data), `userStore.fetchUpdateUserInfo`
- `LocalStorage` — reads/removes `isStripeUser` flag
- `addPropIfTrusty` — conditional property inclusion

---

## Integration Points

**Prerequisite**: User already has a Stripe subscription + partial account. Backend creates the account on purchase; this flow completes it.

**Post-completion**: `onSignUpDone()` is called (defined in `SignUpFlowsPage`), which navigates to `/onboarding`.

**Info screen reuse**: `StripeInfoScreen` uses the same `InfoScreenWithProgress` component as other flows — same UI, different data source and submit handler.

---

## ac-module Implementation

Triggered when `getFlowInfo().name === 'stripe'`. The Stripe user flow bypasses email validation and the standard registration endpoint entirely. `userStore.fetchUpdateUserInfo` is the key integration point — it's an authenticated call using the token that was set during the Stripe purchase.

---

## Related

**Features**: [[user-registration]], [[subscription-purchase]], [[onboarding-flow]], [[stepper-navigation]]
**Technologies**: [[react]], [[react-router-dom]], [[stripe]], [[mobx]]
**Projects**: [[ac-module]]
