# MobX

**Category**: State Management Library
**Website**: https://mobx.js.org
**Documentation**: https://mobx.js.org/README.html

---

## Overview

MobX is a reactive state management library used with React. State declared as observables automatically propagates changes to any observer components or computed values that depend on them.

---

## ac-module Implementation

**Role**: Global reactive state for user session, registration form data, modal state, and onboarding metadata — shared across pages via `libModule/userStore` and `libModule/modalStore` imported from the `libModule` Module Federation remote.

**Stores consumed** (from `libModule` remote, not local):
- `userStore` — holds `userInfo`, `registrationFormData`, `onboardingMeta`, `auth_token`; mutated via `setRegistrationFormData`, `setOnboardingMeta`, `setAuthToken`
- `modalStore` — holds `modalProps`; mutated via `updateModalProps`

**Observer wrapping pattern**: Page and form components that read from stores are wrapped with `observer()` from `mobx-react-lite`. Plain utility components that don't read store state are not wrapped.

**Files using MobX**:
- `src/App.jsx` — root `observer()` wrapper; reads `userStore.userInfo`, `userStore.onboardingMeta`
- `src/global_components/SubscriptionsContent/SubscriptionsContent.jsx` — `observer()`; reads `userStore.userInfo`, `modalStore.modalProps`; calls `userStore.setRegistrationFormData`
- `src/pages/SignUpFlowsPage/index.jsx` — `observer()`; reads `userStore.userInfo`; calls `userStore.setOnboardingMeta`
- `src/pages/SignUpFlowsPage/flows/Paid/PaidUserSubflow.jsx` — `observer()`; calls `userStore.setRegistrationFormData` on info screen submit
- `src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx` — `observer()`; reads `userStore.registrationFormData`, calls `userStore.setRegistrationFormData(null)` and `userStore.setAuthToken` on purchase completion
- `src/pages/UpgradePage/components/UpgradePageContent/UpgradePageContent.jsx` — `observer()`; reads user plan state

**Registration flow data pattern**: `userStore.registrationFormData` accumulates partial user data across multi-screen sign-up flows. Each screen merges its collected data into the existing object via spread: `{ ...userStore.registrationFormData.user, ...newFields }`. The completed object is sent as the `POST /users/sign_up` body by `SubscriptionsForm`.

**MobX version**: `mobx` and `react-dom` are declared as `shared` in `vite.config.js` federation config — the host shell and this remote share the same MobX instance to avoid duplicate store instances.

**Integration Points**:
- Co-located with [[vite-plugin-federation]]: `mobx` is in the `shared` array so all federation remotes use one store singleton
- `userStore` connects to [[stripe]] purchase flow: `SubscriptionsForm` reads `registrationFormData` to build the sign-up+payment body
- `modalStore` drives `CompletePurchaseModal` display in [[subscription-purchase]]

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[subscription-purchase]], [[user-registration]], [[onboarding-flow]], [[plan-selection]]
**Technologies often used with**: [[react]], [[vite-plugin-federation]], [[stripe]]
