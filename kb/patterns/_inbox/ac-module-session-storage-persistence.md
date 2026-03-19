# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Session-Storage Persistence for Multi-Step Flow State

**Category**: State Management
**Location**: `src/Hooks/useRemoveBGSession.jsx`, `src/Hooks/useExtractColorsSession.jsx`, `src/pages/SignUpFlowsPage/flows/Onboarding/Screens/Colors/Colors.jsx`
**Description**: Intermediate results in the onboarding flow (background-removed image base64, extracted colors, stepper position, logo data) are stored in `sessionStorage` via a shared `useSessionStorage` hook from `libModule`. Each piece of state has a dedicated session key and a paired `clear()` method. When the onboarding flow finishes or is abandoned, `handleOnboardingLeave` calls `clear()` on every session hook to clean up in one place.

The `useBGRemoverSession` hook stores the result image as a base64 string (because `File` objects cannot be serialized), then reconstructs the `File` object with `b64ToFile()` via a `useEffect` on mount. This pattern handles the fact that `sessionStorage` only stores strings.

The `Colors` screen uses a custom initializer function passed to `useSessionStorage`: if stored data exists, it returns it directly; if not, it derives initial color containers from the `colorsData` prop (the extracted colors list). This avoids redundant initialization across refreshes.

```javascript
// src/Hooks/useRemoveBGSession.jsx
export const useBGRemoverSession = () => {
  const [error,    setError]    = useSessionStorage('BGRemoverError', null);
  const [imgB64,   setImgB64]   = useSessionStorage('BGRemoverImgB64');
  const [fileName, setFileName] = useSessionStorage('BGRemoverFileName', '');
  const [imgFile,  setImgFile]  = useState(null);

  useEffect(() => {
    if (imgB64) setImgFile(b64ToFile(imgB64, fileName)); // reconstruct File from b64
  }, [fileName, imgB64]);

  const removeBg = async (src, fileName = '') => {
    setIsLoading(true);
    const { imageNoBg } = await removeBgBackend(src, { location: 'signUpForm' });
    setImgB64(imageNoBg);                                 // store b64, not File
    return { imageB64: imageNoBg };
  };

  const clear = () => {
    setImgB64(null, true);   // true = remove from sessionStorage
    setImgFile(null);
    setFileName('', true);
    setError(null, true);
  };

  return { clear, removeBg, imgB64, imgFile, isLoading, error };
};

// OnboardingFlow.jsx — centralised cleanup on flow exit
const handleOnboardingLeave = () => {
  logoSetup.clear();
  BGRemover.clear();
  metaSession.clear();
  extractedColors.clear();
  screensStepper.clear();
  progressStepper.clear();
  userStore.setOnboardingMeta(null);
  sessionStorage.removeItem('colorContainers');
};

// Colors.jsx — custom session initializer
const initializer = (stored) => {
  if (stored) return stored;             // resume from refresh
  let newContainers = { ...defaultColorContainers };
  colorsData.slice(0, 5).forEach((color, i) => {
    newContainers[`container${i + 1}`] = { hex: color.hex, isEmpty: !color.hex, isDuplicate: false };
  });
  return newContainers;
};
const [colorContainers, setColorContainers] = useSessionStorage('colorContainers', initializer);
```

**Reuse potential**: Multi-step onboarding or wizard flows where intermediate computation results (AI-processed images, extracted data, user inputs) must survive page refreshes. The b64-serialization pattern for binary data and the custom initializer for derived state are both broadly applicable.

---
