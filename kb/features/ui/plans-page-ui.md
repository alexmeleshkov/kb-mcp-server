# Plans Page UI

**Category**: Interface
**Related Projects**: [[ac-module]]
**uses**: [[react]], [[mobx]]
**Backend Features**: [[plan-selection]]

---

## Overview

Tabbed plan listing showing pricing cards for "Gipper" and "Touch" product lines. Each card displays plan type, price, feature bullet list, and a CTA button. The same component is used for both the public plans page and the authenticated upgrade page — CTA button logic differs based on authentication state.

**Key characteristics**:
- Tab system: "Gipper" tab (API-driven cards) and "Touch" tab (`DisplayPlan` static content)
- Plan cards are MobX `observer` — react to `userStore.userInfo` for auth-aware CTA rendering
- "Current plan" badge shown on the user's active plan (outlined stripe + "Your plan" or "Your Trial" label)
- Feature bullets rendered via `dangerouslySetInnerHTML` (allow HTML in plan_details text)
- Plan prices stored in cents (API) → displayed as `$(price/100).toLocaleString('en-US')`
- Elite plan always shows "Contact sales" instead of a purchase button

---

## Layout Structure

### Visual Arrangement

```
┌─────────────────────────────────────────┐
│  [Header: GipperLogo centered]          │
├─────────────────────────────────────────┤
│  [HeaderPlansPage] (title section)      │
├─────────────────────────────────────────┤
│  [TabsContainer: center-aligned]        │
│     [ Gipper ]  [ Touch ]               │
├─────────────────────────────────────────┤
│  Plans grid (Gipper tab active):        │
│  ┌──────────┐ ┌──────────┐ ┌────────┐  │
│  │  Basic   │ │   Pro    │ │Premier │  │
│  │  plan    │ │  plan    │ │  plan  │  │
│  └──────────┘ └──────────┘ └────────┘  │
└─────────────────────────────────────────┘
```

**Components**:
- **HeaderPlansPage**: Full-width section above tabs with pricing page headline
- **TabsContainer**: `position="center"`, `page="signUpPage"` — controls tab styling
- **ListOfPlans**: Container for tabs + plan grid
- **PlanDescription**: Individual plan card (one per plan from API)
- **DisplayPlan**: Static content for Touch tab

---

## Visual Elements

### PlanDescription Card

**Structure** (top to bottom):
- User count badge (if `description` contains ` | ` separator — second part is user count)
- Plan type heading (h3) — capitalized `plan_type`
- Plan description text (first part before ` | `)
- Price: `${(price / 100).toLocaleString('en-US')}` + `/{period}` — elite shows `+` suffix
- CTA button (250px wide)
- Features section: subtitle (`prev_features_detail` or "Features you'll love:") + bullet list
- "Your plan" / "Your Trial" stripe badge (conditional)

**CTA Button variants**:
- Public, non-elite, paid: "Get {PlanType}" (filled) → stores plan data → navigate
- Public, free: "Get Free" → navigate to `/sign_up`
- Public, elite: "Contact sales" (outlined) → `window.open('https://www.gipper.com/contactus')`
- Upgrade, current plan (not on trial): no button rendered
- Upgrade, downgrade attempt (Premier→basic/pro, Pro→basic): "Contact sales"
- Upgrade, legacy plans or elite: "Contact sales"
- Upgrade, eligible: "Get {PlanType}" → stores plan data → `/subscriptions`

**Current plan visual**: `current_plan` CSS class on card wrapper + stripe element with "Your plan" or "Your Trial" text.

### Interactive Elements

**Tab switching**: `currentTab` state toggles between Gipper plans grid and DisplayPlan.

**Plan selection**: Clicking "Get {Plan}" stores `{ plan_id, plan_name, plan_type, plan_price }` as JSON in `LocalStorage('subscriptionsPlanData')`.

---

## Responsive Behavior

Plans grid uses CSS (not documented in source) to arrange cards. No explicit responsive breakpoints found in the JSX — handled by SCSS in `ListOfPlans.scss`.

---

## User Flows

### Public User Selects Plan

1. Lands on `/plans`
2. Sees tabs: Gipper (selected) / Touch
3. Three plan cards: Basic, Pro, Premier (Elite)
4. Clicks "Get Pro" → stores plan data in localStorage → navigates
   - Has `registrationFormData.user.email`: → `/subscriptions`
   - No registration data: → `/sign_up`

### Authenticated Upgrade

1. User on `/upgrade`
2. Same card grid but current plan has "Your plan" badge
3. Eligible upgrade CTAs enabled, downgrade/same shows "Contact sales"
4. Click "Get Premier" → stores plan data → `/subscriptions`

---

## Integration Points

**Backend Features Used**:
- [[plan-selection]] — `usePlansDetails` hook, plan data from API + CloudFront JSON, plan selection + localStorage

**Technologies**:
- [[mobx]] — `observer` on `PlanDescription` reads `userStore.userInfo`

**Data Flow**:
- Input: `plans` array from `usePlansDetails`, `workspacePlans` from parent
- Display: one `PlanDescription` card per plan
- Output: localStorage set → navigation to `/sign_up` or `/subscriptions`

---

## Component Hierarchy

```
PlansPage / UpgradePage
└── [Page shell + Header]
    ├── HeaderPlansPage
    └── ListOfPlans
        ├── TabsContainer
        │   ├── TabItem "Gipper"
        │   └── TabItem "Touch"
        └── plans.map → PlanDescription (Gipper tab)
            │   ├── user count badge
            │   ├── plan type heading
            │   ├── price
            │   ├── CTA Button
            │   ├── feature bullet list
            │   └── current plan badge
            └── DisplayPlan (Touch tab)
```

---

## Visual Design Patterns

**Color Usage**:
- Current plan badge: CSS `.stripe_wrapper` class
- Feature check icon: `stroke="var(--primary_green)"` (SVG inline)
- Elite price: `+` appended to price

**Typography**:
- Plan type: `inter h3`
- Description: `inter text_xs`
- Price: `inter h3` with `text_lg` for period
- Feature bullets: `inter text_sm`
- User count badge: `inter interactive_xs`

---

## Related

**UI Features**: [[payment-form-ui]], [[public-layout]]
**Backend Features**: [[plan-selection]], [[subscription-purchase]]
**Technologies**: [[react]], [[mobx]]
**Projects**: [[ac-module]]
