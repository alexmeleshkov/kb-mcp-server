# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Bounded Stepper Hook (useStepper) with Session-Persistent Extension (useStepperSession)

**Category**: State Management
**Location**: `src/Hooks/useStepper.jsx`, `src/Hooks/useStepperSession.jsx`
**Description**: `useStepper` is a generic, bounded step-navigation primitive. It holds a numeric `step`, enforces `min`/`max` bounds with thrown errors on violation, fires an `onChange` callback on every transition, and exposes `goNext`, `goPrev`, `goTo`, `reset`, and `getValues`. It has zero dependencies on domain logic or routing.

`useStepperSession` wraps `useStepper` by persisting the current step to `sessionStorage` under a caller-supplied key. The persisted value becomes the initial step value, so the stepper survives a page refresh. It adds a `clear()` method to remove the sessionStorage entry. Both hooks are composed together at the `OnboardingFlow` level where two independent steppers track `screensStepper` (which UI screen is visible) and `progressStepper` (the progress-bar denominator) independently.

```javascript
// src/Hooks/useStepper.jsx
export const useStepper = (min = 0, max = 99, { init, onChange } = {}) => {
  const [step, setStep] = useState(init ?? min);

  const validateMax = (step) => { if (step > max) throw new Error(`[useStepper] next > max`); };
  const validateMin = (step) => { if (step < min) throw new Error(`[useStepper] next < min`); };

  const tryCallOnChange = (step) => { onChange && onChange(step, { min, max, init }); return step; };

  const goNext = () => { const next = step + 1; validateMax(next); setStep(tryCallOnChange(next)); return next; };
  const goPrev = () => { const next = step - 1; validateMin(next); setStep(tryCallOnChange(next)); return next; };
  const goTo   = (step) => { validateMin(step); validateMax(step); setStep(tryCallOnChange(step)); return step; };
  const reset  = () => { const next = tryCallOnChange(init ?? min); setStep(next); return next; };
  const getValues = () => ({ min, max, step, init });

  return { getValues, goNext, goPrev, reset, goTo, step, init, min, max };
};

// src/Hooks/useStepperSession.jsx
export const useStepperSession = (key, min, max, { init, onChange } = {}) => {
  const [step, setStep] = useSessionStorage(key, init ?? min);

  const handleChange = (step) => { onChange && onChange(step); setStep(step); };

  return {
    ...useStepper(min, max, { init: step, onChange: handleChange }),
    clear: () => setStep(init, true),
  };
};
```

**Usage in wizard flows**:
```javascript
// FreeUserFlowWrapper.jsx - array-indexed screen switching
const stepper = useStepper(0, 2);
const screens = [<EmailScreen />, <PasswordScreen stepper={stepper} />, <FreeUserSubflow />];
return screens[stepper.step];

// OnboardingFlow.jsx - dual stepper: screen + progress bar
const progressStepper = useStepperSession('onboardingProgress', initProgress.min, initProgress.max, { init: initProgress.step });
const screensStepper  = useStepperSession('onboardingStep', initProgress.onboardingStep || 0, 2);
```

**Reuse potential**: Any multi-screen wizard, onboarding sequence, or checkout flow that needs bounded navigation with optional page-refresh survival. The session variant is especially useful for flows where the user may navigate away and return. The pattern works with any content array (`screens[stepper.step]`).

---
