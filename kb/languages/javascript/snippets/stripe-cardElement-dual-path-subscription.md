# Stripe CardElement with Dual-Path: New User Signup + Existing User Upgrade

**Language**: javascript
**Technology**: stripe
**Feature**: subscription-purchase
**Source project**: ac-module
**Key files**: src/global_components/SubscriptionsContent/SubscriptionsContent.jsx, src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx

---

## Overview

A single Stripe payment form handles two completely different backend flows from one component:

- **New user path** — collects registration form data from `userStore`, calls `/users/sign_up` with embedded subscription token, stores the returned `auth_token`, and redirects.
- **Existing user path** (`isRegisteredUser`) — calls `/subscriptions` with the token, then updates the user record with purchase metadata, and handles proration for plan upgrades.

The outer `SubscriptionsContent` component initialises `loadStripe`, fetches proration data, manages the credit card / purchase-order toggle, handles the abandoned-cart `beforeunload` save, and coupon validation. The inner `SubscriptionsForm` holds the Stripe CardElement and submit logic.

## Code

```javascript
// src/global_components/SubscriptionsContent/SubscriptionsContent.jsx (abridged)
import { loadStripe } from '@stripe/stripe-js';
import { Elements } from '@stripe/react-stripe-js';
import { SubscriptionsForm } from '../../pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm';

const stripePromise = loadStripe(getENV.VITE_STRIPE_KEY);

export const SubscriptionsContent = observer(({ onPurchaseDone }) => {
  const planData = JSON.parse(LocalStorage.get('subscriptionsPlanData'));
  const isRegisteredUser = !!userStore.userInfo.email;
  const planId = planData.plan_id;
  const planPrice = planData.plan_price / 100;

  const [totalPlanPrice, setTotalPlanPrice] = useState(planPrice);
  const [couponPercentOff, setCouponPercentOff] = useState(100);
  const [couponCode, setCouponCode] = useState('');
  const [prorationAmount, setProrationAmount] = useState(null);
  const [isHideDiscountField, setIsHideDiscountField] = useState(true);
  const [purchaseRequested, setPurchaseRequested] = useState(false); // credit card vs PO toggle

  useEffect(() => {
    // Fetch proration only for registered users who already have a card on file
    if (isRegisteredUser && userStore.userInfo.payed_credit_card) {
      fetchWithAuth(`${editSubscriptionUrl}?plan_id=${planId}`)
        .then((result) => {
          setIsHideDiscountField(result.with_coupon);
          setProrationAmount(result.proration_amount / 100);
        })
        .catch(() => setIsHideDiscountField(false));
    } else {
      setIsHideDiscountField(false);
    }
    // Recalculate displayed total when coupon changes
    setTotalPlanPrice(
      couponCode ? planPrice - planPrice * (couponPercentOff / 100) : planPrice
    );
  }, [couponPercentOff, planPrice, couponCode]);

  return (
    <div className="wrapper_payment_method">
      {/* Payment method toggle: Credit Card vs Purchase Order */}
      <button onClick={() => setPurchaseRequested(false)}>Credit card</button>
      <button onClick={() => setPurchaseRequested(true)}>Purchase order</button>

      {purchaseRequested ? (
        <PurchaseOrderTab onContinue={handleContinuePurchase} />
      ) : (
        // Wrap form in Stripe Elements provider
        <Elements stripe={stripePromise}>
          <SubscriptionsForm
            planData={planData}
            totalPlanPrice={totalPlanPrice}
            prorationAmount={prorationAmount}
            planId={planId}
            setCoupounData={({ code, precentOff }) => {
              setCouponCode(code);
              setCouponPercentOff(precentOff);
            }}
            isHideDiscountField={isHideDiscountField}
            isRegisteredUser={isRegisteredUser}
            onPurchaseDone={onPurchaseDone}
          />
        </Elements>
      )}
    </div>
  );
});
```

