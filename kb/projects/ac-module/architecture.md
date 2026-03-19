# Architecture

> **Purpose**: Document WHY behind architectural choices and system design.
> Focus on decisions that inform structural patterns during generation.

## Architecture Pattern

**Pattern**: Modular Monolith (Micro-Frontend Remote)

**Why chosen**:
- The entire accounts domain (login, sign-up, password, subscriptions, onboarding) is shipped as a single deployable unit to minimise cross-service dependencies
- Vite Module Federation makes the bundle a loadable remote so the host shell can lazy-load it without a rebuild
- MobX stores (userStore, modalStore) shared via the module provide reactive global state without prop drilling

**Trade-offs**:
- All account pages share one deployment pipeline — a bug in any page triggers a full release
- Module Federation requires version-aligned shared libraries (React, MobX, React Router) across remotes
- Session-storage is used for cross-screen persistence, coupling some hooks to browser APIs

---

## Project Structure

### Directory Tree

```
ac-module/
├── src/
│   ├── App.jsx                      # Root observer component; checks workspace/can_use_site guards
│   ├── Routs.jsx                    # Route builder; dispatches public/private/restricted routes
│   ├── main.jsx                     # ReactDOM root mount; injects global styles from uiModule
│   ├── global_components/           # Shared layout and UI building blocks
│   │   ├── AuthoriseCustomInput/    # Labelled input with error + addon-right-bottom slot
│   │   ├── Background/              # Page scroll wrapper (solid or image background variant)
│   │   ├── BackgroundImage/         # Background wrapper with bg-image class
│   │   ├── DoubleLogoBlock/         # Workspace logo + Gipper logo side by side
│   │   ├── GipperLogo/              # CloudFront-hosted Gipper logo img tag
│   │   ├── GoBackButton/            # uiModule IconTextButton wrapper for back navigation
│   │   ├── Header/                  # 3-zone flex header (left / center / right slots)
│   │   ├── HeaderPlansPage/         # Plans page heading with HubSpot meeting link
│   │   ├── ListOfPlans/             # Tabbed plan grid (Gipper / Touch tabs)
│   │   ├── MainContent/             # Title + subtitle + children layout block
│   │   ├── pageLayouts/
│   │   │   └── PublicLayout/        # ToastProvider + flex-page wrapper for public pages
│   │   ├── PlanDescription/         # PlanDescription card + DisplayPlan (Touch plan card)
│   │   ├── PublicPageHeader/        # Registration header with workspace/Gipper logos + title
│   │   ├── SignInPrompt/            # "Already have an account?" row with login button
│   │   ├── SubscriptionsContent/    # Full purchase screen: plan summary + Stripe form + PO tab
│   │   └── UserInfoBlock/           # Key-value field pair display
│   ├── Hooks/                       # Custom React hooks
│   │   ├── useCaptcha.jsx           # Google reCAPTCHA with isDummy mode for non-prod
│   │   ├── useCommonUserSignUpForm.jsx  # Email validation + password form state shared by flows
│   │   ├── useDefaultLogoSetup.jsx  # Logo S3 upload, replace, remove with session persistence
│   │   ├── useEternalAuth.jsx       # External OAuth (Fieldhouse) confirm-auth flow
│   │   ├── useExtractColorsSession.jsx # Color extraction with sessionStorage sync
│   │   ├── useExtractedColors.jsx   # Color extraction from image URL via libModule
│   │   ├── useGetInvite.jsx         # Fetch invite data by invite_id with loading/error state
│   │   ├── useOutputWorkspacePlan.jsx  # Derive display plan name from userStore
│   │   ├── usePagination.jsx        # Dot-notation pagination range computation
│   │   ├── usePlansDetails.jsx      # Fetch plans from API + features JSON from CloudFront
│   │   ├── useRemoveBGSession.jsx   # Background-removal API call with sessionStorage result
│   │   ├── useStepper.jsx           # Generic bounded stepper (goNext/goPrev/goTo/reset)
│   │   ├── useStepperSession.jsx    # Session-persistent wrapper around useStepper
│   │   └── useTrackSignUpEvents.jsx # Memoised analytics event sender for sign-up steps
│   ├── pages/
│   │   ├── ForgotPasswordPage/      # Email form to request password reset link
│   │   ├── LoginPage/               # Email+password login; external-auth branch for Fieldhouse
│   │   ├── PlansPage/               # Public pricing page; abandoned-cart on unload
│   │   ├── ResetPasswordPage/       # Token-based new-password form
│   │   ├── SignUpFlowsPage/         # Flow dispatcher + 5 user-type flows + shared screens
│   │   │   ├── components/          # Shared screens (Email, Password, Info) + UI atoms
│   │   │   └── flows/               # Free, Paid, Invited, Stripe, Onboarding wrappers
│   │   ├── SubscriptionsPage/       # Stripe payment page for new + existing users
│   │   ├── SuccessResetPasswordPage/# Post-forgot-password confirmation screen
│   │   └── UpgradePage/             # Authenticated upgrade page (reuses ListOfPlans)
│   └── helpers/                     # Pure utility functions
│       ├── b64ToFile.js             # Convert base64 to File object
│       ├── bulkSaveWSColors.js      # POST colour array to workspace colours API
│       ├── checkIsBGRemovable.js    # Returns true for jpeg/jpg file formats
│       ├── extractUTMParams.js      # Read UTM params from localStorage + HubSpot token
│       ├── fetchWithoutAuth.js      # Unauthenticated fetch wrapper with error normalisation
│       ├── fileHelpers.js           # getFileType, removeExtension utilities
│       ├── getFileFormat.js         # Extract extension from filename
│       ├── getFlowInfo.js           # Derive sign-up flow name + screenIndex from URL
│       ├── getPlanName.js           # Read plan name from localStorage subscriptionsPlanData
│       ├── getRedirectProjectUrl.js # Resolve post-auth redirect URL
│       ├── getUrlParam.js           # URLSearchParams accessor
│       ├── isNeedRedirectAccounts.js # UTM/HubSpot param processing + redirect logic
│       ├── isUserAuthorized.js      # Boolean check for auth_token in localStorage
│       └── trackAnalyticsEvents.js  # Auth-aware analytics dispatcher
├── index.html                       # Single root div; loads main.jsx as ES module
├── dev.js                           # Vite build-watch + preview server for local dev
├── vite.config.js                   # MF remote config, multi-env remotes, Sentry plugin
├── package.json                     # accounts v0.44.0; React 18, MobX 6, Stripe, Vite 5
└── bitbucket-pipelines.yml          # CI: build staging/production, deploy to S3, CF invalidate
```

