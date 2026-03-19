# React Onboarding Flow: Multi-Session-State Orchestration

**Language**: javascript
**Technology**: react
**Feature**: onboarding-flow
**Source project**: ac-module
**Key files**: src/pages/SignUpFlowsPage/flows/Onboarding/OnboardingFlow.jsx, src/Hooks/useRemoveBGSession.jsx, src/Hooks/useExtractColorsSession.jsx

---

## Overview

The onboarding flow runs across three screens (Logo upload → AI background removal → Brand color selection) and must survive a page refresh at any point. It manages four independent session-persisted state slices simultaneously:

| State | Hook | Session key |
|---|---|---|
| Current screen index | `useStepperSession('onboardingStep')` | `onboardingStep` |
| Onboarding progress bar | `useStepperSession('onboardingProgress')` | `onboardingProgress` |
| Uploaded logo | `useDefaultLogoSetup` → `useSessionStorage('uploadedLogo')` | `uploadedLogo` |
| BG-removed image (base64) | `useBGRemoverSession` → `useSessionStorage('BGRemoverImgB64')` | `BGRemoverImgB64` |
| Extracted brand colors | `useExtractedColorsSession` → `useSessionStorage('extractedColors')` | `extractedColors` |

`OnboardingFlow` orchestrates the screen-to-screen transitions, conditionally skipping BG removal for non-PNG files, and provides a single `handleOnboardingLeave` that clears all session keys atomically.

## Code

```javascript
// src/Hooks/useRemoveBGSession.jsx
import { useEffect, useState } from 'react';
import { removeBgBackend } from 'libModule/removeBGHandlers';
import { useSessionStorage } from 'libModule/useSessionStorage';
import { b64ToFile } from '../helpers/b64ToFile';

export const useBGRemoverSession = () => {
  const [isLoading, setIsLoading] = useState(false);
  const [imgFile, setImgFile] = useState(null);  // File object reconstructed from b64

  const [error, setError]       = useSessionStorage('BGRemoverError', null);
  const [imgB64, setImgB64]     = useSessionStorage('BGRemoverImgB64');
  const [fileName, setFileName] = useSessionStorage('BGRemoverFileName', '');

  // Reconstruct File object from persisted base64 on mount / when b64 changes
  useEffect(() => {
    if (imgB64) {
      (async () => setImgFile(await b64ToFile(imgB64, fileName)))();
    }
  }, [fileName, imgB64]);

  const removeBg = async (src, fileName = '') => {
    try {
      setIsLoading(true);
      setFileName(fileName);
      const { imageNoBg } = await removeBgBackend(src, { location: 'signUpForm' });
      setImgB64(imageNoBg);
      return { imageB64: imageNoBg };
    } catch (error) {
      setError(error);
      return { error };  // return error object instead of throwing — caller checks shape
    } finally {
      setIsLoading(false);
    }
  };

  const clear = () => {
    setImgB64(null, true);  // true = remove sessionStorage key
    setImgFile(null);
    setFileName('', true);
    setIsLoading(false);
    setError(null, true);
  };

  return { clear, removeBg, imgB64, imgFile, isLoading, error };
};
```

