# Patterns: Accounts Module (ac-module)

Source: `docs/to scan/ac-module`
Scanned: 2026-03-18

## Invite-Based Sign-Up with URL Parameter Validation and Error State

**Category**: Architecture
**Location**: `src/pages/SignUpFlowsPage/flows/Invited/InvitedUserFlowWrapper.jsx`, `src/Hooks/useGetInvite.jsx`
**Description**: The invited user flow reads an `invite_id` URL parameter on mount, fetches the invite record from the API, and renders one of three states: loading (null content), invalid invite (`<InvalidInvite />`), or valid invite (password + info screens). A local `useRedirectIfNoParam` guard navigates to `/` if the invite ID is absent, preventing a broken state.

`useGetInvite` is a generic data-fetch hook that abstracts the invite API call. It returns the invite data spread flat (`{ ...inviteData, ...inviteData?.data }`) so callers can access `invite.user`, `invite.workspace`, `invite.sender` directly without nested access.

The flow pre-populates the info screen's `organization_type` from `invite.workspace.organization_type`, so invited users don't need to re-declare their organization's type.

```javascript
// src/Hooks/useGetInvite.jsx
export const useGetInvite = (inviteId, { onError } = {}) => {
  const [inviteData, setInviteData] = useState(null);
  const [isLoading,  setIsLoading]  = useState(true);
  const [error,      setError]      = useState();

  useEffect(() => {
    if (!inviteId) { console.error(`[useGetInvite], inviteId is required`); return; }
    const get = async () => {
      setIsLoading(true);
      try {
        setInviteData(await fetcher(`${URL}/${inviteId}`));
      } catch (error) {
        const msg = `Error: ${error.statusText}`;
        setError(msg);
        onError && onError(msg);
      } finally { setIsLoading(false); }
    };
    get();
  }, [inviteId]);

  return { ...inviteData, ...(inviteData?.data || {}), error, isLoading, inviteId };
};

// InvitedUserFlowWrapper.jsx — three-state conditional render
const inviteId = getUrlParam('invite_id');
export const InvitedUserFlowWrapper = ({ toastError, onSignUpDone }) => {
  const stepper = useStepper(0, 1);
  const invite  = useGetInvite(inviteId, { onError: toastError.set });
  useRedirectIfNoParam(inviteId, '/');

  let content = <InvalidInvite />;
  if (invite.isLoading) content = null;
  else if (invite.success) {
    content = [
      <InvitedPasswordScreen stepper={stepper} form={form} subtitle={<InviteSubtitle sender={invite.sender} ws={invite.workspace} />} />,
      <InvitedInfoScreen password={form.password.value} invite={invite} />,
    ][stepper.step];
  }

  return <BackgroundImage>{content}</BackgroundImage>;
};
```

**Reuse potential**: Any feature that requires token-based or ID-based pre-authentication flows — workspace invitations, referral links, SSO redirects. The three-state (loading/error/success) conditional render pattern is a clean standard for async-gated flows.

---
