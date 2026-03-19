# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Auth-Aware Analytics Dispatcher

**Category**: Architecture
**Location**: `src/helpers/trackAnalyticsEvents.js`, `src/helpers/isUserAuthorized.js`, `src/Hooks/useTrackSignUpEvents.jsx`
**Description**: `trackAnalyticsEvents` decides which fetch function to use based on whether a valid `auth_token` exists in localStorage. If the user is authenticated, it calls `fetchWithAuth`; otherwise it calls `fetchWithoutAuth`. This means a single analytics call works across the full registration funnel — from the email screen (unauthenticated) through to the onboarding flow (authenticated) — without the caller needing to track login state.

`useTrackSignUpEvents` wraps `trackAnalyticsEvents` in a `useCallback` that captures the user's email and prepends it as the `user.email` field, plus logs events to the console when `window.analyticsLogs` is set (a debug flag that avoids modifying console calls in production).

```javascript
// src/helpers/isUserAuthorized.js
export const isUserAuthorized = () => Boolean(LocalStorage.get('auth_token'));

// src/helpers/trackAnalyticsEvents.js
export const trackAnalyticsEvents = (body) => {
  const fetchFn = isUserAuthorized() ? fetchWithAuth : fetchWithoutAuth;
  try {
    fetchFn(`https://${getENV.VITE_API_SERVER}/api/${getENV.VITE_API_VERSION}/tracking_events`, 'POST', body);
  } catch (error) {
    console.log('[trackAnalyticsEvents]', error);
  }
};

// src/Hooks/useTrackSignUpEvents.jsx
export const useTrackSignUpEvents = (email) => {
  return useCallback((name) => {
    window.analyticsLogs &&
      console.log(`%cAnalytic event: "${name}"`, 'color: red; font-weight: bold;');

    trackAnalyticsEvents({ user: { email, sign_up_progress: name } });
  }, [email]);
};

// Usage in a flow wrapper
const trackEvent = useTrackSignUpEvents(form.email.value);
// ...
<PasswordScreen onSubmit={() => trackEvent('name')} />
// Later in OnboardingFlow:
trackAnalyticEvent('defaultLogo');
trackAnalyticEvent('logoBackgroundRemoval');
trackAnalyticEvent('colorExtraction');
```

**Reuse potential**: Any application that fires tracking events during a multi-step flow that straddles the authentication boundary. The pattern is fire-and-forget (errors are caught and logged, not thrown), which is appropriate for analytics.

---
