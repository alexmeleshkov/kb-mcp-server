# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## External OAuth Integration Hook (useExternalAuth)

**Category**: Architecture
**Location**: `src/Hooks/useEternalAuth.jsx`
**Description**: `useExternalAuth` handles the OAuth flow for third-party identity providers (currently Fieldhouse). It detects whether the current session is an OAuth callback by checking `checkIsFieldhouseAuth()`, which likely inspects the URL or a stored flag. When the user is already logged in and an external auth session is detected, it immediately POSTs to the backend `confirm_auth` endpoint and redirects to the returned link. When the user is not logged in, `doExternalAuth` collects credentials, posts to `confirm_authentication`, and redirects with the returned link.

The hook returns `{ doExternalAuth, isExternalAuthForLoggedUser, isExternalAuth }` which drive conditional rendering in the login form (e.g., hiding the "remember me" checkbox and "create account" link for OAuth users, showing "Redirecting..." on the submit button when already logged in).

```javascript
// src/Hooks/useEternalAuth.jsx
export const useExternalAuth = ({ onError, isUserLogged }) => {
  const isExternalAuth           = checkIsFieldhouseAuth();
  const isExternalAuthForLoggedUser = isExternalAuth && isUserLogged;

  // Auto-redirect already-logged-in OAuth users
  useEffect(() => {
    if (!isExternalAuthForLoggedUser) return;
    const { state } = collectQueryParams();
    fetchWithAuth(`https://${getENV.VITE_API_SERVER}/oauth/confirm_auth`, 'POST', { state })
      .then(({ link }) => (window.location.href = link))
      .catch(({ message }) => onError(message));
  }, [isExternalAuthForLoggedUser]);

  // Manual sign-in for unauthenticated OAuth users
  const doExternalAuth = async ({ password, email, onBeforeRedirect }) => {
    const queryParams = collectQueryParams();
    const data = await fetcher(
      `https://${getENV.VITE_API_SERVER}/oauth/confirm_authentication`,
      'POST', { body: { email, password, state: queryParams.state } }
    );
    if ('error' in data) throw new Error(data.error);
    onBeforeRedirect && onBeforeRedirect(data);
    window.location.href = data.link;
  };

  return { doExternalAuth, isExternalAuthForLoggedUser, isExternalAuth };
};

// LoginPageForm.jsx — consuming the hook
const { isExternalAuth, isExternalAuthForLoggedUser, doExternalAuth } = useExternalAuth({ onError: setError, isUserLogged });

const handleSubmit = (event) => {
  event.preventDefault();
  if (isExternalAuth) {
    return doExternalAuth({ email: newUser.user.email, password: newUser.user.password });
  }
  // ... normal login fetch
};

// Conditional rendering based on OAuth state
{!isExternalAuth && <Checkbox label="Remember me" />}
{!isExternalAuth && <Link to="/sign_up"><Button text="Create an account" /></Link>}
```

**Reuse potential**: Any application that needs to support OAuth-based third-party logins on top of existing email/password login without replacing the login page. The hook cleanly separates the OAuth path from the normal path without adding branching to the form's render tree.

---
