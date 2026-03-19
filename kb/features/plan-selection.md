# Plan Selection

**uses**: [[react]], [[mobx]], [[react-router-dom]], [[aws-cloudfront]]

---

## Overview

Public and authenticated plan selection pages showing tiered pricing. Plans fetched from the backend API; plan feature bullets loaded from a CloudFront-hosted JSON. Supports two modes: public (unauthenticated, shows "Get {plan}" CTAs) and upgrade (authenticated, shows upgrade CTAs with downgrade-blocking logic).

**Key characteristics**:
- `usePlansDetails({ upgrade })` fetches both plan list and feature JSON in parallel
- Plan features JSON URL: `https://dzfa1uifb0sb6.cloudfront.net/plans_features_no_elite.json` (hardcoded CloudFront URL)
- Plans API: `GET /api/v*/plans?releaseVersionsApi={version}`
- Upgrade mode: filters out `free` plan from display
- Tab system: "Gipper" tab shows API plans, "Touch" tab shows `DisplayPlan` (static/alternate content)
- Plan selection stores data in `LocalStorage('subscriptionsPlanData')` before navigating to `/subscriptions`
- Elite plan always shows "Contact sales" button linking to `https://www.gipper.com/contactus`
- CTA button routing: new users go to `/sign_up`, users with registration data go to `/subscriptions`

---

## File Structure

```
src/
  pages/
    PlansPage/
      index.jsx                            # Page shell (public plans page)
      components/PlansPageContent/
        PlansPageContent.jsx               # Observer: header + ListOfPlans + abandoned-cart guard
    UpgradePage/
      index.jsx                            # Page shell (authenticated upgrade page)
      components/UpgradePageContent/
        UpgradePageContent.jsx             # Shows ListOfPlans in upgrade mode
  global_components/
    ListOfPlans/
      ListOfPlans.jsx                      # Tab container + plan card list
      ListOfPlans.scss
    PlanDescription/
      PlanDescription.jsx                  # Observer: single plan card with CTA logic
      DisplayPlan.jsx                      # Static "Touch" plan content
    HeaderPlansPage/
      HeaderPlansPage.jsx                  # Plans page header/title
  Hooks/
    usePlansDetails.jsx                    # Fetches plan list + features JSON
```

---

## Implementation Patterns

### 1. usePlansDetails (`Hooks/usePlansDetails.jsx`)

**Purpose**: Parallel data fetching for plans and features.

**Requests**:
1. `GET https://dzfa1uifb0sb6.cloudfront.net/plans_features_no_elite.json` — feature bullet list (CloudFront)
2. `GET https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/plans?releaseVersionsApi={version}` — plan list

**Upgrade mode**: Filters result to `plan_type !== 'free'`, sets `.current_plan` on the array (not standard — attached as array property).

**Returns**: `[plans, features]` — plans is array of plan objects, features is array from JSON.

### 2. PlanDescription (`PlanDescription.jsx`)

**Purpose**: Single plan card. MobX observer reads `userStore.userInfo.email` to detect authenticated state.

**CTA logic (public layout)**:
- `plan_type === 'elite'`: "Contact sales" → opens `https://www.gipper.com/contactus`
- Other plans (paid): stores `{ plan_id, plan_name, plan_type, plan_price }` in `LocalStorage('subscriptionsPlanData')` then navigates
  - Has registration data: → `/subscriptions`
  - No registration data: → `/sign_up`
- Free plan: removes `subscriptionsPlanData` from localStorage → `/sign_up`

**CTA logic (upgrade page)**:
- Current plan (and not on trial): shows nothing (returns `null`)
- Downgrade to lower tier (Premier→basic/pro, Pro→basic): "Contact sales"
- Legacy plans (`'Legacy School Basic'`, `'Legacy Basic Bundle'`): "Contact sales"
- Elite: "Contact sales"
- Otherwise: "Get {plan}" → stores plan data → navigate `/subscriptions`

**Price display**: `${(price / 100).toLocaleString('en-US')}` — prices from API are in cents.

**Plan description parsing**: `description.split(' | ')` — first part is plan description text, second part (if present) is user count limit.

**Plan feature bullet HTML**: `dangerouslySetInnerHTML={{ __html: param.body }}` — feature text may contain HTML links.

### 3. PlansPageContent (`PlansPageContent.jsx`)

**Abandoned-cart guard**: On `beforeunload`, if `userStore.registrationFormData !== null`, fires `POST /api/v*/users/sign_up` with registration data + `abandoned_cart_date` and `utm`. Then redirects to `REACT_APP_LINK_PLATFORM_PPROJECT`.

---

## Dependencies

**Configuration**:
- `VITE_API_SERVER`, `VITE_API_VERSION` — backend API
- `REACT_APP_LINK_PLATFORM_PPROJECT` — redirect target after abandoned cart

**libModule remotes**:
- `userStore` — user info, registration form data
- `LocalStorage` — plan data, release version

---

## Integration Points

**Entry into purchase**: `PlanDescription` CTA sets `LocalStorage('subscriptionsPlanData')` and navigates. `SubscriptionsContent` reads this on load — if missing, redirects back to `/plans`.

**Upgrade page**: `UpgradePage` passes `upgrade: true` to `ListOfPlans`, which passes it to `usePlansDetails` to filter plans.

---

## ac-module Implementation

`PlansPage` and `UpgradePage` are both exposed as Module Federation remotes. The `ListOfPlans` and `PlanDescription` components are in `global_components` and reused across both pages. The `releaseVersionsApi` query parameter appended to plans API requests ensures clients get updated plan pricing after a release.

---

## Related

**Features**: [[subscription-purchase]], [[user-registration]]
**UI Features**: [[plans-page-ui]]
**Technologies**: [[react]], [[mobx]], [[react-router-dom]], [[aws-cloudfront]]
**Projects**: [[ac-module]]
