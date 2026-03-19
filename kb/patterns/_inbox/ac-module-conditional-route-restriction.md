# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Conditional Route Restriction Based on User State

**Category**: Architecture
**Location**: `src/Routs.jsx`, `src/App.jsx`
**Description**: Routes are not declared as a static configuration. Instead, `routes(userToken, user, meta)` is a function called on every render. It checks three conditions in priority order: onboarding pending → stripe user needing profile completion → external auth (Fieldhouse). If any condition is matched, only the restricted route set is returned, preventing access to all other routes. If no condition matches, the full public or private route set is returned based on token presence.

The page components themselves are kept in a local `localPages` map. For routes that exist in both this module and the remote `pagesList` from `proxyModule`, the local version takes precedence via `localPages[key] || routObject.element`. All page components are wrapped in `React.Suspense` to handle module-federation lazy loading.

```javascript
// src/Routs.jsx

const localPages = {
  ForgotPasswordPage, LoginPage, PlansPage, SignUpFlowsPage,
  ResetPasswordPage, SuccessResetPasswordPage,
  SignUpStripeUserPage: SignUpFlowsPage,   // alias
  SignUpInvitedUserPage: SignUpFlowsPage,  // alias
  SubscriptionsPage, UpgradePage,
};

// Priority: restricted routes override all others
const getRestrictedRoutes = (meta, user) => {
  if (meta.onboarding) {
    return [
      { path: '/onboarding', element: <localPages.SignUpFlowsPage /> },
      { path: '*',           element: <Navigate to="/onboarding" /> },
    ];
  }
  if (user.need_update_organization_type && LocalStorage.get('isStripeUser')) {
    return [
      { path: '/sign_up_stripe_user', element: <localPages.SignUpFlowsPage /> },
      { path: '*',                    element: <Navigate to="/sign_up_stripe_user" /> },
    ];
  }
  if (checkIsFieldhouseAuth()) {
    return [{ path: '/login', element: <localPages.LoginPage /> }];
  }
  return null;
};

export const routes = (userToken, user, meta) => {
  const restrictedRoutes = getRestrictedRoutes(meta, user);
  if (restrictedRoutes) return restrictedRoutes;
  return [...getDefaultRouts(userToken), ...getRoutes(userToken)];
};

// Remote routes merged with local overrides
const getRoutes = (userToken) => {
  const destination = userToken ? 'private' : 'public';
  return Object.keys(pagesList[destination]).map((key) => {
    let Element = localPages[key] || routObject.element;   // local overrides remote
    return {
      path: routObject.path,
      element: (
        <React.Suspense fallback={<div>Loading...</div>}>
          <Element />
        </React.Suspense>
      ),
    };
  });
};
```

**Reuse potential**: Micro-frontends that must enforce flow-specific lockdowns (e.g., force a user through onboarding before accessing the app) without middleware. The function-based route generation pattern also provides a clean seam for inserting route-level guards without React Router's `<PrivateRoute>` wrapper components.

---
