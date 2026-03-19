# Auth-Aware Analytics Event Dispatcher

**Language**: javascript
**Technology**: react
**Feature**: analytics-tracking
**Source project**: ac-module
**Key files**: src/helpers/trackAnalyticsEvents.js, src/helpers/isUserAuthorized.js, src/Hooks/useTrackSignUpEvents.jsx, src/helpers/extractUTMParams.js

---

## Overview

A small but non-obvious pattern for firing analytics events that must work in both authenticated and unauthenticated contexts. The sign-up flow spans unauthenticated screens (email, password) and authenticated screens (info, onboarding) within the same user journey. Rather than threading auth state through every component that needs to fire an event, `trackAnalyticsEvents` reads the `auth_token` from localStorage at call time and selects the appropriate fetch function automatically.

`useTrackSignUpEvents` wraps `trackAnalyticsEvents` in a `useCallback` hook so the tracking function is stable across renders and can be passed as a prop without causing re-renders.

`extractUTMParams` collects UTM attribution data from localStorage (where the host shell stores it) and merges it into every sign-up API request body.

## Code

```javascript
// src/helpers/isUserAuthorized.js
import { LocalStorage } from 'libModule/LocalStorage';

/**
 * Checks if the current user is authorized.
 * @returns {boolean} true if auth_token is present in localStorage
 */
export const isUserAuthorized = () => Boolean(LocalStorage.get('auth_token'));
```

```javascript
// src/helpers/trackAnalyticsEvents.js
import { fetchWithAuth } from 'libModule/fetchWithAuth';
import { fetchWithoutAuth } from './fetchWithoutAuth';
import { isUserAuthorized } from './isUserAuthorized';
import { getENV } from 'libModule/getENV';

const URL = `https://${getENV.VITE_API_SERVER}/api/${getENV.VITE_API_VERSION}/tracking_events`;

export const trackAnalyticsEvents = (body) => {
  // Select fetch function based on current auth state — checked at call time,
  // not at import time, so transitions mid-flow are handled correctly.
  const fetchFn = isUserAuthorized() ? fetchWithAuth : fetchWithoutAuth;

  try {
    fetchFn(URL, 'POST', body);  // fire-and-forget — no await
  } catch (error) {
    console.log('[trackAnalyticsEvents]', error);
  }
};
```

```javascript
// src/Hooks/useTrackSignUpEvents.jsx
import { useCallback } from 'react';
import { trackAnalyticsEvents } from '../helpers/trackAnalyticsEvents';

export const useTrackSignUpEvents = (email) => {
  return useCallback(
    (name) => {
      // Dev console helper: set window.analyticsLogs = true to see events
      window.analyticsLogs &&
        console.log(`%cAnalytic event: "${name}"`, 'color: red; font-weight: bold');

      trackAnalyticsEvents({
        user: { email, sign_up_progress: name },
      });
    },
    [email]  // stable reference as long as email doesn't change
  );
};
```

```javascript
// src/helpers/extractUTMParams.js
import { LocalStorage } from 'libModule/LocalStorage';

/**
 * Reads UTM attribution data stored by the host shell + HubSpot cookie.
 * Merges into sign-up request bodies for marketing attribution.
 */
export const extractUTMParams = () => {
  const utmParamsString = LocalStorage.get('_utm_params');
  const utmParams = utmParamsString ? JSON.parse(utmParamsString) : {};
  const hubSpotToken = LocalStorage.get('hubspotutk');
  const urlParams = new URLSearchParams(window.location.search);

  return {
    utm_source:   utmParams['utm_source'],
    utm_medium:   utmParams['utm_medium'],
    utm_campaign: utmParams['utm_campaign'],
    utm_term:     utmParams['utm_term'],
    utm_content:  utmParams['utm_content'],
    hutk:         hubSpotToken,         // HubSpot tracking cookie
    query:        urlParams.get('query'),
  };
};
```

## How It Works

1. **Auth state at call time** — `isUserAuthorized()` reads `localStorage` on every invocation, not on hook initialisation. This is intentional: during sign-up, the user transitions from unauthenticated to authenticated within one page session. Events fired before the token is stored use `fetchWithoutAuth`; events after use `fetchWithAuth`.
2. **Fire-and-forget** — `trackAnalyticsEvents` does not `await` the fetch. Analytics events are best-effort; a network failure must not interrupt the sign-up flow. Errors are caught and logged silently.
3. **`useCallback` stability** — `useTrackSignUpEvents` returns a stable function reference (only changing when `email` changes), safe to pass down as a prop or include in dependency arrays.
4. **Dev-mode console helper** — `window.analyticsLogs` is a runtime flag. Setting it in the browser console (`window.analyticsLogs = true`) logs every analytics event name without changing any source code.
5. **UTM from localStorage** — the host shell (a separate MFE) captures UTM params from the initial landing URL and writes them to `_utm_params` in localStorage. This module reads them for attribution on every sign-up API call, bridging the MFE boundary without shared state.

## Usage

```javascript
// In a flow wrapper
const trackEvent = useTrackSignUpEvents(form.email.value);

// Fire at specific sign-up milestones
<EmailScreen onNext={() => trackEvent('emailSubmitted')} />
<PasswordScreen onNext={() => trackEvent('name')} />

// At registration completion
onSignUpDone({ progress }) => {
  trackEvent('signUpComplete');
};

// Enable analytics logging in the browser console
window.analyticsLogs = true;
```

## Related

- Technology: [[react]]
- Feature: [[analytics-tracking]]
- Feature: [[user-registration]]
- Project: [[ac-module]]
