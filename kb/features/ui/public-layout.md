# Public Layout

**Category**: Layout
**Related Projects**: [[ac-module]]
**uses**: [[react]]
**Backend Features**: [[user-login]], [[user-registration]]

---

## Overview

Shared layout shell for all public (unauthenticated) pages: login, sign-up, forgot password, reset password, plans, and subscriptions. Composed of three layers: `PublicLayout` (ToastProvider wrapper), `Background`/`BackgroundImage` (page container), and `Header` (3-zone flex row). Most public pages are built by combining these primitives.

**Key characteristics**:
- `PublicLayout`: thin wrapper — `ToastProvider` + `flex_page_wrapper` div
- `Background`: `page_wrapper gray_scroll` class — full-height scrollable gray container
- `BackgroundImage`: alternative background variant used by invitation flow
- `Header`: 3-zone flex row with `left`, `center`, `right` slots — slots are JSX-injectable
- `GipperLogo`: serves image from hardcoded CloudFront URL (`dzfa1uifb0sb6.cloudfront.net/stock_images/light_mode_gipper_logo.png`)
- `DoubleLogoBlock`: shows two logos side by side (used when workspace logo + Gipper logo both present)
- `GoBackButton`: shows "← {text}" link for back navigation
- `MainContent`: content area with `title` + `subtitle` slots above the children

---

## Layout Structure

### Visual Arrangement (Standard Public Page)

```
┌─────────────────────────────────────────┐
│  [Background / BackgroundImage]         │
│  ┌──────────────────────────────────┐   │
│  │  [Header]                        │   │
│  │  [left slot] [center] [right]    │   │
│  └──────────────────────────────────┘   │
│                                         │
│  [MainContent]                          │
│    title                                │
│    subtitle                             │
│    {children}                           │
│                                         │
└─────────────────────────────────────────┘
```

**Placement**: Wraps all page content between Header and content area.

---

## Visual Elements

### PublicLayout (`PublicLayout.jsx`)

**Structural**: Single `<div className="flex_page_wrapper">` containing `children`. Wraps everything in `ToastProvider` from `uiModule`.

**Purpose**: Ensures toast notifications are available on all public pages.

### Background (`Background.jsx`)

**Renders**: `<div className="page_wrapper gray_scroll {className}">{children}</div>`

Accepts optional `className` prop for custom variants. This is the standard background for most sign-up and login screens.

### Header (`Header.jsx`)

**Renders**: `<div className="sign_up_header_wrapper">` with 3 child divs for `left`, `center`, `right` positions.

**Each slot**: `<div style={{ justifyContent: position }}` with `sign_up_header_wrapper--element` class.

**Usage patterns**:
- Login: `center={<GipperLogo />}` only
- Sign-up email screen: `center={<GipperLogo />}` only
- Invitation flow: `center={<><WsLogo /><GipperLogo /></>}`
- Subscriptions: `left={<GoBackButton text="Back to plans" />}`, `center={<GipperLogo />}`

### GipperLogo (`GipperLogo.jsx`)

**Renders**: `<img className="gipper_logo" src="https://dzfa1uifb0sb6.cloudfront.net/stock_images/light_mode_gipper_logo.png" alt="gipper logo" />`

Hardcoded CloudFront URL. Only the light mode logo variant is used in this module.

### MainContent (`MainContent.jsx`)

**Purpose**: Centered content container with title/subtitle slots above the main child content.

**Placement**: Used inside Background/BackgroundImage, below the Header.

### GoBackButton (`GoBackButton.jsx`)

**Purpose**: Back navigation link for the subscriptions and plans pages.

---

## User Flows

### Navigation Between Public Pages

1. All public pages share the same visual shell (gray background, centered header)
2. Gipper logo always centered in header
3. Some pages add "Back to plans" in left header slot (subscriptions page)
4. Some pages add workspace logo alongside Gipper logo (invitation flow)

---

## Integration Points

**All public pages** use some combination of these components:
- `PublicLayout` — login, forgot password, reset password (wraps full page, provides Toast)
- `Background` + `Header` + `MainContent` — sign-up flow screens (compose the layout manually)
- `BackgroundImage` — invitation flow (alternate background style)

**Technologies**:
- [[react]] — all components

---

## Component Hierarchy

```
PublicLayout (ToastProvider)
└── div.flex_page_wrapper
    └── Background (or BackgroundImage)
        ├── Header
        │   ├── div[left]   → GoBackButton or empty
        │   ├── div[center] → GipperLogo (± workspace logo)
        │   └── div[right]  → empty
        └── MainContent
            ├── title
            ├── subtitle
            └── children (screen content)
```

---

## Visual Design Patterns

**Background**:
- `page_wrapper` — base styles
- `gray_scroll` — gray background color, scrollable

**Header**:
- CSS class: `sign_up_header_wrapper` — flex row
- Slot divs: `sign_up_header_wrapper--element` with `justifyContent` matching slot name

**Logo**:
- CSS class: `gipper_logo`
- Source: CloudFront CDN, light mode only

---

## Notes

- `PublicLayout` is used by `LoginPage`, `ForgotPasswordPage`, `ResetPasswordPage` as page shells
- Sign-up flow screens (`EmailScreen`, `PasswordScreen`) compose `Background + Header + MainContent` directly without `PublicLayout` — they have their own `ToastProvider` provided by the module root
- The `BackgroundImage` variant is only used by `InvitedUserFlowWrapper`

---

## Related

**UI Features**: [[login-page-ui]], [[sign-up-flow-ui]], [[plans-page-ui]], [[payment-form-ui]]
**Technologies**: [[react]], [[aws-cloudfront]]
**Projects**: [[ac-module]]
