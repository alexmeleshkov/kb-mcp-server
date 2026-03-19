# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## UTM Parameter Persistence and Forwarding Through Registration

**Category**: Configuration
**Location**: `src/helpers/extractUTMParams.js`, `src/helpers/isNeedRedirectAccounts.js`
**Description**: UTM campaign parameters and the HubSpot tracking token (`hutk`) are persisted to `localStorage` (`_utm_params`, `hubspotutk` keys) by `isNeedRedirectAccounts`. When any sign-up or purchase API call is made, `extractUTMParams()` reads them back and spreads them into the request body. This ensures UTM attribution survives across page navigation, password-entry screens, and multi-step registration forms.

The `isNeedRedirectAccounts` helper also strips UTM parameters from stored redirect URLs to prevent them from leaking into final navigation destinations, and handles HubSpot's `__hstc`/`__hssc`/`__hsfp` cookie cluster.

The abandoned-cart pattern fires a POST with `plan_interest` and `abandoned_cart_date` when the user leaves the subscription page via `beforeunload`, capturing intent even for non-converting users.

```javascript
// src/helpers/extractUTMParams.js
export const extractUTMParams = () => {
  const utmParams     = JSON.parse(LocalStorage.get('_utm_params') || '{}');
  const hubSpotToken  = LocalStorage.get('hubspotutk');
  const urlParams     = new URLSearchParams(window.location.search);
  return {
    utm_source:   utmParams['utm_source'],
    utm_medium:   utmParams['utm_medium'],
    utm_campaign: utmParams['utm_campaign'],
    utm_term:     utmParams['utm_term'],
    utm_content:  utmParams['utm_content'],
    hutk:         hubSpotToken,
    query:        urlParams.get('query'),
  };
};

// Usage in SubscriptionsForm.jsx — spread into every API body
const utm = extractUTMParams();
const body = {
  user: { ...currentUser.user, platform_plan: planName, purchase_date: dateToday, ...utm },
  subscription: { plan_id: planId, token: result.token.id, coupon_id: couponId },
};

// Abandoned-cart tracking via beforeunload
useEffect(() => {
  const unloadCallback = async (event) => {
    event.preventDefault();
    fetchWithAuth(usersUrl, 'PUT', {
      user: { plan_interest: planName, abandoned_cart_date: new Date().toISOString() },
    });
    LocalStorage.remove('subscriptionsPlanData');
  };
  window.addEventListener('beforeunload', unloadCallback);
  return () => window.removeEventListener('beforeunload', unloadCallback);
}, [processing, storedPlanData]);
```

**Reuse potential**: Any SaaS sign-up flow where UTM attribution must be threaded from the landing page through multi-step registration to the final conversion event. The `beforeunload` abandoned-cart pattern is directly reusable for any checkout page.

---
