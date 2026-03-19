# React useCaptcha Hook with isDummy Environment Override

**Language**: javascript
**Technology**: react-google-recaptcha
**Feature**: user-registration
**Source project**: ac-module
**Key files**: src/Hooks/useCaptcha.jsx

---

## Overview

A React hook that wraps `react-google-recaptcha` and exposes a consistent interface regardless of whether reCAPTCHA is active. The key design decision is the `isDummy` flag: when true, the hook returns no-op implementations of every method, effectively disabling CAPTCHA without commenting out code or adding `if (isProd())` guards at every call site.

By default `isDummy` is `true` in all non-production environments (`isProd()` check), so developers and staging testers never see the CAPTCHA widget.

## Code

```javascript
// src/Hooks/useCaptcha.jsx
import { useRef, useState } from 'react';
import ReCAPTCHA from 'react-google-recaptcha';
import { isProd } from 'libModule/isProd';
import { getENV } from 'libModule/getENV';

/**
 * @param {Object} options
 * @param {boolean} options.isDummy - Totally disables reCAPTCHA without commenting code.
 *                                    Defaults to true in all non-production environments.
 * @param {function} options.onChange - Called when the CAPTCHA token changes.
 * @returns {{ render, token, reset, isDummy }}
 */
export const useCaptcha = ({ onChange, isDummy = !isProd() } = {}) => {
  const [token, setToken] = useState(null);
  const ref = useRef();

  // Safe wrapper that guards against uninitialized ref
  const callUtil = (name, params) => {
    if (!ref.current) {
      return console.error(`[useCaptcha] ref is not initialized`);
    }
    if (typeof ref.current[name] !== 'function') {
      return console.error(`[useCaptcha] "${name}" is not a function`);
    }
    return ref.current[name](params);
  };

  const reset = () => {
    callUtil('reset');
    setToken(null);
    onChange && onChange(null);
  };

  const handleChange = (token) => {
    setToken(token);
    onChange && onChange(token);
  };

  const render = () => (
    <div className="capture_container">
      <ReCAPTCHA
        ref={ref}
        sitekey={getENV.VITE_CAPTCHA_KEY}
        theme="light"
        size="normal"
        onChange={handleChange}
        hl="en"
      />
    </div>
  );

  // isDummy: return no-ops so callers need zero conditional logic
  if (isDummy) {
    return {
      render: () => null,   // renders nothing
      reset: () => {},      // no-op
      token: undefined,     // treated as "always valid" by callers checking !token
      isDummy,
    };
  }

  return { render, reset, token, isDummy };
};
```

## How It Works

1. **`isDummy` default** — `!isProd()` evaluates at hook instantiation time, so staging/dev environments skip all CAPTCHA logic automatically without any environment-checking code in the consuming component.
2. **Consistent interface** — both dummy and real paths expose the same `{ render, reset, token, isDummy }` shape. Callers spread or destructure the same keys in both environments.
3. **`token: undefined` in dummy mode** — consuming forms typically gate submission on `!token`, so `undefined` (falsy but not `null`) is intentionally used to signal "CAPTCHA not required" rather than "CAPTCHA not yet completed". The caller must check `isDummy` if it needs to distinguish the two.
4. **Ref safety** — `callUtil` guards against the case where `reset()` is called before the `<ReCAPTCHA>` component has mounted.

## Usage

```javascript
// In the email sign-up screen
import { useCaptcha } from '../../Hooks/useCaptcha';

const EmailScreen = ({ submit }) => {
  const captcha = useCaptcha({
    onChange: (token) => {
      if (token) submit(token);  // auto-submit on token received
    },
  });

  const handleSubmit = (event, captchaToken) => {
    submit(event, captchaToken);
    captcha.reset();  // always safe to call, even in dummy mode
  };

  return (
    <form onSubmit={handleSubmit}>
      {/* renders widget in prod, null in dev/staging */}
      {captcha.render()}
      <button disabled={!captcha.isDummy && !captcha.token}>
        Continue
      </button>
    </form>
  );
};

// Force dummy mode in any environment (e.g., for a specific test scenario)
const captcha = useCaptcha({ isDummy: true });
```

## Related

- Technology: [[react-google-recaptcha]]
- Technology: [[react]]
- Feature: [[user-registration]]
- Project: [[ac-module]]
