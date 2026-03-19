# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Progressive Form Reveal (Step-Tracked Field Disclosure)

**Category**: Architecture
**Location**: `src/pages/SignUpFlowsPage/components/CommonScreens/Info/Info.jsx`
**Description**: The `Info` registration form reveals its fields progressively based on a local `step` counter driven by field completion, not by a separate button. When the user types a valid first name and last name, `step` advances to 1, revealing the organization name and type fields. Completing those advances to step 2, revealing the role selector. The `shouldDisplayBlock` function encodes the visibility rules for each named block.

A separate `stepsSaw` ref tracks which steps have been seen to control when validation errors appear — errors are only shown after the user has interacted with the relevant section. Two separate submit behaviors exist: on first click the form advances to the "more info" section (`step < 4`); on the second click it submits.

```javascript
// src/pages/SignUpFlowsPage/components/CommonScreens/Info/Info.jsx

const shouldDisplayBlock = (step, blockName) => {
  switch (blockName) {
    case 'NameBlock':         return step < 4;
    case 'OrganizationBlock': return step >= 1 && step < 4;
    case 'RoleBlock':         return step >= 2 && step < 4;
    case 'MoreInfoBlock':     return step >= 4;
    case 'SubmitButton':      return step >= 3;
    default:                  return false;
  }
};

// auto-advance step based on field completion — no button press needed
useEffect(() => {
  const u = info.user;
  if (!stepsSaw.current[1] && u.first_name && u.last_name) {
    stepsSaw.current[1] = true; setStep(1); trackEvent('orgNameAndType');
  }
  if (!stepsSaw.current[2] && u.organization_name && u.organization_type) {
    stepsSaw.current[2] = true; setStep(2); trackEvent('orgRole');
  }
  if (!stepsSaw.current[3] && u.organization_role) {
    stepsSaw.current[3] = true; setStep(3);
  }
}, [info, trackEvent]);

// validate only after field section was seen
const validate = (step, value, label) => {
  if (!stepsSaw.current[step]) return;  // silent until seen
  if (!value) return `${label} is required`;
};

// dual submit behavior
const handleFormSubmit = (event) => {
  event.preventDefault();
  if (step < 4) {
    onUserCompletedHalfForm && onUserCompletedHalfForm();
    progressStepper?.goNext();
    setStep(4);       // advance to more-info section
  } else {
    onSubmit(info.user, true);
  }
};
```

**Reuse potential**: Long registration or profile forms where showing all fields at once is overwhelming. The `stepsSaw` ref pattern for deferred validation (show error only after the field was visited) is a clean alternative to per-field `isTouched` state.

---
