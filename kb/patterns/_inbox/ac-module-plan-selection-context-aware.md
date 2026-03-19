# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Context-Aware Plan Selection (Public vs Upgrade, LocalStorage Plan Handoff)

**Category**: Architecture
**Location**: `src/global_components/PlanDescription/PlanDescription.jsx`, `src/global_components/ListOfPlans/ListOfPlans.jsx`, `src/Hooks/usePlansDetails.jsx`
**Description**: The same `PlanDescription` and `ListOfPlans` components are used on both the public plans page and the authenticated upgrade page. They adapt their behaviour through two mechanisms:

1. `isUpgradePage` is derived from `userStore.userInfo.email` being truthy — no prop is passed from the parent. This means the same component tree renders either "Get Pro" (public) or "Upgrade to Pro / Contact sales / Current plan" buttons automatically based on login state.

2. Plan selection is communicated to the checkout flow by writing a `subscriptionsPlanData` JSON blob to `localStorage`, not through React state or URL params. The checkout page reads this on mount and redirects to `/plans` if it's absent.

The `usePlansDetails` hook fetches plan data from two sources in parallel: the API (pricing) and a CloudFront-hosted JSON file (plan features), returning both as a `[plans, features]` tuple.

```javascript
// PlanDescription.jsx — context-aware without explicit prop
const registeredUser = userStore.userInfo;
const isUpgradePage  = !!registeredUser.email;  // derived from store

const handlePlanSelect = () => {
  if (plan_type !== 'free') {
    LocalStorage.set('subscriptionsPlanData', JSON.stringify({
      plan_id: id, plan_name: name, plan_type: plan_type, plan_price: price,
    }));
  } else {
    LocalStorage.remove('subscriptionsPlanData');
  }
  // navigate to checkout or sign_up based on registration state
  userStore.registrationFormData?.user?.email ? navigate('/subscriptions') : navigate('/sign_up');
};

// usePlansDetails.jsx — parallel fetch from API + CDN
export const usePlansDetails = ({ upgrade }) => {
  const [plans,    setPlans]    = useState(null);
  const [features, setFeatures] = useState([]);

  useEffect(() => {
    // plan features from CDN (static, cacheable)
    fetch('https://dzfa1uifb0sb6.cloudfront.net/plans_features_no_elite.json')
      .then(res => res.json()).then(result => setFeatures([...result]));

    // pricing from API (versioned by releaseVersionsApi)
    fetch(`${apiURL}`, { method: 'GET', headers: { Accept: 'application/json' } })
      .then(res => res.json())
      .then(result => {
        let allPlans = [...result];
        if (upgrade) allPlans.current_plan = allPlans.filter(el => el.plan_type !== 'free');
        setPlans(allPlans);
      });
  }, []);

  return [plans, features];
};
```

**Reuse potential**: SaaS pricing pages shared between marketing (unauthenticated) and in-app upgrade flows. The localStorage handoff pattern for plan selection avoids URL parameter encoding and survives navigation between routes.

---