### Folder Organization

**`src/global_components`** (`src/global_components`):
- **Purpose**: Reusable layout shells and domain UI blocks shared across all pages
- **Key subdirectories**: `pageLayouts/`, `SubscriptionsContent/`, `ListOfPlans/`, `PlanDescription/`
- **File patterns**: `ComponentName.jsx` + `ComponentName.scss` co-located in named folder

**`src/Hooks`** (`src/Hooks`):
- **Purpose**: Custom hooks encapsulating business logic, API calls, and stateful side-effects
- **Organization**: Flat directory, filename starts with `use*`
- **File patterns**: `use*.jsx`

**`src/pages`** (`src/pages`):
- **Purpose**: Top-level page components; each sub-folder is one route
- **Key subdirectories**: `SignUpFlowsPage/flows/` (Free, Paid, Invited, Stripe, Onboarding), `SignUpFlowsPage/components/`
- **File patterns**: `pages/<PageName>/index.jsx` as entry; `components/` for page-local sub-components

**`src/helpers`** (`src/helpers`):
- **Purpose**: Stateless utility functions (no React hooks inside)
- **Organization**: Flat directory, named by responsibility

### File Naming Conventions

- **Component files**: `ComponentName.jsx` — PascalCase, co-located with `ComponentName.scss`
- **Hook files**: `use*.jsx` — camelCase prefixed with `use`
- **Helper files**: `camelCase.js` — lowercase camel, pure functions

**Special files**:
- `vite.config.js`: Module Federation remote definition + multi-env remote URL map
- `src/Routs.jsx`: Route builder that selects route list based on auth state and restricted conditions

---

## System Components

### High-Level Diagram

