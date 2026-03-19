# AWS CloudFront

**Category**: Cloud CDN / Content Delivery
**Website**: https://aws.amazon.com/cloudfront
**Documentation**: https://docs.aws.amazon.com/cloudfront

---

## Overview

Amazon CloudFront is a global CDN that caches and serves content from edge locations. It is used for static assets, federated build artifacts, and JSON data files.

---

## ac-module Implementation

**Role**: Serves three distinct content types: static brand assets (logos), remote federation build artifacts (`remoteEntry.js` files), and plan features JSON data.

**CloudFront distribution**: `https://dzfa1uifb0sb6.cloudfront.net` — single distribution used for all three purposes.

**Files referencing CloudFront**:
- `src/global_components/GipperLogo/GipperLogo.jsx` — hardcoded logo URL: `https://dzfa1uifb0sb6.cloudfront.net/stock_images/light_mode_gipper_logo.png`
- `src/Hooks/usePlansDetails.jsx` — fetches plan features JSON: `https://dzfa1uifb0sb6.cloudfront.net/plans_features_no_elite.json`
- `vite.config.js` — federation remote URLs for production, staging, and staging-2/3 environments all point to CloudFront paths

**URL path structure** (from `vite.config.js`):
- Production builds: `builds-store/<module-name>/v<version>/assets/remoteEntry.js`
- Staging builds: `build-store-beta/staging/<module-name>/<branch>/assets/remoteEntry.js`
- Staging-2/3: `build-store-beta/staging-2/<module-name>/<branch>/assets/remoteEntry.js`

**Dev environment**: does NOT use CloudFront for remotes — uses Amplify app URLs instead (`d2zobwe5uuao53.amplifyapp.com`, `d2f9dlll2utalu.amplifyapp.com`, `d36696kjei9opm.amplifyapp.com`).

**Signed URL access**: Logo files uploaded to S3 via `useDefaultLogoSetup` are wrapped with `secureURL()` from `libModule` before storage. This implies CloudFront-signed URL generation for private S3 content, though the signing logic itself lives in `libModule`.

**Plan features data**: `plans_features_no_elite.json` is fetched directly from CloudFront on mount in `usePlansDetails`, no auth headers. This JSON drives the feature bullet list shown on the plans page.

**Integration Points**:
- [[aws-s3]]: CloudFront sits in front of S3 for serving uploaded logo assets with signed URLs
- [[vite-plugin-federation]]: all production/staging remote module URLs are CloudFront paths
- [[plan-selection]]: features JSON served from CloudFront drives plan description content

---

## Related

**Used in projects**: [[ac-module]]
**Features**: [[onboarding-flow]], [[plan-selection]], [[module-federation]]
**Technologies often used with**: [[aws-s3]], [[vite-plugin-federation]]