```javascript
// src/pages/SignUpFlowsPage/flows/Onboarding/OnboardingFlow.jsx (abridged)
import { useStepperSession } from '../../../../Hooks/useStepperSession';
import { useDefaultLogoSetup } from '../../../../Hooks/useDefaultLogoSetup';
import { useBGRemoverSession } from '../../../../Hooks/useRemoveBGSession';
import { useExtractedColorsSession } from '../../../../Hooks/useExtractColorsSession';
import { checkIsBGRemovable } from '../../../../helpers/checkIsBGRemovable';
import { getFileFormat } from '../../../../helpers/getFileFormat';

export const OnboardingFlow = ({ initProgress = 1, user = {} }) => {
  const progressStepper = useStepperSession(
    'onboardingProgress',
    initProgress.min,
    initProgress.max,
    { init: initProgress.step }
  );
  const screensStepper = useStepperSession(
    'onboardingStep',
    initProgress.onboardingStep || 0,
    2               // 3 screens: 0=Logo, 1=RemoveBG, 2=Colors
  );

  const logoSetup       = useDefaultLogoSetup();
  const BGRemover       = useBGRemoverSession();
  const extractedColors = useExtractedColorsSession();

  // Typed navigation: named goTo helpers rather than raw stepper calls
  const goTo = {
    logo:     () => { screensStepper.goTo(0); progressStepper.goPrev(); },
    removeBg: () =>   screensStepper.goTo(1),
    colors:   () => { screensStepper.goTo(2); progressStepper.goNext(); },
  };

  const handleLogoSave = async () => {
    // Already-uploaded logo: skip re-upload, respect BG removability
    if (logoSetup.uploadedLogo) {
      const canRemoveBG = !BGRemover.error &&
        checkIsBGRemovable(getFileFormat(logoSetup.uploadedLogo.link_for_preview));
      canRemoveBG ? goTo.removeBg() : goTo.colors();
      return;
    }

    setIsLoading(true);
    const logo = await logoSetup.upload();

    if (logo?.link_for_preview) {
      await extractedColors.extract(logo.link_for_preview);  // pre-extract colors
      if (!checkIsBGRemovable(getFileFormat(logo.link_for_preview))) {
        goTo.colors();  // SVG / non-PNG: skip BG removal entirely
        setIsLoading(false);
        return;
      }
    }

    const removedBG = await BGRemover.removeBg(logo.link_for_preview, logo.name);
    setIsLoading(false);
    if (removedBG.error) {
      handleRemoveBGSkip(logo);
      goTo.colors();
      return;
    }
    goTo.removeBg();  // success: show before/after comparison
  };

  const handleRemoveBGSave = async () => {
    setIsLoading(true);
    try {
      // Replace logo with the BG-removed file, mark is_cutout: true
      const logo = await logoSetup.replace(BGRemover.imgFile, { is_cutout: true });
      await extractedColors.extract(logo.link_for_preview);
      goTo.colors();
    } catch { goTo.logo(); }
    finally { setIsLoading(false); }
  };

  const handleRemoveBGSkip = async () => {
    setIsLoading(true);
    try {
      // Re-save original logo without cutout flag
      const logo = logoSetup.uploadOriginal(logoSetup.uploadedLogo, { is_cutout: false });
      await extractedColors.extract(logo.link_for_preview);
      goTo.colors();
    } catch (error) { console.error(error); }
    finally { setIsLoading(false); }
  };

  // Single cleanup function: clears all 5 session keys at once
  const handleOnboardingLeave = () => {
    logoSetup.clear();
    BGRemover.clear();
    metaSession.clear();
    extractedColors.clear();
    screensStepper.clear();
    progressStepper.clear();
    userStore.setOnboardingMeta(null);
    sessionStorage.removeItem('colorContainers');  // isolated in Colors component
  };

  // Array-indexed screen rendering — matches screensStepper bounds [0, 2]
  return [
    <Logo key="logo"
      src={logoSetup.src} isLoading={isLoading}
      onUpload={({ file }) => { logoSetup.setLocalLogo(file); BGRemover.clear(); }}
      save={handleLogoSave} skip={handleLogoSkip}
      remove={handleLogoRemove} progress={progressStepper}
    />,
    <RemoveBG key="removeBg"
      isLoading={isLoading}
      originalSrc={logoSetup.src}
      removedBGSrc={BGRemover.imgB64}
      save={handleRemoveBGSave}
      revert={handleRemoveBGSkip}
      handleImageLoadingError={goTo.colors}
      progress={progressStepper}
    />,
    <Colors key="colors"
      colorsData={extractedColors.list}
      goBack={goTo.logo} goNext={handleColorsGoNext}
      progress={progressStepper}
    />,
  ][screensStepper.step];
};
```

## How It Works

1. **Session isolation per concern** — each piece of state has its own `sessionStorage` key. The BG remover stores the image as a base64 string; the stepper stores the current step index; the colors store the extracted palette. Keys are namespaced by feature, not by component, so a refresh restores all state correctly.
2. **Base64 ↔ File reconstruction** — `useBGRemoverSession` stores the BG-removed image as a base64 data URL (sessionStorage can't hold binary). On mount it reconstructs a `File` object via `b64ToFile` so the upload step receives a real `File`.
3. **Error as return value** — `removeBg` returns `{ imageB64 }` on success and `{ error }` on failure instead of throwing. This makes the branching in `handleLogoSave` explicit and prevents an unhandled rejection from breaking the flow.
4. **Non-PNG bypass** — `checkIsBGRemovable(getFileFormat(...))` gates the BG removal step. SVG and non-PNG files navigate directly to Colors, skipping the RemoveBG screen entirely.
5. **Pre-extracting colors after logo upload** — `extractedColors.extract(logo.link_for_preview)` is called immediately after the S3 upload, before navigating to RemoveBG. By the time the user reaches the Colors screen the palette is already ready, eliminating a loading state.
6. **Atomic cleanup** — `handleOnboardingLeave` removes all 7 session keys in sequence. The `sessionStorage.removeItem('colorContainers')` call handles a key that is managed directly inside the Colors component (not through a custom hook), so it can only be cleared from the orchestrator.

## Usage

```javascript
// OnboardingFlow receives initProgress from the parent (persisted in onboardingMeta)
// so users who refresh mid-flow are returned to the correct screen and progress bar position.
<OnboardingFlow
  initProgress={onboardingMeta?.progress}  // { min, max, step, onboardingStep }
  user={userStore.userInfo}
/>

// When flow completes, handleOnboardingLeave() is called,
// then navigate('/graphics') sends the user into the main app.
```

## Related

- Technology: [[react]]
- Technology: [[aws-s3]]
- Feature: [[onboarding-flow]]
- Feature: [[onboarding-ui]]
- Feature: [[stepper-navigation]]
- Project: [[ac-module]]
