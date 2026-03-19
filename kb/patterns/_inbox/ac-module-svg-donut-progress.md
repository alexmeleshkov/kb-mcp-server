# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Pure SVG Circular Progress Indicator with Animated Stroke and Validation State

**Category**: Architecture
**Location**: `src/pages/SignUpFlowsPage/components/DonutProgressBar/DonutProgressBar.jsx`, `src/pages/SignUpFlowsPage/components/InputWithDonutCounter/InputWithDonutCounter.jsx`
**Description**: `DonutProgressBar` renders a circular SVG progress ring using `stroke-dashoffset` arithmetic — no charting library required. It accepts either a direct `progress` percentage or computes it from `currentValue` / `minValue`. When `currentValue` exceeds `maxValue`, it renders an error text message instead of the ring. Color transitions smoothly between fill and "done" colors via CSS `transition`. An optional `onDoneMessage` replaces the numeric counter text once progress reaches 100%.

The component is used as an `addonRightBottom` in `AuthoriseCustomInput` via the `InputWithDonutCounter` wrapper, placing the ring inline beneath the password input as a real-time strength indicator.

```javascript
// DonutProgressBar.jsx
const DonutProgressBar = ({
  size, progress, colors = { main: '#A0A0BB', fill: '#FF0000', full: '#38b234' },
  validationStatus, message, onDoneMessage, currentValue, minValue, maxValue = 72,
}) => {
  const strokeWidth = (size / 14) * 2;          // scale stroke with size
  const radius      = (size - strokeWidth) / 2;
  const circumference = radius * 2 * Math.PI;

  const calculatedProgress = progress !== undefined
    ? progress
    : currentValue >= minValue ? 100 : (currentValue / minValue) * 100;

  const strokeDashoffset = circumference - (calculatedProgress / 100) * circumference;
  const fillColor        = calculatedProgress >= 100 ? colors.full : colors.fill;
  const transitionStyle  = { transition: 'stroke-dashoffset 0.6s ease-out, stroke 0.6s ease' };

  if (currentValue > maxValue) {
    return <div style={{ color: 'var(--error_text)' }}>Password cannot be longer than {maxValue} characters!</div>;
  }

  return (
    <>
      <svg height={size} width={size} viewBox={`0 0 ${size} ${size}`} style={{ overflow: 'visible' }}>
        <circle stroke={colors.main} fill="transparent" strokeWidth={strokeWidth} r={radius} cx={size/2} cy={size/2} />
        <circle
          stroke={fillColor} fill="transparent" strokeWidth={strokeWidth}
          strokeDasharray={`${circumference} ${circumference}`}
          style={{ ...transitionStyle, strokeDashoffset }}
          r={radius} cx={size/2} cy={size/2}
          transform={`rotate(-90 ${size/2} ${size/2})`}  // start at top
        />
      </svg>
      <CalculatedProgressText
        validationStatus={calculatedProgress === 100 ? 'valid' : validationStatus}
        message={calculatedProgress < 100
          ? `${currentValue}/${minValue}${message ? ` ${message}` : ''}`
          : onDoneMessage}
      />
    </>
  );
};

// InputWithDonutCounter.jsx — composing the ring into an input
export const InputWithDonutCounter = ({ counter, ...props }) => (
  <CustomInput
    {...props}
    addonRightBottom={
      <DonutProgressBar
        size={counter.size || 14}
        message={counter.message || 'characters'}
        onDoneMessage={counter.onDoneMessage || 'Strong password!'}
        currentValue={props.value.length}
        minValue={counter.minLength}
      />
    }
  />
);
```

**Reuse potential**: Password strength indicators, character count limits, upload progress, survey completion — any inline metric that needs a lightweight visual ring without a charting dependency. The `addonRightBottom` composition slot in `CustomInput` is a reusable extension point for any inline widget.

---
