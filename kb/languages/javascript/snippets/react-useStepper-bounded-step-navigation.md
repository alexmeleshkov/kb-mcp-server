# React useStepper: Bounded Step Navigation Hook

**Language**: javascript
**Technology**: react
**Feature**: stepper-navigation
**Source project**: ac-module
**Key files**: src/Hooks/useStepper.jsx, src/Hooks/useStepperSession.jsx

---

## Overview

Two composable React hooks that power all multi-screen sign-up flows in the app:

- **`useStepper`** — a bounded step counter with `goNext`, `goPrev`, `goTo`, `reset`, and an optional `onChange` callback. Throws on out-of-bounds moves so callers never silently overflow.
- **`useStepperSession`** — wraps `useStepper` with `sessionStorage` persistence (via a shared `useSessionStorage` primitive), enabling the wizard to survive a page refresh mid-flow. Adds a `clear()` method for cleanup on completion.

This pattern is used across all five sign-up flows (Free, Paid, Invited, Stripe, Onboarding).

## Code

```javascript
// src/Hooks/useStepper.jsx
import { useState } from 'react';

export const useStepper = (min = 0, max = 99, { init, onChange } = {}) => {
  const [step, setStep] = useState(init ?? min);

  const validateMax = (step) => {
    if (step > max) throw new Error(`[useStepper] next > max`);
  };

  const validateMin = (step) => {
    if (step < min) throw new Error(`[useStepper] next < min`);
  };

  const tryCallOnChange = (step) => {
    onChange && onChange(step, { min, max, init });
    return step;
  };

  const reset = () => {
    const next = tryCallOnChange(init ?? min);
    setStep(next);
    return next;
  };

  const goNext = () => {
    const next = step + 1;
    validateMax(next);
    setStep(tryCallOnChange(next));
    return next;
  };

  const goPrev = () => {
    const next = step - 1;
    validateMin(next);
    setStep(tryCallOnChange(next));
    return next;
  };

  const goTo = (step) => {
    validateMin(step);
    validateMax(step);
    setStep(tryCallOnChange(step));
    return step;
  };

  const getValues = () => ({ min, max, step, init });

  return { getValues, goNext, goPrev, reset, goTo, step, init, min, max };
};
```

```javascript
// src/Hooks/useStepperSession.jsx
import { useSessionStorage } from 'libModule/useSessionStorage';
import { useStepper } from './useStepper';

export const useStepperSession = (key, min, max, { init, onChange } = {}) => {
  // Restore step from sessionStorage so a page refresh returns the user to
  // the same screen they were on
  const [step, setStep] = useSessionStorage(key, init ?? min);

  const handleChange = (step) => {
    onChange && onChange(step);
    setStep(step);               // persist every navigation event
  };

  return {
    ...useStepper(min, max, { init: step, onChange: handleChange }),
    clear: () => setStep(init, true),  // true = remove from sessionStorage
  };
};
```

## How It Works

1. **Bounds validation** — every navigation method validates before updating state. An Error is thrown (not silently clamped) so the caller can see misconfiguration immediately.
2. **`onChange` callback** — fired on every step transition including `reset`. Receives `(step, { min, max, init })` so callers can trigger side-effects (analytics events, API calls).
3. **Returns the next step** — each method returns the new step value synchronously, which lets the caller use it without waiting for a re-render.
4. **Session persistence** — `useStepperSession` shadows `useState` with `useSessionStorage`. The step is written to `sessionStorage` on every navigation, and the `init` is bootstrapped from `sessionStorage` on mount, so the correct screen is shown immediately.
5. **`clear()`** — called when the flow completes to remove the session key and prevent stale state on the next visit.

## Usage

```javascript
// Simple 3-screen flow (no persistence)
const stepper = useStepper(0, 2);
const screens = [<EmailScreen />, <PasswordScreen />, <InfoScreen />];
return screens[stepper.step];

// Onboarding flow: survives refresh, keyed to sessionStorage
const screensStepper = useStepperSession('onboardingStep', 0, 2);
const progressStepper = useStepperSession(
  'onboardingProgress',
  initProgress.min,
  initProgress.max,
  { init: initProgress.step }
);

// Navigate
screensStepper.goNext();      // advance
screensStepper.goPrev();      // back
screensStepper.goTo(2);       // jump directly
screensStepper.clear();       // cleanup on flow completion

// Read state
const { step, min, max } = screensStepper.getValues();
```

## Related

- Technology: [[react]]
- Feature: [[stepper-navigation]]
- Feature: [[user-registration]]
- Feature: [[onboarding-flow]]
- Project: [[ac-module]]
