# React Sign-Up Flow Dispatcher Pattern

**Language**: javascript
**Technology**: react
**Feature**: user-registration
**Source project**: ac-module
**Key files**: src/pages/SignUpFlowsPage/index.jsx, src/helpers/getFlowInfo.js

---

## Overview

A single route (`/sign_up`, `/onboarding`, `/edit_invited_user`, `/sign_up_stripe_user`) renders one component — `SignUpFlowsPage` — which inspects the URL path and user state to select and mount the correct flow wrapper from a static map. This avoids duplicating route definitions for flows that share the same URL shell and keeps the router free of flow-selection logic.

`getFlowInfo` performs URL-path inspection and local-storage reads to return `{ name, screenIndex }`, then `SignUpFlowsPage` uses `name` as a key into a `flows` object to get the component constructor.

## Code

```javascript
// src/helpers/getFlowInfo.js
import { LocalStorage } from 'libModule/LocalStorage';
import { getPlanName } from './getPlanName';

export const getFlowInfo = () => {
  // Stripe users: password was already set; optionally resume at screen 1
  const isStripe = window.location.pathname.includes('sign_up_stripe_user');
  if (isStripe) {
    return {
      screenIndex: LocalStorage.get('isStripeUser') ? 1 : 0,
      name: 'stripe',
    };
  }

  const isInvited = window.location.pathname.includes('edit_invited_user');
  if (isInvited) return { screenIndex: 0, name: 'invited' };

  const isOnboarding = window.location.pathname.includes('onboarding');
  if (isOnboarding) return { screenIndex: 0, name: 'onboarding' };

  // Default: plan name determines free vs. paid flow
  const planName = getPlanName();
  if (planName === 'Free') return { screenIndex: 0, name: 'free' };

  return { screenIndex: 0, name: 'paid' };
};
```

```javascript
// src/pages/SignUpFlowsPage/index.jsx
import { useNavigate } from 'react-router-dom';
import { observer } from 'mobx-react-lite';
import { userStore } from 'libModule/userStore';
import { useSessionStorage } from 'libModule/useSessionStorage';
import { getFlowInfo } from '../../helpers/getFlowInfo';
import { getPlanName } from '../../helpers/getPlanName';
import { extractUTMParams } from '../../helpers/extractUTMParams';
import { PaidUserFlowWrapper } from './flows/Paid/PaidUserFlowWrapper';
import { FreeUserFlowWrapper } from './flows/Free/FreeUserFlowWrapper';
import { InvitedUserFlowWrapper } from './flows/Invited/InvitedUserFlowWrapper';
import { StripeFlowWrapper } from './flows/Stripe/StripeFlowWrapper';
import { OnboardingFlow } from './flows/Onboarding/OnboardingFlow';
import { useToast } from 'uiModule/ToastProvider';

// Static map: flow name → component constructor
const flows = {
  paid:       PaidUserFlowWrapper,
  free:       FreeUserFlowWrapper,
  invited:    InvitedUserFlowWrapper,
  stripe:     StripeFlowWrapper,
  onboarding: OnboardingFlow,
};

const SignUpFlowsPage = observer(() => {
  const [onboardingMeta, setOnboardingMeta] = useSessionStorage('onboardingMeta', null);
  const toast = useToast() || {};
  const navigate = useNavigate();
  const planName = getPlanName();
  const utm = extractUTMParams();
  const flowInfo = getFlowInfo();               // URL + localStorage inspection
  const user = userStore.userInfo;

  // Toast that degrades gracefully when ToastProvider is from a different MFE context
  const toastError = {
    set: (msg) => {
      if (toast?.showToast) {
        toast.showToast(msg, { variant: 'warning', duration: 7000, withCloseButton: false });
      } else {
        console.log('%cToast message: %c%s', 'color: brown;', 'color: red; font-weight: bold;', msg);
      }
    },
  };

  const onSignUpDone = ({ progress }) => {
    userStore.setOnboardingMeta({ progress });
    setOnboardingMeta({ progress });
    navigate('/onboarding');
  };

  // Select the flow component from the static map
  const Flow = flows[flowInfo.name];

  return (
    <Flow
      planName={planName}
      utm={utm}
      toastError={toastError}
      screenIndex={flowInfo.screenIndex}
      user={user}
      onSignUpDone={onSignUpDone}
      initProgress={onboardingMeta?.progress}
    />
  );
});

export default SignUpFlowsPage;
```

## How It Works

1. **`getFlowInfo` — URL-first detection** — checks `window.location.pathname` for special path segments in priority order: Stripe > invited > onboarding > plan name. This avoids query-param fragility for server-rendered or deep-linked URLs.
2. **Static `flows` map** — the dispatcher uses a plain object keyed by flow name, not a switch statement or dynamic import. Adding a new flow requires two changes: one entry in `flows` and one condition in `getFlowInfo`.
3. **`screenIndex` for mid-flow resume** — Stripe users may have completed the password step before creating an account; `LocalStorage.get('isStripeUser')` lets the dispatcher start at screen 1 instead of 0.
4. **Graceful toast degradation** — when this module is consumed by a host shell that uses a different `ToastProvider` instance (common in MFE setups where context doesn't cross the federation boundary), the toast falls back to `console.log` with CSS styling.
5. **MobX `observer`** — wraps the page so it re-renders when `userStore.userInfo` changes (e.g., after a token is stored).

## Usage

```javascript
// Router.jsx — single route covers all sign-up variants
{
  path: '/sign_up',
  element: <SignUpFlowsPage />,
}
// The same component also handles /onboarding, /edit_invited_user,
// /sign_up_stripe_user — router aliases them to the same element.
```

## Related

- Technology: [[react]]
- Technology: [[mobx]]
- Feature: [[user-registration]]
- Feature: [[invite-based-signup]]
- Feature: [[stripe-user-signup]]
- Feature: [[onboarding-flow]]
- Project: [[ac-module]]
