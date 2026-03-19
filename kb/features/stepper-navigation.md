# Stepper Navigation

**uses**: [[react]]

---

## Overview

Custom multi-screen navigation primitive built from two hooks: `useStepper` (in-memory) and `useStepperSession` (sessionStorage-persistent). All sign-up flows in the project use one or both hooks to drive step-by-step screen rendering. The stepper enforces bounds, fires change callbacks, and supports direct `goTo(n)` navigation.

**Key characteristics**:
- `useStepper(min, max, { init, onChange })` — bounded counter with goNext/goPrev/goTo/reset
- Throws `Error('[useStepper] next > max')` or `Error('[useStepper] next < min')` on out-of-bounds
- `onChange(step, { min, max, init })` called before `setStep` on every transition
- `useStepperSession(key, min, max, { init, onChange })` — wraps `useStepper` with `useSessionStorage(key, init ?? min)`
- Session variant adds `clear()` method to reset sessionStorage entry
- Flows can have two simultaneous steppers: one for screen index, one for progress bar

---

## File Structure

```
src/
  Hooks/
    useStepper.jsx                         # Core: bounded step counter with callbacks
    useStepperSession.jsx                  # Extension: sessionStorage persistence layer
```

---

## Implementation Patterns

### 1. useStepper (`Hooks/useStepper.jsx`)

**Signature**: `useStepper(min = 0, max = 99, { init, onChange } = {})`

**Initial state**: `init ?? min`

**Operations**:
- `goNext()`: `step + 1`, validates ≤ max, calls `onChange`, returns next step number
- `goPrev()`: `step - 1`, validates ≥ min, calls `onChange`, returns next step number
- `goTo(step)`: validates both bounds, calls `onChange`
- `reset()`: returns to `init ?? min`, calls `onChange`
- `getValues()`: returns `{ min, max, step, init }`

**onChange signature**: `onChange(step, { min, max, init })` — receives the new step and the stepper's config.

**Usage in this project**:
- `useStepper(0, 2)` — FreeUserFlowWrapper (3 screens)
- `useStepper(0, 1)` — InvitedUserFlowWrapper (2 screens)
- `useStepper(0, 1, { init: screenIndex })` — StripeFlowWrapper (supports resume at screen 1)
- `useStepper(1, 4)` — FreeUserSubflow progress bar (steps 1-4)
- `useStepper(0, 0)` — FreeUserSubflow screen counter (only 1 screen in the subflow)

### 2. useStepperSession (`Hooks/useStepperSession.jsx`)

**Signature**: `useStepperSession(key, min, max, { init, onChange } = {})`

**How it works**:
1. `useSessionStorage(key, init ?? min)` reads current step from session
2. Passes `{ init: step, onChange: handleChange }` to `useStepper`
3. `handleChange(step)` calls `onChange(step)` then `setStep(step)` to persist
4. Returns all `useStepper` returns + `clear()` which calls `setStep(init, true)`

**Usage in this project**:
- `useStepperSession('onboardingStep', ...)` — OnboardingFlow screen index
- `useStepperSession('onboardingProgress', ...)` — OnboardingFlow progress bar

**Why session variant**: The onboarding flow can be interrupted (tab close, navigation away) and must resume at the same screen. `useStepperSession` makes this automatic without any extra save/restore logic.

---

## Dependencies

**libModule remotes**:
- `useSessionStorage` — sessionStorage read/write with SSR safety

---

## Integration Points

**All sign-up flows** use `useStepper` to render `screens[stepper.step]` — an array of JSX elements indexed by step. This pattern keeps flow state local and declarative.

**Progress bars** (`Progressbar.jsx`) receive `{ step, max }` from a secondary stepper instance — decoupled from screen navigation so progress can advance at different rates than screens.

---

## ac-module Implementation

The dual-stepper pattern (one for screens, one for progress) is used in `OnboardingFlow` where the progress bar has 4-5 steps but there are only 3 screens. `FreeUserSubflow` also uses two steppers: `screensStepper(0, 0)` for its single screen and `progressStepper(1, 4)` for the overall sign-up progress bar displayed during the info step.

---

## Related

**Features**: [[user-registration]], [[invite-based-signup]], [[stripe-user-signup]], [[onboarding-flow]]
**UI Features**: [[sign-up-flow-ui]]
**Technologies**: [[react]]
**Projects**: [[ac-module]]
