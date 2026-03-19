# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Stripe CardElement with Dual-Path Purchase (New User vs Existing User Upgrade)

**Category**: Data Access / LLM Integration
**Location**: `src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx`, `src/global_components/SubscriptionsContent/SubscriptionsContent.jsx`
**Description**: A single `SubscriptionsForm` handles two distinct checkout paths inside the same `@stripe/react-stripe-js` `<Elements>` context. The `isRegisteredUser` flag switches the API call: existing users call `POST /subscriptions` with `fetchWithAuth`; new unregistered users call `POST /users/sign_up` with `fetchWithoutAuth`, combining registration and subscription in one request. Both paths tokenise the card via `stripe.createToken(elements.getElement(CardElement))` before branching.

The parent `SubscriptionsContent` initialises the Stripe promise once at module scope (`loadStripe(key)`) and computes proration amounts for registered users by calling `GET /subscriptions/edit?plan_id=…` on mount. Coupon validation runs in real-time as the user types (debounced by checking `value.length >= 3`). The payment method toggle (Credit card vs Purchase Order) is a separate UI state in `SubscriptionsContent` that conditionally renders either the `<Elements><SubscriptionsForm /></Elements>` subtree or a PO confirmation view.

```javascript
// SubscriptionsContent.jsx — initialise Stripe once, lazy-load modal
const stripePromise = loadStripe(getENV.VITE_STRIPE_KEY);

const CompletePurchaseModalLazy = React.lazy(() =>
  import('../../pages/SubscriptionsPage/components/CompletePurchaseModal/CompletePurchaseModal')
);

// payment method toggle
{purchaseRequested ? (
  <div>... PO flow ...</div>
) : (
  <Elements stripe={stripePromise}>
    <SubscriptionsForm planData={planData} isRegisteredUser={isRegisteredUser} ... />
  </Elements>
)}

// SubscriptionsForm.jsx — dual path on submit
const handleSubmit = async (event) => {
  event.preventDefault();
  const result = await stripe.createToken(elements.getElement(CardElement));
  if (result.error) { setError(result.error); return; }

  if (isRegisteredUser) {
    // upgrade existing subscription
    const body = { subscription: { plan_id: planId, token: result.token.id, coupon_id: couponId } };
    const response = await fetchWithAuth(subscriptionsUrl, 'POST', body);
    if (response.success) navigate(redirectPath);
  } else {
    // register + subscribe in one call
    const body = {
      user: { ...currentUser.user, platform_plan: planName, purchase_date: dateToday, ...utm },
      subscription: { plan_id: planId, token: result.token.id, coupon_id: couponId },
    };
    const registeredUser = await fetchWithoutAuth(signUpURL, 'POST', body);
    LocalStorage.set('auth_token', registeredUser.auth_token);
    onPurchaseDone({ authToken: registeredUser.auth_token });
  }
};

// Real-time coupon validation
const handleInputCoupon = async (event) => {
  const value = event.target.value;
  if (event.type === 'blur' || value.length >= 3 || value.length === 0) {
    const couponInfo = await fetchWithoutAuth(`${couponsUrl}?token=${value}`);
    setCoupounData({ code: value, precentOff: couponInfo.percent_off });
  }
};
```

**Reuse potential**: Any SaaS checkout that must handle both new-user registration+payment and existing-user plan upgrade in a single form. The `isRegisteredUser` branch pattern cleanly separates the two server interactions while sharing card capture UI. The lazy-loaded confirmation modal avoids loading modal code until needed.

---
