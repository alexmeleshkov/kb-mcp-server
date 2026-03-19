# Onboarding UI

**Category**: Interface
**Related Projects**: [[ac-module]]
**uses**: [[react]]
**Backend Features**: [[onboarding-flow]]

---

## Overview

3-screen brand setup UI shown immediately after registration. Screens: logo upload (file drop zone), AI background removal (before/after selection cards), and 5-slot color picker with hex value display. All screens share the `CommonSubflowWrapper` layout and `Progressbar` at the top.

**Key characteristics**:
- Logo screen: hidden file input behind styled click area; accepts `.png`, `.jpg`, `.jpeg` only
- RemoveBG screen: two `SignUpLogoCard` components side by side for original vs. background-removed logo selection
- Colors screen: 5 fixed containers using a singleton `window.$picker` (`uiModule/ColorPicker`)
- `PreloaderForContainers` overlay shown over logo/color containers during loading states
- All screens use `CommonSubflowWrapper` with `title`, `description`, and `topAddon` (Progressbar) props

---

## Layout Structure

### Visual Arrangement (Logo Screen)

```
┌─────────────────────────────────────────┐
│  [CommonSubflowWrapper]                 │
│    topAddon: Progressbar (Step X/Y)     │
│    title: "Upload your logo"            │
│    description: auto-apply explanation  │
│  ┌───────────────────────────────────┐  │
│  │  [Upload zone / logo preview]    │  │
│  │  Click to upload  (Upload icon)  │  │
│  └───────────────────────────────────┘  │
│  "Don't have logo handy?" text          │
│  [ Continue ]  (disabled until upload) │
│  [ Upload a different logo ] (outlined) │
│  [ Skip ] (subtle)                      │
└─────────────────────────────────────────┘
```

### Visual Arrangement (Colors Screen)

```
┌─────────────────────────────────────────┐
│  [CommonSubflowWrapper]                 │
│    Progressbar                          │
│  ┌──┐ ┌──┐ ┌──┐ ┌──┐ ┌──┐             │
│  │C1│ │C2│ │C3│ │C4│ │C5│  color slots │
│  └──┘ └──┘ └──┘ └──┘ └──┘             │
│  [←]  [ Continue ]  [ Skip ]           │
└─────────────────────────────────────────┘
```

---

## Visual Elements

### Logo Screen (`Logo.jsx`)

**Upload zone**:
- File input hidden behind styled div; `accept=".png, .jpg, .jpeg, image/jpeg, image/png, image/jpg"`
- When no file: shows `Upload` icon + "Click to upload" text
- When file selected: shows background-image preview via inline `style={{ backgroundImage: url(src) }}`
- Input disabled when `src !== null || isLoading` (prevents re-upload while showing preview)
- `resetInputFile(input)` clears input value after selection to allow re-selecting same file

**Buttons** (rendered conditionally):
- "Continue": disabled until `src` is set
- "Upload a different logo": only shown when `src` is set (calls `remove()`)
- "Skip": always shown when not loading

### RemoveBG Screen (`RemoveBG.jsx`)

**Two-card layout**:
- `SignUpLogoCard` from `uiModule` — shows image with label, selection border on `isSelected`
- Card 1: original logo (frozen via `originalSrcRef.current` — useRef prevents re-render flicker)
- Card 2: background-removed version (base64 from `BGRemover.imgB64`)
- Default selection: `'removed'` — pre-selects the AI-removed version

**Auto-redirect**: `useEffect` watches `removedBGSrc` — if `null`, calls `handleImageLoadingError()` which skips to colors screen.

**Save/revert**: "Continue" calls `save()` if selected=`'removed'`, `revert()` if selected=`'original'`.

### Colors Screen (`Colors.jsx`)

**5 containers**: Fixed keys `container1`-`container5`. Each container:
- Empty state: shows `Plus` icon with `var(--disabled_filled_button_icons)` color
- Filled state: colored box + hex value text + `Pencil` edit icon
- Duplicate state: CSS class `duplicate` on the colored box
- Click: triggers `showColorPicker(containerKey, target.closest('.color-picker'), container.hex)`

**Color picker**: `window.$picker = new ColorPicker()` (singleton). Uses `colorRef.pickerSaveAction`, `colorRef.pickerCancelAction`, `colorRef.pickerChangedAction` duck-typing pattern on the DOM element.

**Title/description** adapts dynamically:
- Logo skipped or all colors removed: "Add your brand colors" / "Saving these colors will help..."
- Logo uploaded with colors: "Save your brand colors" / "We pulled these colors directly from your logo!"

**Navigation**: Back arrow (`IconButton icon="ArrowLeft"`) clears containers and calls `goBack()`.

---

## Responsive Behavior

Desktop and mobile share the same layout. The color containers are row-displayed (5 equal-width slots). No documented breakpoints — layout relies on the parent container width.

---

## User Flows

### Logo Upload

1. Click upload zone → file picker opens
2. Select file → validated for type (png/jpg/jpeg) → if invalid, toast warning, input reset
3. Valid file: `onUpload({ file, type })` → `logoSetup.setLocalLogo(file)` → preview shown
4. Click "Continue" → `logoSetup.upload()` → S3 upload → background removal check → next screen

### Background Removal

1. Two cards shown: original and AI-removed
2. "Removed" pre-selected by default
3. User can switch selection
4. Click "Continue" → `save()` (uses removed) or `revert()` (uses original) → Colors screen

### Color Saving

1. Colors pre-populated from logo extraction (up to 5)
2. User can click any slot to open color picker, edit, or leave as-is
3. Duplicate detection: red border on duplicates, toast error blocks save
4. "Continue": saves logo to API + bulk-saves colors → exits onboarding

---

## Integration Points

**Backend Features Used**:
- [[onboarding-flow]] — all S3 uploads, color extraction, and API saves are in the backend feature

**Technologies**:
- [[react]] — components
- [[aws-s3]] — logo upload (via `useDefaultLogoSetup`)

**Data Flow**:
- Input: `logoSetup.src`, `BGRemover.imgB64`, `extractedColors.list`
- Display: rendered via props passed from `OnboardingFlow` orchestrator
- Output: user selections trigger `save()`/`revert()`/`goNext()` callbacks

---

## Component Hierarchy

```
OnboardingFlow
└── screens[screensStepper.step]
    ├── Logo (screen 0)
    │   └── CommonSubflowWrapper
    │       ├── Progressbar (topAddon)
    │       ├── upload zone (styled div + hidden input)
    │       └── Button group
    ├── RemoveBG (screen 1)
    │   └── CommonSubflowWrapper
    │       ├── Progressbar
    │       ├── SignUpLogoCard (original)
    │       ├── SignUpLogoCard (removed)
    │       └── Button group
    └── Colors (screen 2)
        └── CommonSubflowWrapper
            ├── Progressbar
            ├── 5x color container divs
            └── IconButton (back) + Button (continue/skip)
```

---

## Visual Design Patterns

**Color Usage**:
- Empty container plus icon: `var(--disabled_filled_button_icons)`
- Duplicate container: `duplicate` CSS class (border highlight)
- Progressbar completed: `completed` class

**Visual Effects**:
- `PreloaderForContainers`: overlay spinner during loading; positioned absolutely within container

---

## Related

**UI Features**: [[sign-up-flow-ui]], [[public-layout]]
**Backend Features**: [[onboarding-flow]]
**Technologies**: [[react]], [[aws-s3]]
**Projects**: [[ac-module]]
