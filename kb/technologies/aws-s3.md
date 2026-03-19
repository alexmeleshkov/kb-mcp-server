# AWS S3

**Category**: Cloud Storage Service
**Website**: https://aws.amazon.com/s3
**Documentation**: https://docs.aws.amazon.com/s3

---

## Overview

Amazon S3 (Simple Storage Service) is object storage for files, images, and data. It is accessed via presigned URLs or SDK clients.

---

## ac-module Implementation

**Role**: Storage for user-uploaded logo files during the onboarding flow. The client uploads directly to S3 via `AWSManager` from the `libModule` remote.

**Files**:
- `src/Hooks/useDefaultLogoSetup.jsx` — primary integration; manages the full upload/replace/remove lifecycle for logo files

**Upload pipeline** (`useDefaultLogoSetup`):
1. `getFileType(logoFile)` — determines file extension
2. `imageConverter(logoFile)` — converts file format if needed (from `libModule`)
3. `generateHex()` — creates a random hex string as the S3 key prefix (from `libModule`)
4. `AWSManager.uploadFile(blob, s3Key)` — uploads to S3 (from `libModule`; key format: `<hex>.<type>`)
5. Constructs `link_for_preview`: `https://s3.amazonaws.com/${VITE_AWS_BUCKET_NAME}/${s3Key}.${fileType}`
6. Wraps URL in `secureURL()` for CloudFront-signed access
7. Stores result in `sessionStorage` via `useSessionStorage('uploadedLogo', null)` for cross-refresh persistence

**Non-PNG path**: if the file type is not `png`, the hook calls `uploadWithoutFetch` which skips the image converter step and stores a local file object alongside the S3 key for deferred processing.

**Environment variable**: `VITE_AWS_BUCKET_NAME` — the S3 bucket name. The direct S3 URL is generated client-side without a backend proxy.

**State management**:
- `uploadedLogo` — sessionStorage-backed (survives page refresh)
- `localLogo` — React state for files not yet uploaded (object URL displayed via `URL.createObjectURL`)
- Hook API: `{ src, localLogo, uploadedLogo, upload, uploadOriginal, remove, replace, clear, setLocalLogo }`

**CI usage**: `bitbucket-pipelines.yml` also references S3 for deployment artifact storage (build outputs), separate from the logo upload use case.

**Integration Points**:
- [[aws-cloudfront]]: `secureURL()` wraps the S3 direct URL to serve via CloudFront with signed access
- [[onboarding-flow]]: `useDefaultLogoSetup` is the hook called by the Logo screen in the onboarding stepper

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[onboarding-flow]]
**Technologies often used with**: [[aws-cloudfront]], [[react]]
