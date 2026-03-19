# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Lazy-Loaded Modal with MobX modalStore Trigger

**Category**: Architecture
**Location**: `src/global_components/SubscriptionsContent/SubscriptionsContent.jsx`, `src/pages/SubscriptionsPage/components/CompletePurchaseModal/CompletePurchaseModal.jsx`
**Description**: The `CompletePurchaseModal` is lazy-loaded using `React.lazy` and only mounted when `modalStore.modalProps.notification` is truthy. The parent page listens to `modalStore` reactively via `observer()`. This means the modal's JavaScript bundle is not fetched until the user triggers the PO purchase flow, and the modal is unmounted when the store resets.

`modalStore.updateModalProps()` sets the content dynamically (header, text, CTA labels) so the same modal component can be reused for different confirmation scenarios without creating multiple modal components.

```javascript
// SubscriptionsContent.jsx — lazy import at module level, conditional mount
const CompletePurchaseModalLazy = React.lazy(() =>
  import('../../pages/SubscriptionsPage/components/CompletePurchaseModal/CompletePurchaseModal')
);

export const SubscriptionsContent = observer(({ onPurchaseDone }) => {
  const { modalProps } = modalStore;  // reactive — re-renders when store changes

  const handleContinuePurchase = () => {
    modalStore.updateModalProps({
      notification: 'purchase_modal',
      header:       'Thank you for confirming your PO purchase request!',
      text:         'Our team will email you ASAP ...',
      acceptBtnText: 'Close',
      onPurchaseDone,
    });
  };

  return (
    <MainContent>
      {/* ... payment UI ... */}
      <React.Suspense fallback={<div />}>
        {modalProps.notification && <CompletePurchaseModalLazy />}
      </React.Suspense>
    </MainContent>
  );
});

// CompletePurchaseModal.jsx — reads from store, self-contained
const CompletePurchaseModal = observer(() => {
  const modalProps = modalStore.modalProps;
  if (!modalProps.notification) return null;

  const handleClose = async () => {
    // ... save data, navigate
    modalStore.resetModalProps();
  };

  return <InfoModalWithLink title={modalProps.header} text={modalProps.text} onClose={handleClose} />;
});
```

**Reuse potential**: Any application that uses MobX and needs confirmation modals triggered from deeply nested action handlers without prop-drilling. The pattern avoids mounting modal trees until they are needed and keeps modal content configurable at call time.

---