```javascript
// src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx (abridged)
import { CardElement, useStripe, useElements } from '@stripe/react-stripe-js';

export const SubscriptionsForm = observer(({
  planData, planId, isRegisteredUser, isHideDiscountField,
  prorationAmount, totalPlanPrice, setCoupounData, onPurchaseDone,
}) => {
  const stripe = useStripe();
  const elements = useElements();
  const [couponId, setCouponId] = useState(false);
  const [lastInvalidCoupon, setLastInvalidCoupon] = useState('');

  // Theme-aware CardElement styling: reads CSS custom property
  const themeColor = window.getComputedStyle(document.documentElement)
    .getPropertyValue('--surface');
  const cardStyle = {
    base: {
      color: themeColor === '#ffffff' ? '#5B6671' : '#8E99A4',
      fontSize: '12px',
      fontFamily: "'Inter', sans-serif",
    },
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!stripe || !elements) return;
    if (error) { elements.getElement('card').focus(); return; }

    setProcessing(true);
    const result = await stripe.createToken(elements.getElement(CardElement));
    if (result.error) { setError(result.error); setProcessing(false); return; }

    try {
      if (isRegisteredUser) {
        // Path 1: upgrade existing subscription
        const resp = await fetchWithAuth(subscriptionsUrl, 'POST', {
          subscription: { plan_id: planId, token: result.token.id, coupon_id: couponId },
        });
        if (resp.success) {
          fetchWithAuth(usersUrl, 'PUT', { user: { purchase_date: dateToday, platform_plan: planName } });
          navigate(resolvePostPurchaseRedirect());
        }
      } else {
        // Path 2: register new user and subscribe in one request
        const registeredUser = await fetchWithoutAuth(signUpURL, 'POST', {
          user: { ...currentUser.user, platform_plan: planName, purchase_date: dateToday, ...utm },
          subscription: { plan_id: planId, token: result.token.id, coupon_id: couponId },
        });
        LocalStorage.set('auth_token', registeredUser.auth_token);
        userStore.setAuthToken(registeredUser.auth_token);
        if (onPurchaseDone) { onPurchaseDone({ authToken: registeredUser.auth_token }); return; }
        navigate('/graphics');
      }
    } catch (error) {
      setError(error?.message?.email ? error.message.email[0] : error?.message);
      setProcessing(false);
    }
  };

  // Coupon validation: fires on blur or when input length >= 3
  const handleInputCoupon = async (event) => {
    const value = event.target.value;
    if (event.type === 'blur' || value.length >= 3 || value.length === 0) {
      if (value.trim().length === 0) {
        setCoupounData({ code: '', precentOff: 100 });
        setCouponId(null);
        return;
      }
      try {
        const couponInfo = await fetchWithoutAuth(`${couponsUrl}?token=${value}`);
        setCoupounData({ code: value, precentOff: couponInfo.percent_off });
        setCouponId(couponInfo.id);
      } catch {
        setCoupounData({ code: '', precentOff: 100 });
        setCouponError('This coupon code is invalid. Please try again.');
        setLastInvalidCoupon(value);
      }
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <CardElement options={{ style: cardStyle }} onChange={(e) => {
        setError(e.error?.message);
        setCardComplete(e.complete);
      }} />
      {!isHideDiscountField && (
        <input placeholder="Enter your discount code"
          onChange={handleInputCoupon} onBlur={handleInputCoupon} />
      )}
      <button type="submit"
        disabled={processing || !stripe || !cardComplete || (couponInput && !couponId) || couponError}>
        {processing ? 'Processing...' : 'Purchase by card'}
      </button>
    </form>
  );
});
```

## How It Works

1. **`isRegisteredUser` flag** — the outer component detects whether `userStore.userInfo.email` is present and passes `isRegisteredUser` to the form. The form uses this flag to branch between upgrading an existing subscription (`fetchWithAuth`) and creating a new user + subscription atomically (`fetchWithoutAuth`).
2. **Proration prefetch** — for registered users, the component fetches `/subscriptions/edit?plan_id=...` before the user clicks anything to show the prorated price immediately. The `with_coupon` flag from the server hides the coupon field if the user already has a coupon applied.
3. **Theme-aware CardElement** — `getComputedStyle` reads the `--surface` CSS variable at render time so the CardElement's placeholder colour matches the current theme (light = `#fff`, dark otherwise).
4. **Coupon debounce** — validation fires on `blur` OR when the input length reaches 3 characters, avoiding a request per keystroke while also not making the user wait for `blur` on short codes.
5. **Abandoned-cart save** — `beforeunload` listener fires the appropriate API call (PUT for registered users, POST for new users) to record `plan_interest` and `abandoned_cart_date` before the user navigates away mid-purchase.

## Usage

```javascript
// Mount SubscriptionsContent on the /subscriptions route.
// It expects plan data pre-stored in localStorage under 'subscriptionsPlanData':
LocalStorage.set('subscriptionsPlanData', JSON.stringify({
  plan_id: 'plan_abc',
  plan_name: 'Premier',
  plan_type: 'Annual',
  plan_price: 14900,   // cents
}));

// For new users, also pre-populate userStore.registrationFormData:
userStore.setRegistrationFormData({ user: { email, ... } });

// For existing users, userStore.userInfo must be populated (user is logged in).
```

## Related

- Technology: [[stripe]]
- Technology: [[react]]
- Technology: [[mobx]]
- Feature: [[subscription-purchase]]
- Feature: [[payment-form-ui]]
- Project: [[ac-module]]
