# Analytics Tracking

**uses**: [[react]]

---

## Overview

Sign-up analytics events sent to a backend tracking API. The system is auth-aware: events fired before login use unauthenticated fetch, events after login use authenticated fetch. UTM parameters and HubSpot token are extracted from localStorage and URL and forwarded in sign-up API calls throughout the registration flow.

**Key characteristics**:
- Single backend endpoint: `POST /api/v*/tracking_events`
- Auth detection: `isUserAuthorized()` checks `LocalStorage('auth_token')` to switch between `fetchWithAuth` and `fetchWithoutAuth`
- Events are fire-and-forget — no await, errors only logged to console
- `useTrackSignUpEvents(email)` returns a `useCallback`-memoized function bound to the user's email
- Debug mode: `window.analyticsLogs = true` enables colored console logs for each event
- UTM params read from `LocalStorage('_utm_params')` (JSON string) + HubSpot token from `LocalStorage('hubspotutk')` + `query` from URL search param
- UTM params forwarded in: email validation body, sign_up body, subscription body, abandoned-cart body

---

## File Structure

```
src/
  Hooks/
    useTrackSignUpEvents.jsx               # React hook: memoized event dispatcher bound to email
  helpers/
    trackAnalyticsEvents.js                # Core dispatcher: auth-aware POST to tracking API
    extractUTMParams.js                    # Reads UTM + HubSpot token from localStorage + URL
```

---

## Implementation Patterns

### 1. trackAnalyticsEvents (`helpers/trackAnalyticsEvents.js`)

**Purpose**: Auth-aware analytics event POST.

**API endpoint**: `POST https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/tracking_events`

**Request body** (example from sign-up flow):
```json
{ "user": { "email": "...", "sign_up_progress": "name" } }
```

**Auth dispatch**:
```js
const fetchFn = isUserAuthorized() ? fetchWithAuth : fetchWithoutAuth;
fetchFn(URL, 'POST', body);
```
No await — fire and forget. Errors caught and logged only.

### 2. useTrackSignUpEvents (`Hooks/useTrackSignUpEvents.jsx`)

**Purpose**: React hook that binds `trackAnalyticsEvents` to a specific email.

**Returns**: `useCallback((name) => { ... }, [email])` — memoized by email.

**Debug**: When `window.analyticsLogs` is truthy, logs the event name to console in red+bold.

**Usage across flows**:
- `FreeUserFlowWrapper`: `useTrackSignUpEvents(form.email.value)`
- `InvitedUserFlowWrapper`: `useTrackSignUpEvents(invite.user?.email)`
- `OnboardingFlow`: `useTrackSignUpEvents(user.email)`

**Event names used in the project**:
- `'name'` — after password step, before info step
- `'defaultLogo'` — on onboarding logo screen mount
- `'logoBackgroundRemoval'` — after successful BG removal
- `'colorExtraction'` — after color extraction from logo
- `'addColors'` — when logo upload is skipped

### 3. extractUTMParams (`helpers/extractUTMParams.js`)

**Purpose**: Assembles UTM + attribution params to include in API requests.

**Sources**:
- `LocalStorage('_utm_params')` → JSON string with `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`
- `LocalStorage('hubspotutk')` → HubSpot tracking cookie value
- `window.location.search` URLSearchParams `query` param

**Returns**:
```js
{
  utm_source, utm_medium, utm_campaign, utm_term, utm_content,
  hutk: hubSpotToken,
  query
}
```
Spread directly into request bodies for sign_up, onboarding email, and subscription calls.

---

## Dependencies

**libModule remotes**:
- `fetchWithAuth` — authenticated HTTP
- `fetchWithoutAuth` (local helper in `helpers/fetchWithoutAuth.js`)
- `LocalStorage` — reading UTM and HubSpot token
- `getENV` — API server/version

---

## Integration Points

**Where events are fired**:
- `FreeUserFlowWrapper` — after password screen (name = `'name'`)
- `FreeUserSubflow` — implicitly via `onSignUpDone` progress
- `OnboardingFlow` — `'defaultLogo'`, `'logoBackgroundRemoval'`, `'colorExtraction'`, `'addColors'`
- All flows with `useTrackSignUpEvents` hook

**Where UTM params are forwarded**:
- `useCommonUserSignUpForm` → onboarding email API call
- `FreeUserSubflow` → sign_up body
- `SubscriptionsForm` → sign_up + subscription body
- `PlansPageContent` → abandoned-cart sign_up body

---

## ac-module Implementation

The project uses `_utm_params` (underscore prefix) as the localStorage key for UTM data, distinguishing it from other keys. The HubSpot cookie value is stored separately under `hubspotutk`. The `hutk` field in the request body corresponds to the `hubspotutk` cookie value from the browser's document.cookie (also extracted in `FreeUserSubflow` directly via regex).

---

## Related

**Features**: [[user-registration]], [[subscription-purchase]]
**Technologies**: [[react]]
**Projects**: [[ac-module]]
