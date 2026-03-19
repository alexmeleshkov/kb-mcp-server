# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Logo Upload Pipeline: File Type Detection, Image Conversion, S3 Upload, Secure URL, Session Persistence

**Category**: Data Access
**Location**: `src/Hooks/useDefaultLogoSetup.jsx`, `src/helpers/fileHelpers.js`, `src/helpers/b64ToFile.js`
**Description**: `useDefaultLogoSetup` encapsulates the full lifecycle of a logo file in the onboarding flow. It uses `useSessionStorage('uploadedLogo')` so the uploaded logo survives page refreshes during the multi-step onboarding. The hook exposes `upload`, `uploadOriginal`, `replace`, `remove`, `clear`, and `setLocalLogo` so calling code can express high-level intent without touching S3 or URL generation directly.

Upload pipeline steps:
1. `getFileType(file)` — reads `file.type.split('/')[1]`
2. `imageConverter(file)` — converts file format if necessary (via libModule)
3. `generateHex()` → S3 key prefix; `AWSManager.uploadFile(blob, key)` uploads to S3
4. For non-PNG files, the result is kept as a local reference (no secure-URL needed)
5. For PNG, a `secureURL()` call wraps the public S3 URL to produce a signed/proxied URL
6. The secured logo object is persisted to sessionStorage; `localLogo` (object URL) is cleared

The hook also exposes `src` as a computed value that returns the preview URL from either `uploadedLogo.link_for_preview` or `URL.createObjectURL(localLogo)`, so the UI only needs one prop.

```javascript
// src/Hooks/useDefaultLogoSetup.jsx
export const useDefaultLogoSetup = () => {
  const [uploadedLogo, setUploadedLogo] = useSessionStorage('uploadedLogo', null);
  const [localLogo,    setLocalLogo]    = useState(uploadedLogo);

  const upload = async (logoFile = localLogo, bodyExtraParams = {}) => {
    const fileType = getFileType(logoFile);                     // 'png' | 'jpeg' | 'jpg'
    logoFile = await imageConverter(logoFile);
    const s3Key = await uploadToAWS(logoFile, fileType);       // generateHex + AWSManager

    if (fileType !== 'png') return uploadWithoutFetch(logoFile, s3Key, fileType);

    const logo = {
      s3Key, name: logoFile.name, fileType, size: logoFile.size,
      link_for_preview: `https://s3.amazonaws.com/${getENV.VITE_AWS_BUCKET_NAME}/${s3Key}.${fileType}`,
      ...bodyExtraParams,
    };
    const securedSrcLogo = getSecuredSrcLogo(logo);  // wraps link_for_preview with secureURL()
    setLocalLogo(null);
    setUploadedLogo(securedSrcLogo);
    return securedSrcLogo;
  };

  const replace = (file, bodyExtraParams) => { remove(); return upload(file, bodyExtraParams); };

  // computed preview source — one prop covers both local and uploaded states
  const src = uploadedLogo ? uploadedLogo.link_for_preview
             : localLogo   ? URL.createObjectURL(localLogo)
             : null;

  return { src, localLogo, uploadedLogo, upload, uploadOriginal, remove, replace, clear, setLocalLogo };
};
```

**Reuse potential**: Any onboarding or profile-setup flow that uploads user assets to S3 and needs to survive multi-step navigation without re-uploading. The session-storage persistence layer and the computed `src` pattern apply to image, document, or any blob upload scenario.

---
