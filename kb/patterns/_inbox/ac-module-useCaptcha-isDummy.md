# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## reCAPTCHA Hook with isDummy Flag for Environment-Aware Disabling

**Category**: Configuration
**Location**: `src/Hooks/useCaptcha.jsx`
**Description**: `useCaptcha` returns an object with `{ render, token, reset, isDummy }`. When `isDummy` is truthy (default: non-production environments, detected via `isProd()` from libModule), the hook returns no-op stubs for `render` and `reset` and `undefined` for `token`. This means all consumer code that checks `captcha.token` or calls `captcha.render()` works unchanged in every environment — no `if (process.env === 'production')` guards scattered across the app.

The `isDummy` flag can also be passed explicitly by callers who need to bypass captcha for specific test cases, making it easy to opt-out without code comments.

```javascript
// src/Hooks/useCaptcha.jsx
export const useCaptcha = ({ onChange, isDummy = !isProd() } = {}) => {
  const [token, setToken] = useState(null);
  const ref = useRef();

  const reset = () => { callUtil('reset'); setToken(null); onChange && onChange(null); };
  const handleChange = (token) => { setToken(token); onChange && onChange(token); };
  const render = () => (
    <div className="capture_container">
      <ReCAPTCHA ref={ref} sitekey={getENV.VITE_CAPTCHA_KEY} onChange={handleChange} hl="en" />
    </div>
  );

  // Dummy mode: return no-ops — nothing to render, token is always valid
  if (isDummy) {
    return { render: () => null, reset: () => {}, token: undefined, isDummy };
  }

  return { render, reset, token, isDummy };
};

// Consumer (Email.jsx) — works identically in prod and dev
const captcha = useCaptcha();
const isSubmitDisabled = (!captcha.token && !captcha.isDummy) || !value.match(emailRegex) || error;
return (
  <form onSubmit={(e) => submit(e, captcha.token, captcha.reset)}>
    {captcha.render()}
    <Button disabled={isSubmitDisabled} />
  </form>
);
```

**Reuse potential**: Any form that uses a third-party widget that should be disabled in development or staging. The isDummy pattern is cleaner than environment checks spread across components and safer than commenting out the captcha widget. It also works well with integration tests: pass `isDummy: true` to the hook from a test harness.

---
