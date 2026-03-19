# Payment Form UI

**Category**: Interface
**Related Projects**: [[ac-module]]
**uses**: [[react]], [[stripe]], [[mobx]]
**Backend Features**: [[subscription-purchase]]

---

## Overview

Payment method toggle between credit card (Stripe `CardElement`) and purchase order (PO) modes. The left column shows an order summary (plan type, price, coupon, total); the right column shows the payment method tabs and the active payment form. The entire component is wrapped in Stripe's `Elements` provider.

**Key characteristics**:
- Payment method toggle is button-based (not a tab component) — two icon buttons side by side
- Credit card mode: Stripe `CardElement` + optional discount code input
- PO mode: informational text + "Purchase by PO" button (no card input)
- Order summary dynamically reflects coupon discount and proration amount
- Discount field conditionally rendered based on `isHideDiscountField` prop
- Coupon validation feedback inline: valid message shown on upgrade path; error text below field
- `CompletePurchaseModal` lazily loaded via `React.Suspense` — only rendered when `modalProps.notification` is set

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────────────────────────────┐
│  [Header: GoBackButton | GipperLogo | empty]    │
├─────────────────────────────────────────────────┤
│  [MainContent: "Complete your purchase"]        │
│  "Have questions? Chat with us" link            │
│                                                 │
│  ┌──────────────────┐  ┌───────────────────┐    │
│  │  Order Summary   │  │  Payment Method   │    │
│  │                  │  │                   │    │
│  │  Plan type       │  │ [💳CC] [📋PO]     │    │
│  │  $price/year     │  │                   │    │
│  │  ─────────────   │  │ [Stripe CardElem] │    │
│  │  Discount (cond) │  │ [Discount field]  │    │
│  │  ─────────────   │  │                   │    │
│  │  Total due today │  │ [Purchase by card]│    │
│  │  $amount         │  │ 🔒 Secure checkout│    │
│  └──────────────────┘  └───────────────────┘    │
└─────────────────────────────────────────────────┘
```

**Placement**: Accessible via `/subscriptions` route or embedded in paid sign-up flow.

---

## Visual Elements

### Order Summary (Left Column)

**Plan info**:
- `{planType}` heading (h5)
- `${planPrice} / year`

**Discount row** (shown when `couponCode !== '' && couponPercentOff !== 100 && !isHideDiscountField`):
- Coupon code label + `-{couponPercentOff}%` discount value

**Total row** (after divider):
- "Total due today:"
- `${prorationAmount ? prorationAmount : totalPlanPrice}` — proration takes precedence over coupon discount

### Payment Method Toggle

Two button elements (not `Button` component — raw `<button>` elements):
- Credit card: `CreditCard` icon (size 40) — active when `!purchaseRequested`
- Purchase order: `ClipboardList` icon (size 45) — active when `purchaseRequested`
- Active state uses CSS class `active`, icon color changes to `var(--selected_green)` when active, `var(--icons)` when inactive

### Stripe CardElement

**Styling**: Theme-aware — checks `window.getComputedStyle(document.documentElement).getPropertyValue('--surface')`:
- `'#ffffff'` (light mode): text `#5B6671`
- Other (dark mode): text `#8E99A4`
- Font: `'Inter', sans-serif`, size `12px`

**Container**: `card_error` class applied when error state is set.

### Discount Code Field

- Vanilla `<input>` (not a uiModule input) with class `coupon_input`
- `cupon_error` class applied on error (note: typo in source — `cupon` not `coupon`)
- Validation triggers on: `onChange` (when length ≥ 3 or length = 0) and `onBlur`
- Valid upgrade coupon: shows message "This coupon is valid! On upgrades, we apply the discount to your next full term..."

### PO Tab Content

- Heading "Complete purchase by PO" (h4)
- Informational text about sales team email follow-up
- "Purchase by PO" button → triggers `CompletePurchaseModal` via `modalStore`

---

## Responsive Behavior

No explicit responsive breakpoints observed in the component JSX. Layout uses flex/grid defined in `SubscriptionsContent.scss`.

---

## User Flows

### Credit Card Purchase

1. Page loads with plan data from localStorage
2. Order summary shows plan type + price
3. User selects "Credit card" tab (active by default)
4. User enters card details in Stripe `CardElement`
5. Optionally enters discount code → live validation (≥ 3 chars trigger API)
6. Click "Purchase by card" → `stripe.createToken()` → submit to backend
7. Redirected to app (registered user) or `onPurchaseDone` called (new user)

### Purchase Order

1. User clicks PO tab (ClipboardList icon)
2. Informational text shown, no card field
3. Click "Purchase by PO" → `handleContinuePurchase()` → `modalStore.updateModalProps()`
4. Modal appears confirming PO request and explaining email follow-up
5. Close modal → `onPurchaseDone()` called

### Abandoned Cart

- On `beforeunload` (if not processing): saves `plan_interest` + `abandoned_cart_date` to backend
- For new users with `registrationFormData`: fires sign_up with `abandoned_cart_date`

---

## Integration Points

**Backend Features Used**:
- [[subscription-purchase]] — all payment logic, API calls, coupon validation

**Technologies**:
- [[stripe]] — `Elements` wrapper, `CardElement`, `useStripe`, `useElements`
- [[mobx]] — `observer` on `SubscriptionsContent` and `SubscriptionsForm`

**Data Flow**:
- Input: `planData` from `LocalStorage('subscriptionsPlanData')`, `prorationAmount` from `/subscriptions/edit`
- Display: dynamic price, coupon discount, total
- Output: stripe token → purchase API → navigation

---

## Component Hierarchy

```
SubscriptionsPage / embedded in PaidUserFlowWrapper
└── SubscriptionsContent (observer)
    ├── Background
    ├── Header (GoBackButton | GipperLogo)
    └── MainContent ("Complete your purchase")
        └── wrapper_payment_method
            ├── Left column (order summary)
            │   ├── plan type + price
            │   ├── CouponBody (conditional)
            │   ├── Divider
            │   └── total due
            └── Right column
                ├── Payment method toggle buttons
                ├── [credit card mode] Elements → SubscriptionsForm
                │   ├── Label → CardElement
                │   ├── Label → coupon input (conditional)
                │   ├── Button "Purchase by card"
                │   └── "🔒 100% Secure checkout"
                └── [PO mode] PO info + "Purchase by PO" Button
    └── React.Suspense → CompletePurchaseModalLazy
```

---

## Visual Design Patterns

**Color Usage**:
- Active payment method icon: `var(--selected_green)`
- Inactive icon: `var(--icons)`
- Card error container: `card_error` class
- Secure checkout icon: `var(--placeholder_text)`

**Typography**:
- Total price: `inter text_md`
- Plan type: `inter h5`
- Coupon discount percent: `inter text_md`
- Discount info message: `inter text_xs`

---

## Notes

- The discount field is a raw `<input>` element, not using the uiModule input components
- The class name typo `cupon_error` (one `p`) is in the source — must match in CSS
- `CompletePurchaseModal` uses `React.lazy` + `React.Suspense` — only loaded when PO purchase is confirmed

---

## Related

**UI Features**: [[plans-page-ui]], [[public-layout]]
**Backend Features**: [[subscription-purchase]], [[plan-selection]]
**Technologies**: [[react]], [[stripe]], [[mobx]]
**Projects**: [[ac-module]]
