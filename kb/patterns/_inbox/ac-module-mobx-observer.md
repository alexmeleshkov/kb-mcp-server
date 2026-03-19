# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## MobX observer() at Page/Form Level with Imported Store Singletons

**Category**: State Management
**Location**: `src/App.jsx`, `src/pages/SignUpFlowsPage/index.jsx`, `src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx`, `src/global_components/PlanDescription/PlanDescription.jsx`
**Description**: State is kept in singleton MobX stores (`userStore`, `modalStore`) imported from `libModule` (a federated remote). Components that need reactive store access are wrapped with `observer()` from `mobx-react-lite`. This pattern is applied selectively: only pages and forms that render store-derived values are wrapped; pure presentational leaf components are plain functions. No React context or prop-drilling of store references is used. The root `App` is `observer` so that route rendering reacts to `userStore.userInfo` changes.

```javascript
// src/App.jsx — root observer
import { observer } from 'mobx-react-lite';
import { userStore } from 'libModule/userStore';

const App = observer(() => {
  const userToken = LocalStorage.get('auth_token');
  let currentUser = userStore.userInfo;   // reactive: re-renders when userInfo changes
  const routing = useRoutes(routes(userToken, currentUser, meta));
  // ...
  return <ToastProvider>{routing}</ToastProvider>;
});

// src/global_components/PlanDescription/PlanDescription.jsx — leaf observer
export const PlanDescription = observer(({ id, price, name, plan_type, ... }) => {
  const registeredUser = userStore.userInfo;        // reactive access
  const isUpgradePage  = !!registeredUser.email;
  // renders different CTA button depending on auth state
});

// src/pages/SubscriptionsPage/components/SubscriptionsForm/SubscriptionsForm.jsx
export const SubscriptionsForm = observer(({ planData, isRegisteredUser, ... }) => {
  const [currentUser, setUserData] = useState(userStore.registrationFormData);
  // ...
});
```

**Reuse potential**: Standard MobX pattern for micro-frontend React apps that share stores via module federation. Because stores are singletons imported from a shared remote, all federated modules stay in sync without an event bus. Apply `observer()` only at components that read store values to minimise re-renders.

---
