# Onboarding Flow

**uses**: [[react]], [[aws-s3]], [[aws-cloudfront]]

---

## Overview

3-screen post-registration onboarding that collects workspace branding: logo upload, optional AI background removal, and brand color saving. All state persists in sessionStorage so the flow can resume after page refresh. Progress is tracked with a dual stepper — one for the segmented progress bar display, one for the current screen index.

**Key characteristics**:
- Screen stepper: `useStepperSession('onboardingStep', ...)` — survives page refresh
- Progress stepper: `useStepperSession('onboardingProgress', ...)` — tracks progress bar steps
- Logo: uploaded to S3 via `AWSManager.uploadFile()`, stored in `sessionStorage('uploadedLogo')`
- Background removal: AI service via `useBGRemoverSession` — result (base64) stored in session
- Color extraction: called on the logo URL after upload, result stored in session
- Colors: 5 fixed containers (container1-5), pre-populated from extracted colors or left empty
- Logo upload accepts `.png`, `.jpeg`, `.jpg` only — validated in `Logo.jsx` before upload
- After colors screen: clears all session state and navigates to `/graphics` or `custom_redirect`

---

## File Structure

```
src/
  pages/SignUpFlowsPage/flows/Onboarding/
    OnboardingFlow.jsx                     # Orchestrator: 3-screen flow + all handlers
    Screens/
      Logo/
        Logo.jsx                           # Screen 0: file upload drop zone
        Logo.scss
      RemoveBG/
        RemoveBG.jsx                       # Screen 1: before/after logo selection cards
        RemoveBG.scss
      Colors/
        Colors.jsx                         # Screen 2: 5-slot color picker
        Colors.scss
  Hooks/
    useDefaultLogoSetup.jsx                # Logo upload pipeline: validate → convert → S3
    useRemoveBGSession.jsx                 # AI background removal + session storage
    useExtractColorsSession.jsx            # Color extraction from logo URL + session storage
```

---

## Implementation Patterns

### 1. OnboardingFlow (`OnboardingFlow.jsx`)

**Screen routing**: `screens[screensStepper.step]` with 3 items (Logo=0, RemoveBG=1, Colors=2).

**Navigation guards**:
```js
goTo.logo()    → screensStepper.goTo(0) + progressStepper.goPrev()
goTo.removeBg() → screensStepper.goTo(1)
goTo.colors()  → screensStepper.goTo(2) + progressStepper.goNext()
```

**Logo save decision tree**:
1. If logo already uploaded (returning from Colors): check if BG removable → go to RemoveBG or Colors
2. If new upload: call `logoSetup.upload()` → extract colors → check format via `checkIsBGRemovable(getFileFormat(src))`
3. If BG removable and no BG removal error: `BGRemover.removeBg(src, name)` → show RemoveBG screen
4. If not BG removable or removal error: skip to Colors

**Session cleanup** (`handleOnboardingLeave`):
Clears: `logoSetup`, `BGRemover`, `metaSession`, `extractedColors`, `screensStepper`, `progressStepper`, `userStore.onboardingMeta`, and `sessionStorage('colorContainers')` directly.

**Analytics events fired**: `'defaultLogo'` on mount, `'logoBackgroundRemoval'`, `'colorExtraction'`, `'addColors'` at appropriate steps.

### 2. useDefaultLogoSetup (`Hooks/useDefaultLogoSetup.jsx`)

**Purpose**: Logo file lifecycle — upload to S3, create preview URL, persist in sessionStorage.

**Upload pipeline** (`upload(logoFile, bodyExtraParams)`):
1. `getFileType(logoFile)` — determines extension
2. `imageConverter(logoFile)` from `libModule` — converts image if needed
3. `generateHex()` → S3 key prefix
4. `AWSManager.uploadFile(blob, s3Key)` → stores at `{hex}.{type}` in S3 bucket
5. For non-PNG files: `uploadWithoutFetch()` — creates logo object without additional API call
6. For PNG: constructs logo object with `link_for_preview: https://s3.amazonaws.com/{VITE_AWS_BUCKET_NAME}/{s3Key}.png`
7. Wraps URL with `secureURL()`, stores in `sessionStorage('uploadedLogo')`

**S3 URL pattern**: `https://s3.amazonaws.com/{VITE_AWS_BUCKET_NAME}/{hex}.{type}`

**State**: `uploadedLogo` (sessionStorage), `localLogo` (useState). `src` computed from whichever is set — `URL.createObjectURL(localLogo)` for local, `uploadedLogo.link_for_preview` for uploaded.

**Operations**: `upload()`, `replace(file)` (remove + upload), `uploadOriginal(file)` (no conversion), `remove()`, `clear()`.

### 3. Colors (`Screens/Colors/Colors.jsx`)

**State**: 5 containers (container1-5) in sessionStorage. Default: `{ hex: '', isEmpty: true, isDuplicate: false }`.

Pre-populated from `colorsData` (passed from `extractedColors.list`) — up to first 5 colors.

**Color picker**: Uses `window.$picker = new ColorPicker()` from `uiModule` — singleton on window. Save/cancel/change actions set via `colorRef.pickerSaveAction`, `colorRef.pickerCancelAction`, `colorRef.pickerChangedAction`.

**Duplicate detection**: `countColors()` counts hex occurrences, `setDuplicateFlags()` marks duplicates. Saves are blocked if duplicates exist (shows toast).

**Logo save**: On "Continue", calls `fetchWithAuth(LOGOS_URL, 'POST', { workspace_logo: {...} })` with S3 key and metadata from `uploadedLogo` session storage. `LOGOS_URL = /api/v*/workspaces/workspace_logos`.

**Color save**: `bulkSaveWSColors(nonEmptyColors, 'signUpForm')` — saves all non-empty hex values in bulk.

---

## Dependencies

**libModule remotes**:
- `AWSManager` — S3 file upload
- `imageConverter` — pre-upload image processing
- `generateHex` — S3 key generation
- `secureURL` — HTTPS URL enforcement
- `useSessionStorage` — persistent state across refresh
- `usePendoTrackEvent` — Pendo analytics
- `fetchWithAuth` — authenticated API calls

**Configuration**:
- `VITE_AWS_BUCKET_NAME` — S3 bucket for logo storage
- `VITE_API_SERVER`, `VITE_API_VERSION` — backend API

---

## Integration Points

**Entry**: Called from `SignUpFlowsPage` when `flowInfo.name === 'onboarding'`. Receives `initProgress` from `userStore.onboardingMeta` or sessionStorage.

**Exit**: Calls `handleOnboardingLeave()` then navigates to `getRedirectProjectUrl(queryParams)` if set, otherwise `/graphics`.

---

## ac-module Implementation

The Colors screen uses `window.$picker` as a singleton to avoid creating multiple picker instances across re-renders. All 3 onboarding screens use `useStepperSession` rather than `useStepper` — this is critical for resumability since the flow is exposed as a Module Federation remote and may be navigated to from outside.

---

## Related

**Features**: [[user-registration]], [[stepper-navigation]], [[analytics-tracking]]
**UI Features**: [[onboarding-ui]]
**Technologies**: [[react]], [[aws-s3]], [[aws-cloudfront]]
**Projects**: [[ac-module]]
