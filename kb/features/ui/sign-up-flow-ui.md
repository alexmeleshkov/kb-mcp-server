# Sign-Up Flow UI

**Category**: Interface
**Related Projects**: [[ac-module]]
**uses**: [[react]], [[react-google-recaptcha]]
**Backend Features**: [[user-registration]], [[stepper-navigation]]

---

## Overview

Multi-screen sign-up UI built from shared screen components. Features a horizontal segmented progress bar (step X/Y indicator with filled segments) and a pure-SVG circular donut counter for password length validation. Shared components are reused across all sign-up flow variants (free, paid, invited, Stripe).

**Key characteristics**:
- All screens use `Background` + `Header` (Gipper logo centered) + `MainContent` as layout wrapper
- `EmailScreen` embeds reCAPTCHA via `useCaptcha` hook — blocked until captcha resolved (or `isDummy` mode)
- `PasswordScreen` uses `InputWithDonutCounter` which shows a live SVG donut alongside the input
- `Progressbar` renders an array of segments, filled segments shown with `completed` CSS class
- `DonutProgressBar` is fully SVG — no charting library, handles overflow (>maxValue shows error text instead)
- Info screen (`InfoWithProgress`) has a visible segmented progress bar at top

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────────────────────┐
│  [Header: centered GipperLogo]          │
├─────────────────────────────────────────┤
│  [MainContent]                          │
│    title                                │
│    subtitle                             │
│    ┌───────────────────────────────┐    │
│    │ [Screen Content]              │    │
│    │  EmailInput / PasswordInput   │    │
│    │  reCAPTCHA (email screen)     │    │
│    │  Button: Sign up / Continue   │    │
│    └───────────────────────────────┘    │
│    TermsOfUse link                      │
│    SignInPrompt link                    │
└─────────────────────────────────────────┘
```

**Components**:
- **Background**: `page_wrapper gray_scroll` div — full-height gray scrollable container
- **Header**: 3-zone flex row (left/center/right). Center slot: `GipperLogo` image from CloudFront
- **MainContent**: Centered content area with `title` + `subtitle` slots
- **EmailScreen**: EmailInput + reCAPTCHA widget + "Sign up" button + TermsOfUse + SignInPrompt

---

## Visual Elements

### Main Components

**EmailScreen**:
- **Location**: Centered in MainContent
- **Contains**: Label wrapping EmailInput, reCAPTCHA iframe (or hidden in dummy mode), "Sign up" button
- **Submit disabled**: until captcha resolved AND email matches regex `^[^ ]+@[^ ]+\.[A-Z a-z]{2,6}$`
- **Visual style**: Single-column form, gap between elements

**Progressbar** (segmented, used in Info and Onboarding screens):
- **Location**: Top of `CommonSubflowWrapper` via `topAddon` prop
- **Contains**: "Step: {curr}/{max}" text + row of step segments
- **Completed segments**: CSS class `completed` (solid fill)
- **Incomplete segments**: outline/unfilled

**DonutProgressBar** (circular, used in PasswordScreen):
- **Size prop-driven**: `strokeWidth` scales proportionally from base `(size/14) * 2`
- **Colors**: `main: '#A0A0BB'` (background ring), `fill: '#FF0000'` (in-progress), `full: '#38b234'` (complete)
- **Default `maxValue`: 72** — above maxValue shows error text "Password cannot be longer than 72 characters!" in `var(--error_text)`
- **Animation**: `transition: stroke-dashoffset 0.6s ease-out, stroke 0.6s ease`
- **`onDoneMessage`**: Replaces counter text when progress = 100%

### Interactive Elements

**User Actions**:
- Email input: clears error state on change
- reCAPTCHA: resolves captcha token; "Sign up" button enabled after resolution
- Password input with donut: counter updates live as user types
- "Continue" button on password screen: advances stepper when password meets `minLength: 8`

**Visual States**:
- **Submit disabled**: reduced opacity/disabled styling on Button component
- **Loading**: Button text changes to "Loading..." during API call
- **Error**: ErrorText shown below input via Label component

---

## Responsive Behavior

**Desktop**: Form centered in MainContent, fixed width (forms typically 408px per login SCSS)

**Mobile**: Layout adapts — element ordering changes in login form (desktop: remember-me before submit; mobile: submit first, then forgot password + remember-me)

---

## User Flows

### Free Sign-Up Flow

1. User arrives at `/sign_up?flow=free` (or similar)
2. **Email screen**: Enter email → captcha → "Sign up" → validation API call → advances to step 2
3. **Password screen**: Enter password → donut shows progress toward 8 chars → "Continue" when valid
4. **Info screen**: Name/org/role fields with segmented progress bar → "Continue" → `POST /users/sign_up`
5. Redirects to `/onboarding`

### Error States

- Email already taken: error from `/users/onboarding` API shown below email input
- Invalid email format: suggestion text from `getEmailValidation` shown as error
- Captcha not resolved: submit button stays disabled (no error message shown)

---

## Integration Points

**Backend Features Used**:
- [[user-registration]] — email validation + registration API calls
- [[stepper-navigation]] — which screen is shown

**Technologies**:
- [[react-google-recaptcha]] — via `useCaptcha` hook, renders captcha widget
- [[react]] — all components

**Data Flow**:
- Input: `form.email.value`, `form.password.value` from `useCommonUserSignUpForm`
- Display: current screen from `stepper.step`
- Output: email submit → `handleEmailSubmit` → API call → stepper advance

---

## Component Hierarchy

```
SignUpFlowsPage
└── FreeUserFlowWrapper
    └── screens[stepper.step]
        ├── EmailScreen (step 0)
        │   ├── Background
        │   ├── Header → GipperLogo
        │   └── MainContent
        │       ├── Label → EmailInput
        │       ├── reCAPTCHA (useCaptcha)
        │       ├── Button
        │       ├── TermsOfUse
        │       └── SignInPrompt
        ├── PasswordScreen (step 1)
        │   └── InputWithDonutCounter → DonutProgressBar
        └── FreeUserSubflow (step 2)
            └── InfoScreenWithProgress
                └── Progressbar (topAddon)
```

---

## Visual Design Patterns

**Color Usage**:
- Donut fill in progress: `#FF0000` (red)
- Donut fill complete: `#38b234` (green)
- Donut background ring: `#A0A0BB` (gray)
- Error text: `var(--error_text)` CSS variable
- Progress completed segments: CSS class `completed`

**Spacing**:
- Login form width: `408px` with `gap: 16px` between fields

---

## Related

**UI Features**: [[login-page-ui]], [[onboarding-ui]], [[public-layout]]
**Backend Features**: [[user-registration]], [[stepper-navigation]]
**Technologies**: [[react]], [[react-google-recaptcha]]
**Projects**: [[ac-module]]
