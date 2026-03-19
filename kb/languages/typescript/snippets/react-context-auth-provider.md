# React Auth Context Provider with localStorage JWT Session Restore

**Language**: typescript
**Technology**: react-hooks
**Feature**: authentication
**Source project**: db-chat-nl-master
**Key files**: frontend/src/hooks/useAuth.tsx, frontend/src/services/api.ts

---

## Overview

A React Context + custom hook pattern for managing JWT authentication state. On mount,
the provider silently validates any token already in `localStorage` by calling the
`/auth/me` endpoint; if the token is expired or invalid the response error causes a
silent cleanup (token removed, user set to null). The `isAdmin` boolean is derived from
the user object rather than stored separately. All mutation callbacks are wrapped in
`useCallback` for referential stability.

This pattern is appropriate when you want self-hosted JWT auth (no Auth0/Supabase) with
a clean React context API that hides token storage from all consumers.

## Code

```typescript
// frontend/src/hooks/useAuth.tsx

import {
  createContext, useContext, useState, useEffect,
  useCallback, ReactNode
} from 'react';
import {
  AuthUser,
  login as apiLogin,
  register as apiRegister,
  logout as apiLogout,
  getCurrentUser,
  setAuthToken,
  getAuthToken,
  removeAuthToken,
} from '../services/api';

interface AuthContextType {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  isAdmin: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true); // true until session check completes

  // Restore session on mount — silent token validation
  useEffect(() => {
    const token = getAuthToken();
    if (token) {
      getCurrentUser()
        .then(setUser)
        .catch(() => {
          // Token is expired or invalid — clean up silently
          removeAuthToken();
          setUser(null);
        })
        .finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await apiLogin(email, password);
    setAuthToken(response.access_token);
    setUser(response.user);
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    const response = await apiRegister(email, password);
    setAuthToken(response.access_token);
    setUser(response.user);
  }, []);

  const logout = useCallback(async () => {
    await apiLogout(); // calls removeAuthToken() internally on success or failure
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: !!user,
        isAdmin: !!user?.is_admin,  // derived — never stored separately
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
```

```typescript
// frontend/src/services/api.ts (token helpers)

export function getAuthToken(): string | null {
  return localStorage.getItem('auth_token');
}

export function setAuthToken(token: string): void {
  localStorage.setItem('auth_token', token);
}

export function removeAuthToken(): void {
  localStorage.removeItem('auth_token');
}

export function getAuthHeaders(): Record<string, string> {
  const token = getAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function logout(): Promise<void> {
  try {
    await fetchApi('/auth/logout', {
      method: 'POST',
      headers: getAuthHeaders(),
    });
  } finally {
    // Always remove token, even if the server call fails
    removeAuthToken();
  }
}
```

## How It Works

1. **`isLoading` guard**: The provider starts with `isLoading: true`. Consumers render
   a loading state or skeleton while the token is being validated. Only after
   `.finally(() => setIsLoading(false))` completes does the app render the authenticated
   or login view. This prevents a flash of the login page for logged-in users.

2. **Silent token cleanup**: If `getCurrentUser()` throws (expired JWT, network error,
   server 401), the `.catch()` handler removes the token and sets `user` to `null`.
   There is no error state — the user simply sees the login form as if they had never
   logged in. This avoids a confusing "session expired" error modal on page load.

3. **Derived `isAdmin`**: `isAdmin: !!user?.is_admin` is computed in the context value
   rather than stored as a separate state variable. This means it stays in sync with
   `user` automatically — no risk of `isAdmin` being `true` while `user` is `null`.

4. **`useCallback` stability**: `login`, `register`, and `logout` are wrapped in
   `useCallback` with empty dependency arrays. This makes them referentially stable so
   components that receive them as props do not re-render unnecessarily.

5. **`logout` always cleans up**: The `apiLogout` function uses `try/finally` to call
   `removeAuthToken()` regardless of whether the server responds. Even if the network is
   down, clicking "logout" always clears local state.

6. **Context null guard**: `useAuth()` throws a descriptive error if called outside
   `AuthProvider`. This surfaces misconfigured component trees immediately during
   development.

## Usage

```tsx
// frontend/src/App.tsx — wrapping the app:

import { AuthProvider } from './hooks/useAuth';

export default function App() {
  return (
    <AuthProvider>
      <Router />
    </AuthProvider>
  );
}

// Any child component:
import { useAuth } from '../hooks/useAuth';

function NavBar() {
  const { user, isAuthenticated, isAdmin, logout, isLoading } = useAuth();

  if (isLoading) return <Spinner />;
  if (!isAuthenticated) return <LoginButton />;

  return (
    <nav>
      <span>{user!.email}</span>
      {isAdmin && <Link to="/admin">Admin Panel</Link>}
      <button onClick={logout}>Sign out</button>
    </nav>
  );
}
```

## Related

- Technology: [[react-hooks]]
- Technology: [[jwt]]
- Feature: [[authentication]]
- Project: [[db-chat-nl-master]]