```
Host Shell (proxyModule)
        |
        |  Module Federation (remoteEntry.js)
        v
  ac-module (accountsModule)
  +----------------------------------------------+
  |  App (observer)                              |
  |    Routs.jsx ─── dispatches 8 exposed pages  |
  |                                              |
  |  Pages ──────────────────────────────────── |
  |    LoginPage          ForgotPasswordPage     |
  |    ResetPasswordPage  SuccessResetPassword   |
  |    PlansPage          SubscriptionsPage      |
  |    UpgradePage        SignUpFlowsPage        |
  |        |                                     |
  |        ├── FreeUserFlowWrapper               |
  |        ├── PaidUserFlowWrapper               |
  |        ├── InvitedUserFlowWrapper            |
  |        ├── StripeFlowWrapper                 |
  |        └── OnboardingFlow                    |
  |                                              |
  |  Shared State (MobX)                        |
  |    userStore  modalStore  (from libModule)   |
  |                                              |
  |  Remote Modules consumed                    |
  |    libModule  (hooks, stores, utilities)     |
  |    uiModule   (Button, Input, Icons, Toast)  |
  |    proxyModule (pagesList routing map)       |
  +----------------------------------------------+
        |
        v
  External Services
    Gipper REST API  ·  Stripe API  ·  AWS S3
    Google reCAPTCHA  ·  HubSpot  ·  Sentry
```

---

### Pages Layer

**Responsibility**: Each sub-folder in `src/pages/` maps to one route; index.jsx is the route entry.

**Key subsystems**:
- `LoginPage`: email+password form; external OAuth branch for Fieldhouse partner sign-in
- `SignUpFlowsPage`: flow dispatcher rendering one of 5 wrappers based on `getFlowInfo()`
- `SubscriptionsPage`: re-exports `SubscriptionsContent` which hosts the full Stripe payment UI
- `PlansPage` / `UpgradePage`: both render `ListOfPlans`; UpgradePage passes current workspace plans

**Technologies**: React, MobX observer, React Router useNavigate

---

### Sign-Up Flow System

**Responsibility**: Handle all sign-up user journeys through a common stepper-driven screen sequence.

**Key layers**:
1. Flow Dispatcher (`SignUpFlowsPage/index.jsx`): calls `getFlowInfo()` → renders one of 5 flow wrappers
2. Flow Wrappers (`flows/<Type>/`): instantiate `useStepper`, build `screens[]` array, render `screens[step]`
3. Common Screens (`components/CommonScreens/`): Email, Password, Info screens reused across flows
4. Onboarding Screens (`flows/Onboarding/Screens/`): Logo, RemoveBG, Colors — post-registration wizard

---

### Global Components

**Responsibility**: Shared layout primitives that all pages compose into their layout.

**Design approach**: Container-presentational split — components accept slot props (children, left/center/right for Header) rather than embedding logic.

**Key entities**:
- `Header`: 3-zone flex header accepting `left`, `center`, `right` React elements
- `Background` / `BackgroundImage`: full-height scroll wrappers with CSS custom property theming
- `SubscriptionsContent`: orchestrates plan summary + Stripe Elements + PO tab + lazy CompletePurchaseModal

---

### Hooks Layer

**Responsibility**: Encapsulate stateful logic and side-effects away from components.

**Design approach**: Each hook has a single responsibility; session-aware variants suffix "Session".

**Key entities**:
- `useStepper`: bounded counter with goNext/goPrev/goTo/reset + onChange callback
- `useStepperSession`: wraps useStepper with sessionStorage persistence for resumable flows
- `useCaptcha`: manages reCAPTCHA ref; `isDummy` flag skips captcha in non-prod builds
- `useDefaultLogoSetup`: full logo lifecycle (upload/replace/remove) with S3 and session persistence
- `useExtractedColors`: async color extraction from image URL via `libModule/extractColors`
- `useBGRemoverSession`: calls background removal API; stores result as base64 in sessionStorage

---

## Communication Patterns

### App ↔ Gipper REST API

**Protocol**: HTTPS REST (JSON)

**Patterns**:
1. Unauthenticated: `fetchWithoutAuth()` for sign-up, forgot-password, coupon lookup
2. Authenticated: `fetchWithAuth()` (from libModule) for subscriptions, workspace updates, tracking
3. Version-pinned URLs: all endpoints include `releaseVersionsApi` query param from localStorage

