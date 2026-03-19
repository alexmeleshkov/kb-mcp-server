# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Three-Zone Header Layout with Slot Props

**Category**: Architecture
**Location**: `src/global_components/Header/Header.jsx`, `src/global_components/pageLayouts/PublicLayout/PublicLayout.jsx`
**Description**: The `Header` component renders three slots — `left`, `center`, and `right` — using an array map over position names. Each slot is a `props[position]` value, so callers compose the header by passing JSX as prop values. The layout uses `justifyContent: position` as an inline style, aligning left content to the start, center content to the middle, and right content to the end.

This pattern replaces separate `LeftHeader`, `CenterHeader`, `RightHeader` child-component compositions with a concise prop-based API. Callers pass `<GipperLogo />` or `<GoBackButton />` directly without understanding slot mechanics.

```javascript
// src/global_components/Header/Header.jsx
export const Header = (props) => {
  return (
    <div className="sign_up_header_wrapper">
      {['left', 'center', 'right'].map((position) => (
        <div
          key={position}
          style={{ justifyContent: position }}
          className={`sign_up_header_wrapper--element ${props[position] === 'left' ? 'left' : ''}`}
        >
          {props[position]}
        </div>
      ))}
    </div>
  );
};

// Caller examples from various pages
<Header center={<GipperLogo />} />
<Header left={<GoBackButton action={handleClickBackLink} text="Back to plans" />} center={<GipperLogo />} />
<Header center={<><WsLogo /><GipperLogo /></>} />

// CommonSubflowWrapper.jsx — composing the full page shell
export const CommonSubflowWrapper = ({ title, description, children, topAddon = null }) => (
  <Background>
    <Header left={<GipperLogo />} />
    {topAddon}
    <MainContent>
      <SubflowHead title={title} description={description} />
      {children}
    </MainContent>
  </Background>
);
```

**Reuse potential**: Any page shell that needs a flexible three-column header without fixed left/right content. The slot-prop approach is especially useful in a module federation context where different page contexts need different header content (logo only, back button + logo, dual logos for invite flows).

---
