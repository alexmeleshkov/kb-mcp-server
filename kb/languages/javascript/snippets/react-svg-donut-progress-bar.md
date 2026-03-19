# Pure SVG Donut Progress Bar with Validation State and Overflow Guard

**Language**: javascript
**Technology**: react
**Feature**: sign-up-flow-ui
**Source project**: ac-module
**Key files**: src/pages/SignUpFlowsPage/components/DonutProgressBar/DonutProgressBar.jsx

---

## Overview

A React component that renders a circular (donut) progress indicator entirely in SVG — no external charting library. It handles three distinct input modes:

1. **Direct percentage** — pass `progress` (0–100).
2. **Calculated from values** — pass `currentValue` / `minValue`; the component computes percentage internally.
3. **Overflow guard** — if `currentValue > maxValue`, the ring is replaced by an error message.

Used in the password screen to show password-length progress, and in the onboarding flow for overall sign-up completion. The stroke width scales proportionally to the `size` prop so the ring always looks balanced at any diameter.

## Code

```javascript
// src/pages/SignUpFlowsPage/components/DonutProgressBar/DonutProgressBar.jsx
import CalculatedProgressText from './CalculatedProgressText/CalculatedProgressText';

const DonutProgressBar = ({
  size,
  progress,                          // direct 0-100 percentage (overrides currentValue/minValue)
  marginRight = '6px',
  colors = {
    main: '#A0A0BB',                 // background ring colour
    fill: '#FF0000',                 // progress fill colour
    full: '#38b234',                 // colour when 100% complete
  },
  validationStatus,                  // 'valid' | 'invalid' — colours the label text
  message,                           // label shown while in progress
  onDoneMessage,                     // label shown when progress === 100
  currentValue,
  minValue,
  maxValue = 72,                     // exceeding this swaps ring for an error string
}) => {
  // Stroke width scales linearly with the base size (14px → 2px stroke)
  const getStrokeWidth = (size) => (2 * size) / 14;
  const strokeWidth = getStrokeWidth(size);
  const radius = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;

  // Resolve actual progress value
  const calculatedProgress =
    progress !== undefined
      ? progress
      : currentValue >= minValue
      ? 100
      : (currentValue / minValue) * 100;

  // strokeDashoffset drives the animated fill arc
  const strokeDashoffset = circumference - (calculatedProgress / 100) * circumference;

  const fillColor = calculatedProgress >= 100 ? colors.full : colors.fill;

  const transitionStyle = {
    transition: 'stroke-dashoffset 0.6s ease-out, stroke 0.6s ease',
  };

  const inputValidationStatus = calculatedProgress === 100 ? 'valid' : validationStatus;

  const calculation =
    currentValue !== undefined && minValue !== undefined
      ? `${currentValue}/${minValue}`
      : '';

  // Overflow guard: replace ring with error text
  if (currentValue > maxValue) {
    return (
      <div className="inter text_xs" style={{ color: 'var(--error_text)' }}>
        Password cannot be longer than {maxValue} characters!
      </div>
    );
  }

  return (
    <>
      <svg
        height={size}
        width={size}
        viewBox={`0 0 ${size} ${size}`}
        style={{ marginRight, overflow: 'visible' }}
      >
        {/* Static background ring */}
        <circle
          stroke={colors.main}
          fill="transparent"
          strokeWidth={strokeWidth}
          r={radius}
          cx={size / 2}
          cy={size / 2}
        />
        {/* Animated progress arc — rotated -90° so it starts at 12 o'clock */}
        <circle
          stroke={fillColor}
          fill="transparent"
          strokeWidth={strokeWidth}
          strokeDasharray={`${circumference} ${circumference}`}
          style={{ ...transitionStyle, strokeDashoffset }}
          r={radius}
          cx={size / 2}
          cy={size / 2}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      {/* Label: shows progress or onDoneMessage at 100% */}
      {(calculatedProgress < 100 ? calculation || message : onDoneMessage) && (
        <CalculatedProgressText
          validationStatus={inputValidationStatus}
          message={
            calculatedProgress < 100
              ? `${calculation}${message ? ` ${message}` : ''}`
              : onDoneMessage
          }
        />
      )}
    </>
  );
};

export default DonutProgressBar;
```

## How It Works

1. **Proportional stroke width** — `(2 * size) / 14` keeps the ring visually consistent: a 14 px ring gets a 2 px stroke, a 28 px ring gets a 4 px stroke.
2. **`strokeDasharray` + `strokeDashoffset` technique** — setting `strokeDasharray` to the full circumference makes the entire arc one dash. Reducing `strokeDashoffset` "reveals" more of the arc — the standard pure-SVG progress ring technique.
3. **12-o'clock start** — the progress arc is rotated -90° so progress fills clockwise from the top rather than from 3 o'clock (SVG default).
4. **Dual colour transition** — `fillColor` switches to `colors.full` at 100%, and a CSS `stroke` transition provides a smooth colour change simultaneously with the arc animation.
5. **Overflow guard** — `currentValue > maxValue` is checked before rendering the SVG. This path returns a plain div, not an SVG error state, keeping the DOM clean.

## Usage

```javascript
// Password strength indicator (current / minimum length)
<DonutProgressBar
  size={14}
  currentValue={password.length}
  minValue={8}
  message="characters"
  onDoneMessage="Great password!"
/>

// Onboarding overall progress bar (direct percentage)
<DonutProgressBar
  size={20}
  progress={completionPercent}
  validationStatus={completionPercent === 100 ? 'valid' : 'invalid'}
  colors={{ main: '#4D4D5C', fill: '#FFC107', full: '#4CAF50' }}
/>

// With custom colours and explicit done message
<DonutProgressBar
  size={100}
  progress={75}
  colors={{ main: '#eee', fill: '#3B82F6', full: '#10B981' }}
  message="Loading…"
  onDoneMessage="Done!"
/>
```

## Related

- Technology: [[react]]
- Feature: [[sign-up-flow-ui]]
- Project: [[ac-module]]