**Why this approach**:
- `fetchWithoutAuth` normalises 401 handling (redirects to sign_up) so all callers share the same auth recovery path
- Version pinning prevents cache-served stale API responses after a release

---

### SignUpFlowsPage ↔ Flow Wrappers

**Protocol**: React props + useStepper state

**Patterns**:
- `getFlowInfo()` reads URL pathname to determine flow name and initial screen index
- `screens[stepper.step]` array pattern: each flow builds an ordered array of JSX screens and renders the current index
- `onSignUpDone({ progress })` callback propagates from flow to App, which writes onboardingMeta to sessionStorage and navigates to /onboarding

---

### SubscriptionsContent ↔ Stripe

**Protocol**: Stripe.js (stripe.createToken)

**Patterns**:
- `loadStripe(key)` called once at module level; result passed to `<Elements>` provider
- `CardElement` from `@stripe/react-stripe-js` renders secure iframe; `stripe.createToken()` returns a one-time payment token
- Coupon codes validated against API before token creation; proration fetched for upgrade path

---

## Data Architecture

### LocalStorage Keys

```
auth_token               string  JWT bearer token
subscriptionsPlanData    JSON    { plan_id, plan_name, plan_type, plan_price }
redirect_page            string  URL to navigate to after login
custom_redirect          string  URL with optional query params for post-auth deep-link
releaseVersionsApi       string  Version string for API cache-busting
_utm_params              JSON    UTM attribution params
hubspotutk               string  HubSpot tracking cookie value
isStripeUser             boolean Marks user mid-Stripe sign-up flow
```

### SessionStorage Keys

```
onboardingMeta           JSON    { progress: { min, max, step } }
onboardingProgress       number  Step counter for onboarding progress bar
onboardingStep           number  Screen index within OnboardingFlow
uploadedLogo             JSON    Uploaded logo metadata { s3Key, name, fileType, ... }
extractedColors          array   List of { hex } color objects from logo
BGRemoverImgB64          string  Base64 background-removed logo image
BGRemoverFileName        string  Original file name for removed-BG logo
BGRemoverError           any     Error from BG removal API if any
colorContainers          object  5 named containers { container1..5: { hex, isEmpty, isDuplicate } }
isLogoSetupSkipped       boolean Whether user skipped logo upload step
allColorsRemoved         boolean Whether all extracted colors were manually cleared
```

---

### Data Flow: Free User Sign-Up

1. `getFlowInfo()` returns `{ name: 'free' }` → renders `FreeUserFlowWrapper`
2. Step 0 — Email screen: captcha token + email → POST `/users/onboarding`; on success `stepper.goNext()`
3. Step 1 — Password screen: password stored in `useCommonUserSignUpForm` state; `stepper.goNext()`
4. Step 2 — Info subflow: user completes name/org/role/awareness fields; on submit → POST `/users/sign_up`
5. On success: `userStore.setAuthToken(token)` + `LocalStorage.set('auth_token', ...)` + navigate to `/onboarding`
6. Onboarding: Logo → (optional RemoveBG) → Colors → POST `/workspaces/workspace_logos` + POST `/workspaces/colors/bulk_create` → navigate to `/graphics`

---

## API Design

### Endpoint Structure

**Pattern**: `https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/{resource}`

**Common endpoints**:
```
POST   /users/onboarding          Email validation + captcha check (pre-registration)
POST   /users/sign_up             Full user registration
POST   /users/sign_in             Login; returns auth_token
POST   /users/password            Forgot password — sends reset email
PUT    /users/password            Reset password using token
PUT    /users                     Update user profile / record plan interest
POST   /subscriptions             Create subscription (Stripe token + plan)
POST   /subscriptions/edit        Fetch proration for plan upgrade
POST   /workspaces/workspace_logos Upload logo metadata after S3 upload
POST   /workspaces/colors/bulk_create  Save workspace brand colours
GET    /plans                     Fetch available plans list
GET    /coupons?token=            Validate coupon code
POST   /tracking_events           Analytics event ingestion
GET    /invites/{id}              Fetch workspace invite data
GET    /release_versions          Current release version string
```

---

## Design Decisions

### Decision 1: Module Federation Remote Architecture

**Context**: The accounts module needed to be independently deployable and loadable by the host shell without redeploying the entire frontend.

