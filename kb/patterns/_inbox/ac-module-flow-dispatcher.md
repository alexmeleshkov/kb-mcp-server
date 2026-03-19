# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Flow Dispatcher: Single Entry Point Routes to Multiple Flow Wrappers

**Category**: Architecture
**Location**: `src/pages/SignUpFlowsPage/index.jsx`, `src/helpers/getFlowInfo.js`
**Description**: A single `SignUpFlowsPage` component acts as a router/dispatcher for five distinct sign-up experiences. The correct flow is determined by inspecting the current URL pathname and a `subscriptionsPlanData` value in localStorage. The result is a `{ name, screenIndex }` descriptor used to look up the flow component from a static map. This separates routing logic from flow implementation and allows multiple URL paths to resolve to the same page component while rendering completely different UX.

```javascript
// src/helpers/getFlowInfo.js
export const getFlowInfo = () => {
  if (window.location.pathname.includes('sign_up_stripe_user')) {
    return { screenIndex: LocalStorage.get('isStripeUser') ? 1 : 0, name: 'stripe' };
  }
  if (window.location.pathname.includes('edit_invited_user')) {
    return { screenIndex: 0, name: 'invited' };
  }
  if (window.location.pathname.includes('onboarding')) {
    return { screenIndex: 0, name: 'onboarding' };
  }
  const planName = getPlanName(); // reads localStorage
  if (planName === 'Free') return { screenIndex: 0, name: 'free' };
  return { screenIndex: 0, name: 'paid' };
};

// src/pages/SignUpFlowsPage/index.jsx
const flows = {
  paid:       PaidUserFlowWrapper,
  free:       FreeUserFlowWrapper,
  invited:    InvitedUserFlowWrapper,
  stripe:     StripeFlowWrapper,
  onboarding: OnboardingFlow,
};

const SignUpFlowsPage = observer(() => {
  const flowInfo = getFlowInfo();
  const Flow = flows[flowInfo.name];
  return (
    <Flow
      planName={planName}
      utm={utm}
      toastError={toastError}
      screenIndex={flowInfo.screenIndex}
      user={user}
      onSignUpDone={onSignUpDone}
    />
  );
});
```

**Reuse potential**: Any application that has a single URL space that must render different wizard flows depending on context (plan type, invitation status, OAuth origin). Centralising the dispatch logic in `getFlowInfo()` keeps the page component thin and makes adding a new flow a two-line change.

---
