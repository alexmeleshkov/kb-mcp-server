# User Registration

**uses**: [[react]], [[react-router-dom]], [[react-google-recaptcha]], [[mobx]]

---

## Overview

Multi-screen sign-up flow with 4 user paths: free trial, paid (sign up + pay in one flow), workspace invitation, and Stripe pre-purchase. All paths share common `EmailScreen` and `PasswordScreen` components. The `SignUpFlowsPage` orchestrates routing between flow wrappers based on URL/session data.

**Key characteristics**:
- Flow type determined at runtime by `getFlowInfo()` which reads URL params and `LocalStorage`
- All flows use `useStepper` or `useStepperSession` for step-by-step navigation
- Email step uses reCAPTCHA via `useCaptcha` hook with `isDummy` mode for non-production
- Email validation calls `getEmailValidation` from `libModule` (async, with `isDummy: !isProd()` flag)
- After email validation, registration data is posted to `/api/v*/users/onboarding` endpoint
- Final registration at `/api/v*/users/sign_up` — sends all user info + UTM params + HubSpot token
- On success: stores `auth_token` in LocalStorage + sets `userStore.authToken`, then navigates to `/onboarding`

---

## File Structure

```
src/
  pages/SignUpFlowsPage/
    index.jsx                              # Flow router: maps flow name → wrapper component
    flows/
      Free/
        FreeUserFlowWrapper.jsx            # 3-step: email → password → info (useStepper 0-2)
        FreeUserSubflow.jsx                # Info screen + actual sign_up API call
      Paid/
        PaidUserFlowWrapper.jsx            # Paid sign-up: email → password → info → purchase
        PaidUserSubflow.jsx                # Info screen for paid flow
      Invited/
        InvitedUserFlowWrapper.jsx         # Invite flow: validates invite_id, 2-step (password→info)
      Stripe/
        StripeFlowWrapper.jsx              # Stripe pre-purchase: password → profile info
      Onboarding/
        OnboardingFlow.jsx                 # Post-signup onboarding (logo/colors)
    components/
      CommonScreens/
        Email/Email.jsx                    # Step 1: email + captcha
        Password/Password.jsx              # Step 2: password with DonutProgressBar counter
        Info/InfoWithProgress.jsx          # Step 3: name/org/role form with segmented progress bar
  Hooks/
    useCommonUserSignUpForm.jsx            # Shared email+password form state + validation
    useCaptcha.jsx                         # reCAPTCHA with isDummy non-prod mode
  helpers/
    getFlowInfo.js                         # Determines which flow to render
    getPlanName.js                         # Reads plan name from URL/localStorage
    extractUTMParams.js                    # Reads UTM from localStorage + URL
```

---

## Implementation Patterns

### 1. SignUpFlowsPage (`index.jsx`)

**Purpose**: Single entry point that delegates to the correct flow wrapper.

**Flow map**:
```
flows = {
  paid: PaidUserFlowWrapper,
  free: FreeUserFlowWrapper,
  invited: InvitedUserFlowWrapper,
  stripe: StripeFlowWrapper,
  onboarding: OnboardingFlow,
}
```

Passes `planName`, `utm`, `toastError`, `screenIndex`, `user`, `onSignUpDone`, `initProgress` to the selected flow.

`onSignUpDone({ progress })` stores onboarding progress in `sessionStorage` (`onboardingMeta`) via `useSessionStorage` and `userStore.setOnboardingMeta`, then navigates to `/onboarding`.

Toast context conflict is handled — if `showToast` is unavailable (module federation context mismatch), falls back to `console.log` with color-coded message.

### 2. FreeUserFlowWrapper (`flows/Free/FreeUserFlowWrapper.jsx`)

**Purpose**: 3-screen free trial sign-up: email → password → info.

Uses `useStepper(0, 2)` (3 screens: 0, 1, 2). Renders `screens[stepper.step]`.

- Screen 0: `EmailScreen` — title "Start your 14 day free trial"
- Screen 1: `PasswordScreen`
- Screen 2: `FreeUserSubflow` — collects name/org, calls `POST /api/v*/users/sign_up`

### 3. FreeUserSubflow (`flows/Free/FreeUserSubflow.jsx`)

**API call**: `POST https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/users/sign_up`

**Request body**:
```json
{
  "user": {
    "email": "...",
    "password": "...",
    "first_name": "...",
    "last_name": "...",
    "organization_name": "...",
    "organization_role": "...",
    "mobileorweb": "web|mobile",
    "utm_source": "...",
    "utm_medium": "...",
    "hutk": "<hubspot cookie>",
    ...utm
  }
}
```

On success: removes `_utm_params` from localStorage, sets `userStore.authToken`, stores `auth_token`, calls `onSignUpDone({ progress, authToken })`.

**Error handling**: Parses `error.errors` array (maps to `"field: message."` format) or falls back to `error.message`.

### 4. useCommonUserSignUpForm (`Hooks/useCommonUserSignUpForm.jsx`)

**Purpose**: Shared form state for email + password fields used by FreeUserFlowWrapper and PaidUserFlowWrapper.

**Email validation flow**:
1. Lowercases and trims email
2. Calls `getEmailValidation({ source: 'signup', email }, { isDummy: !isProd() })` from `libModule`
3. If invalid, returns `validation.suggestion` as error
4. If valid, `POST /api/v*/users/onboarding` with `{ captcha_token, email, plan_interest: planName, ...utm }`
5. On success: `stepper.goNext()`

**Password**: minLength 8, maxSpacesInString 1 (via `libModule/useForm` format option).

**API endpoint**: `POST https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/users/onboarding`

---

## Dependencies

**Configuration (environment variables)**:
- `VITE_API_SERVER` — API host
- `VITE_API_VERSION` — API version prefix

**libModule remotes**:
- `getEmailValidation` — email validation with `isDummy` for staging
- `useForm` — form state management with validations and format options
- `isProd` — environment detection for captcha bypass
- `LocalStorage`, `userStore`, `fetcher`, `fetchWithoutAuth`
- `addPropIfTrusty` — conditionally adds props to objects

---

## Integration Points

### How Other Modules Use This Feature

**Post-registration**: On `onSignUpDone`, navigates to `/onboarding` which renders `OnboardingFlow` — the brand setup sequence.

**Paid flow**: `PaidUserFlowWrapper` adds a purchase screen after the info screen, integrating with [[subscription-purchase]].

---

## ac-module Implementation

Exposed as Module Federation remote at `./SignUpFlowsPage`. The observer wrapper on `SignUpFlowsPage` means it re-renders when `userStore.userInfo` changes (e.g., after token sync). `onboardingMeta` is dual-stored in both session storage and `userStore` so the onboarding flow can resume after page refresh.

---

## Related

**Features**: [[invite-based-signup]], [[stripe-user-signup]], [[onboarding-flow]], [[stepper-navigation]], [[subscription-purchase]]
**UI Features**: [[sign-up-flow-ui]], [[public-layout]]
**Technologies**: [[react]], [[react-router-dom]], [[react-google-recaptcha]], [[mobx]]
**Projects**: [[ac-module]]
