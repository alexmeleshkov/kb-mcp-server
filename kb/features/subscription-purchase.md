# Subscription Purchase

**uses**: [[react]], [[stripe]], [[mobx]], [[react-router-dom]]

---

## Overview

Credit card and purchase-order subscription payment flow. Handles two distinct purchase scenarios: new user (registers + subscribes in one call) and existing registered user (upgrades existing plan). Plan data passed via `LocalStorage('subscriptionsPlanData')` JSON. Coupon validation, proration for upgrades, and abandoned-cart tracking are built in.

**Key characteristics**:
- `planData` read from `LocalStorage('subscriptionsPlanData')` on render — if missing, redirects to `/plans`
- Two payment methods: credit card (Stripe `CardElement`) and purchase order (PO, email-based)
- Coupon validation: live validation against `/api/v*/coupons?token={code}` on blur or when input length ≥ 3
- Proration: for registered users with existing credit card, fetches proration amount from `/api/v*/subscriptions/edit?plan_id={id}`
- `isHideDiscountField`: initially `true` for registered users with existing card (may have coupon already); set to `false` from API response
- Stripe `Elements` wrapper initialized with `loadStripe(getENV.VITE_STRIPE_KEY)` at module level
- Abandoned-cart tracking: on page unload, sends `plan_interest` + `abandoned_cart_date` to backend
- `CompletePurchaseModal` lazily loaded via `React.lazy()` from `modalStore.modalProps.notification`

---

## File Structure

```
src/
  global_components/SubscriptionsContent/
    SubscriptionsContent.jsx               # Observer: orchestrates payment UI + Stripe Elements wrapper
    SubscriptionsContent.scss
  pages/SubscriptionsPage/
    index.jsx                              # Page shell
    components/
      SubscriptionsForm/
        SubscriptionsForm.jsx              # Observer: Stripe CardElement + coupon + submit logic
      CompletePurchaseModal/
        CompletePurchaseModal.jsx          # PO confirmation modal (lazily loaded)
```

---

## Implementation Patterns

### 1. SubscriptionsContent (`SubscriptionsContent.jsx`)

**Purpose**: Outer container. Reads plan from localStorage, computes pricing, renders layout with payment method toggle.

**Coupon calculation**:
```js
totalPlanPrice = couponCode
  ? planPrice - planPrice * (couponPercentOff / 100)
  : planPrice
```

**Proration** (existing registered users with credit card):
- Calls `GET /api/v*/subscriptions/edit?plan_id={planId}`
- Response `result.proration_amount / 100` shown as "Total due today"
- `result.with_coupon` controls whether discount field is shown

**Payment method toggle**: `purchaseRequested` state — `false` = credit card tab, `true` = purchase order tab.

**PO purchase**: Opens `CompletePurchaseModal` via `modalStore.updateModalProps()` with notification type `'purchase_modal'`.

**Back button handler**: On click, records `abandoned_cart_date: new Date().toISOString()` and `plan_interest` to backend (PUT `/api/v*/users` for registered users, or stores in `userStore.registrationFormData` for new users).

**Price display**: `planPrice = planData.plan_price / 100` — API stores prices in cents.

### 2. SubscriptionsForm (`SubscriptionsForm.jsx`)

**Purpose**: Stripe CardElement integration. Single form handles both new-user and existing-user flows.

**Stripe initialization**: `useStripe()`, `useElements()` from `@stripe/react-stripe-js`.

**CardElement style**:
```js
{
  base: {
    color: themeColor === '#ffffff' ? '#5B6671' : '#8E99A4',
    fontSize: '12px',
    fontFamily: "'Inter', sans-serif"
  }
}
```
Theme color read from CSS var `--surface` at render time.

**Submit flow**:
1. `stripe.createToken(elements.getElement(CardElement))` → Stripe token
2. If `isRegisteredUser`: `POST /api/v*/subscriptions` with `{ plan_id, token, coupon_id }`, then PUT user with `{ purchase_date, platform_plan, abandoned_cart_date: null }`
3. If new user (`currentUser` exists): `POST /api/v*/users/sign_up` with user + subscription in same request body
4. New user: stores `auth_token`, calls `onPurchaseDone({ authToken })` if callback provided, else navigates

**Coupon validation**:
- Validated on `blur` or when input length ≥ 3 or length === 0
- Valid: `setCoupounData({ code, precentOff: couponInfo.percent_off })`
- Invalid error message: "This coupon code is invalid. Please try again, or complete your purchase without a coupon."
- Tracks `lastInvalidCoupon` to avoid repeated API calls for the same bad code

**Submit disabled when**: `processing || !stripe || !elements || !cardComplete || (couponInput && !couponId) || couponError`

**Abandoned-cart on `beforeunload`**: Fires if `storedPlanData` is set and not currently processing. For new users, creates a partial user record.

**API endpoints**:
- `POST /api/v*/users/sign_up` — new user registration + subscription
- `POST /api/v*/subscriptions` — existing user subscription
- `PUT /api/v*/users` — update user purchase metadata
- `GET /api/v*/coupons?token={code}` — coupon validation

---

## Dependencies

**NPM packages**:
- `@stripe/stripe-js` — `loadStripe`
- `@stripe/react-stripe-js` — `Elements`, `CardElement`, `useStripe`, `useElements`

**Configuration**:
- `VITE_STRIPE_KEY` — Stripe publishable key (read via `getENV`)

**libModule remotes**:
- `fetchWithAuth` — authenticated API calls
- `userStore` — user info, registration form data, auth token
- `LocalStorage` — plan data, auth token, redirects
- `modalStore` — PO confirmation modal

---

## Integration Points

**Entry**: `subscriptionsPlanData` must be set in LocalStorage before navigating to `/subscriptions`. Set by `PlanDescription` component when user clicks a plan CTA.

**New user path**: `userStore.registrationFormData` holds the user's registration data from the free/paid sign-up flow — merged with subscription in one API call.

**Post-purchase redirect**: Uses `custom_redirect` from localStorage if set, otherwise `redirect_page`, otherwise `/graphics`. For plans redirect, goes to `/graphics` to avoid loop.

---

## ac-module Implementation

`SubscriptionsContent` is used both from `SubscriptionsPage` (standalone page) and inside the `PaidUserFlowWrapper` sign-up flow (embedded purchase step). The `onPurchaseDone` callback allows the embedding context to handle post-purchase navigation differently. `SubscriptionsPage` exposes it as a Module Federation remote at `./SubscriptionsPage`.

---

## Related

**Features**: [[plan-selection]], [[user-registration]], [[stripe-user-signup]]
**UI Features**: [[payment-form-ui]]
**Technologies**: [[react]], [[stripe]], [[mobx]], [[react-router-dom]]
**Projects**: [[ac-module]]