**Options considered**:
1. Single monolithic SPA
2. iframe-based isolation
3. Vite Module Federation remote

**Choice**: Vite Module Federation remote (option 3)

**Rationale**:
- Enables independent versioning and deployment of the accounts module
- Shared React/MobX/React Router prevents duplicate library instances
- Multi-environment remote URL map in `vite.config.js` lets each build stage point at the correct remote entry

**Implications**:
- All shared libraries must be version-aligned across remotes or hydration errors occur
- Adding a new exposed page requires a new module in `vite.config.js` + a new local mapping in `Routs.jsx`

---

### Decision 2: Flow Dispatcher + screens-array Pattern

**Context**: Five distinct sign-up journeys share most screen components but differ in sequence and API calls.

**Options considered**:
1. Separate routes/pages per flow
2. Single component with nested conditionals
3. Flow dispatcher with per-flow wrapper + screens array

**Choice**: Flow dispatcher with per-flow wrapper + screens array (option 3)

**Rationale**:
- `screens[stepper.step]` keeps the entire screen sequence visible at the top of each flow wrapper
- Common screens (Email, Password, Info) are composed into each flow without duplication
- `getFlowInfo()` keeps routing logic in one place and is easy to extend with a new flow type

**Implications**:
- Adding a screen requires inserting one element into the `screens[]` array and incrementing the `useStepper` max
- All screens must be self-contained — they receive stepper/form state via props, not context

---

### Decision 3: useStepper + Session-Persistent Variant

**Context**: Multi-screen flows need to survive page refresh (especially post-login redirects in the onboarding flow).

**Options considered**:
1. URL-based step routing (one route per screen)
2. Plain useState counter
3. Custom useStepper + useStepperSession hooks with sessionStorage

**Choice**: useStepper + useStepperSession (option 3)

**Rationale**:
- sessionStorage survives page refresh but is cleared when the tab closes, preventing stale state
- The hook API mirrors a cursor (goNext/goPrev/goTo) making flow logic readable
- Onboarding must resume at the correct screen after a login redirect — sessionStorage handles this cleanly

**Implications**:
- Screen index must be interpretable without full app state — screens are mostly stateless and receive all data via props
- `clear()` on useStepperSession must be called when the flow completes to avoid re-entry bugs

---

### Decision 4: MobX for Global Account State

**Context**: userStore, modalStore, and registration form data need to be readable across deeply nested components without prop drilling.

**Options considered**:
1. React Context + useReducer
2. Zustand
3. MobX (shared via libModule)

**Choice**: MobX via libModule (option 3)

**Rationale**:
- The host shell already uses MobX via libModule; sharing the same store instance avoids sync issues
- `observer()` wrapping provides fine-grained re-renders without manual subscription management
- Stores are defined in libModule and imported as remotes, keeping them authoritative across all micro-frontends

**Implications**:
- Store mutation happens both locally and in the host — care needed not to accidentally reset shared state
- MobX version must be pinned in `vite.config.js` shared list to avoid multiple instances

---

## Quality Attributes

### Modularity
**Rating**: high
**Evidence**: Flow logic is split into 5 independent flow wrappers; 13+ custom hooks each with a single responsibility; helpers are pure functions; global components are slot-based with no internal business logic

### Testability
**Rating**: medium
**Evidence**: Hooks and helpers are individually importable; however, many hooks depend on `libModule` remotes (AWSManager, fetcher, userStore) which require mocking; no test files present in this repository

### Performance
**Rating**: medium
**Expected**: Module Federation lazy-loads the entire accounts bundle on first navigation; CompletePurchaseModal is lazy-loaded within the bundle; Stripe.js loads asynchronously
**Bottleneck**: sessionStorage read/write on every stepper step; no memoisation of plan list API calls

### Security
**Rating**: medium
**Measures**: JWT auth token stored in localStorage (accessible to JS — XSS risk); Stripe CardElement isolates card data in a cross-origin iframe; reCAPTCHA on email sign-up screen; unauthenticated routes use separate `fetchWithoutAuth` helper

### Scalability
**Rating**: medium
**Current capacity**: Single-page bundle deployable to S3/CloudFront globally; stateless frontend scales horizontally
**Bottleneck**: All state lives in MobX stores and localStorage/sessionStorage — no server-side session; Stripe token creation is synchronous on the client
