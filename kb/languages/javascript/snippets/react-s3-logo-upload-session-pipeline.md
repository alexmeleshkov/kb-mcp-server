# React S3 Logo Upload Pipeline with Session Persistence

**Language**: javascript
**Technology**: aws-s3
**Feature**: onboarding-flow
**Source project**: ac-module
**Key files**: src/Hooks/useDefaultLogoSetup.jsx, src/helpers/fileHelpers.js

---

## Overview

`useDefaultLogoSetup` encapsulates the complete lifecycle of a user's default logo during the onboarding flow:

- **Local preview** — shows a local `File` object as an `objectURL` before upload completes.
- **S3 upload** — converts the image, generates a random hex key, uploads to S3 via `AWSManager`, then constructs a public URL.
- **CloudFront secured URL** — passes the raw S3 URL through `secureURL` (which adds a CloudFront signature) before storing.
- **Session persistence** — the uploaded logo object is stored in `sessionStorage` so it survives a page refresh mid-onboarding.
- **Replace / remove / clear** — provides methods for all state transitions during the onboarding 3-screen flow (Logo → RemoveBG → Colors).

## Code

```javascript
// src/helpers/fileHelpers.js
export const getFileType = (file) => file.type.split('/')[1];  // 'image/png' → 'png'

// src/Hooks/useDefaultLogoSetup.jsx
import { useState } from 'react';
import { secureURL } from 'libModule/secureURL';
import { useSessionStorage } from 'libModule/useSessionStorage';
import { generateHex } from 'libModule/generateHex';
import { AWSManager } from 'libModule/AWSManager';
import { imageConverter } from 'libModule/imageConverter';
import { getFileType } from '../helpers/fileHelpers';
import { getENV } from 'libModule/getENV';

const getSecuredSrcLogo = (logo) => ({
  ...logo,
  link_for_preview: secureURL(logo.link_for_preview),
});

const uploadToAWS = async (blob, type) => {
  const hex = generateHex();                          // random unique key
  const s3Key = `${hex}.${type}`;
  await AWSManager.uploadFile(blob, s3Key);
  return hex;                                         // return key for URL construction
};

export const useDefaultLogoSetup = () => {
  // Persists uploaded logo across page refreshes
  const [uploadedLogo, setUploadedLogo] = useSessionStorage('uploadedLogo', null);
  // Local file: shown as objectURL before upload completes
  const [localLogo, setLocalLogo] = useState(uploadedLogo);

  const remove = () => {
    setLocalLogo(null);
    if (!uploadedLogo) return;
    try { setUploadedLogo(null); }
    catch (error) { console.log('[useDefaultLogoSetup]', error); }
  };

  const upload = async (logoFile = localLogo, bodyExtraParams = {}) => {
    try {
      const fileType = getFileType(logoFile);
      logoFile = await imageConverter(logoFile);       // normalize to processable format

      const s3Key = await uploadToAWS(logoFile, fileType);

      // Non-PNG files can't be used for BG removal — skip the fetch path
      if (fileType !== 'png') return uploadWithoutFetch(logoFile, s3Key, fileType);

      const logo = {
        s3Key,
        name: logoFile.name,
        fileType,
        size: logoFile.size,
        link_for_preview: `https://s3.amazonaws.com/${getENV.VITE_AWS_BUCKET_NAME}/${s3Key}.${fileType}`,
        ...bodyExtraParams,
      };

      const securedSrcLogo = getSecuredSrcLogo(logo);
      setLocalLogo(null);
      setUploadedLogo(securedSrcLogo);
      return securedSrcLogo;
    } catch (error) {
      console.log('[useDefaultLogoSetup]', error.message);
    }
  };

  // Replace: remove the current logo then upload the new one atomically
  const replace = (file, bodyExtraParams) => {
    remove();
    return upload(file, bodyExtraParams);
  };

  // uploadOriginal: re-saves an already-uploaded logo object (used after BG removal skip)
  const uploadOriginal = (file, bodyExtraParams) => {
    try {
      const logo = {
        ...file,
        ...bodyExtraParams,
        link_for_preview: `https://s3.amazonaws.com/${getENV.VITE_AWS_BUCKET_NAME}/${file.s3Key}.${file.fileType}`,
      };
      const securedSrcLogo = getSecuredSrcLogo(logo);
      setLocalLogo(null);
      setUploadedLogo(securedSrcLogo);
      return securedSrcLogo;
    } catch (error) {
      console.log('[useDefaultLogoSetup]', error.message);
    }
  };

  // uploadWithoutFetch: for non-PNG files — constructs logo object without an S3 fetch
  const uploadWithoutFetch = (logoFile, s3Key, fileType) => {
    const createdLogo = {
      id: 'local',
      name: logoFile.name,
      media_type: 'photo',
      link_for_preview: `https://s3.amazonaws.com/${getENV.VITE_AWS_BUCKET_NAME}/${s3Key}.${fileType}`,
      is_cutout: false,
      source: 'logo',
      default_logo: true,
      logoFile,
      s3Key,
      size: logoFile.size,
      fileType,
    };
    const securedSrcLogo = getSecuredSrcLogo(createdLogo);
    setLocalLogo(null);
    setUploadedLogo(securedSrcLogo);
    return securedSrcLogo;
  };

  const clear = () => { setUploadedLogo(null, true); };  // true = remove from sessionStorage

  // src: prefer the uploaded (secured) URL; fall back to local objectURL
  let src = null;
  if (uploadedLogo) src = uploadedLogo.link_for_preview;
  else if (localLogo) src = URL.createObjectURL(localLogo);

  return {
    src, localLogo, uploadedLogo,
    upload, uploadOriginal, remove, replace, clear, setLocalLogo,
  };
};
```

## How It Works

1. **Two-tier state** — `localLogo` (React state) enables instant local preview; `uploadedLogo` (sessionStorage) is the persisted result after a successful S3 upload. `src` selects between them for display.
2. **File type branching** — only PNG files proceed through the full upload + BG-removal path. Non-PNG files are handled by `uploadWithoutFetch`, which constructs the logo object without needing a server round-trip for metadata.
3. **Random hex S3 key** — `generateHex()` produces a unique key, avoiding collisions when the same file is re-uploaded or multiple users upload simultaneously.
4. **`secureURL` wrapping** — the raw S3 URL is transformed into a CloudFront-signed URL before being stored in state and session storage, so preview images always use the CDN.
5. **`uploadOriginal` for BG removal skip** — when the user skips the RemoveBG screen, the existing `uploadedLogo` object is re-saved with `is_cutout: false`, which gives the downstream Colors step a consistent logo shape.
6. **`clear()` vs `remove()`** — `remove()` clears the logo during the flow (e.g., user wants to change it); `clear()` removes the sessionStorage key entirely at onboarding completion to prevent stale data on next login.

## Usage

```javascript
// In OnboardingFlow.jsx
const logoSetup = useDefaultLogoSetup();

// User drops a file in the Logo screen
const onLocalLogoUpload = ({ file }) => {
  logoSetup.setLocalLogo(file);   // instant preview
  BGRemover.clear();               // clear any prior BG removal result
};

// User clicks "Save" on the Logo screen
const handleLogoSave = async () => {
  const logo = await logoSetup.upload();
  if (logo?.link_for_preview) {
    await extractColors(logo.link_for_preview);
    goTo.removeBg();
  }
};

// User accepts the BG-removed version
const handleRemoveBGSave = async () => {
  const logo = await logoSetup.replace(BGRemover.imgFile, { is_cutout: true });
  await extractColors(logo.link_for_preview);
  goTo.colors();
};

// Cleanup after onboarding completes
logoSetup.clear();
```

## Related

- Technology: [[aws-s3]]
- Technology: [[aws-cloudfront]]
- Technology: [[react]]
- Feature: [[onboarding-flow]]
- Project: [[ac-module]]
