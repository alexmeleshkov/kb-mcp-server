# Stripe

**Category**: Payment Processing Service
**Website**: https://stripe.com
**Documentation**: https://stripe.com/docs

---

## Overview

Stripe provides hosted payment infrastructure — card tokenization, subscription management, and coupon validation. The `@stripe/react-stripe-js` package wraps Stripe Elements for React embedding.

---

## ac-module Implementation

**Role**: Credit card payment processing for new user sign-up with subscription purchase and existing user plan upgrades.

**Initialization**: `loadStripe(getENV.VITE_STRIPE_KEY)` is called once at module level in `SubscriptionsContent.jsx`, returning a promise stored as `stripePromise`. This is passed to the `<Elements stripe={stripePromise}>` provider which wraps `SubscriptionsForm`.

**Files**:
- `src/global_components/SubscriptionsContent/SubscriptionsContent.jsx` — calls `loadStripe`, renders `<Elements>` provider, manages proration fetch and coupon state; wraps `SubscriptionsForm` inside `<Elements>`
- `src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx` — uses `useStripe()`, `useElements()`, renders `<CardElement>`; handles both new-user and existing-user purchase paths
- `src/pages/SignUpFlowsPage/flows/Stripe/StripeFlowWrapper.jsx` — special flow for Stripe-before-account users; 2-screen stepper: password set → info/purchase
- `src/pages/SignUpFlowsPage/flows/Stripe/StripeSubflow.jsx` — the purchase step inside the Stripe sign-up flow
- `src/pages/SignUpFlowsPage/flows/Paid/Screens/Purchase/Purchase.jsx` — `PaidUserFlowWrapper` purchase screen, embeds `SubscriptionsContent`

**CardElement styling**: dynamically reads `--surface` CSS variable from `document.documentElement` to switch between light (`#ffffff`) and dark text colors (`#5B6671` vs `#8E99A4`). Font: `'Inter', sans-serif` at `12px`.

**Two distinct purchase paths** in `SubscriptionsForm.handleSubmit`:
1. **New user** (`!isRegisteredUser`, `currentUser` set): calls `fetchWithoutAuth(signUpURL, 'POST', body)` combining registration data + subscription token. Sets `auth_token` in LocalStorage on success.
2. **Existing user** (`isRegisteredUser`): calls `fetchWithAuth(subscriptionsUrl, 'POST', body)` with just the plan and token. Then updates user record with `purchase_date` and `platform_plan`.

**Coupon validation**: `GET /api/<version>/coupons?token=<code>` — validated in real time on input blur or when length ≥ 3. Returns `{ id, percent_off }`. Applied to proration display only for upgrades (discount applied to next full term, not current proration).

**Proration**: `GET /api/<version>/subscriptions/edit?plan_id=<id>` — fetched on component mount for registered users with a saved card. Returns `proration_amount` (in cents) to show "Total due today" that may differ from the plan price.

**Payment method toggle**: `SubscriptionsContent` shows a Credit Card / Purchase Order toggle. When PO is selected, Stripe form is hidden and a modal confirmation flow fires instead. Only the credit card path uses Stripe Elements.

**API endpoints used**:
- `POST /api/<version>/subscriptions` — existing user upgrade
- `POST /api/<version>/users/sign_up` — new user register + subscribe (combined)
- `GET /api/<version>/coupons?token=<code>` — coupon validation
- `GET /api/<version>/subscriptions/edit?plan_id=<id>` — proration calculation

**Integration Points**:
- [[mobx]]: `SubscriptionsForm` reads `userStore.registrationFormData` to build the new-user sign-up body
- [[react-router-dom]]: navigates to `/graphics` or a stored redirect URL on purchase success
- [[subscription-purchase]]: feature implemented by these files

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[subscription-purchase]], [[stripe-user-signup]], [[plan-selection]]
**Technologies often used with**: [[react]], [[mobx]], [[react-router-dom]]
