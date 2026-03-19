# Invite-Based Signup

**uses**: [[react]], [[react-router-dom]]

---

## Overview

Workspace invitation flow where a new user joins an existing workspace. The invite ID is read from the `invite_id` URL query parameter. The flow fetches invite data (including workspace name, logo, and inviting user info), then guides the invited user through 2 screens: password creation and profile info. If no `invite_id` is present, the user is redirected to `/`.

**Key characteristics**:
- `invite_id` read at module level via `getUrlParam('invite_id')` — not reactive to URL changes
- Invite data fetched from `/api/v*/invites/{invite_id}` on mount
- If invite fetch fails, shows `InvalidInvite` component instead of the form
- Workspace logo displayed in header alongside Gipper logo (joined with `Clear` icon)
- Workspace logo URL: `https://{VITE_AWS_BUCKET_NAME}.s3.amazonaws.com/{logo.s3_key}.{logo.format_type}` wrapped in `secureURL()`
- Stepper: `useStepper(0, 1)` — 2 screens (index 0 = password, index 1 = info)

---

## File Structure

```
src/
  pages/SignUpFlowsPage/flows/Invited/
    InvitedUserFlowWrapper.jsx             # Main flow: validates invite, renders screens
    Screens/
      InvitedPassword/
        InvitedPassword.jsx                # Step 0: password screen with invite subtitle
        InvitedPassword.scss
      InvitedInfo/
        InvitedInfo.jsx                    # Step 1: profile info + sign_up API call
  Hooks/
    useGetInvite.jsx                       # Fetches invite data by ID
  components/
    InviteSubtitle/InviteSubtitle.jsx      # Shows "invited by X to join Y workspace"
    InvalidInvite/InvalidInvite.jsx        # Error state when invite not found/invalid
```

---

## Implementation Patterns

### 1. InvitedUserFlowWrapper (`InvitedUserFlowWrapper.jsx`)

**Guard**: `useRedirectIfNoParam(inviteId, '/')` — navigates to `/` if `invite_id` query param missing. Runs on mount.

**Invite loading states**:
- `invite.isLoading` → renders `null` (blank screen)
- `invite.success` → renders header + current screen
- Default → renders `InvalidInvite` component

**Header**: `left` slot is empty, `center` slot shows `<WsLogo /><GipperLogo />`. `WsLogo` renders workspace logo + `Clear` icon only if workspace logo S3 URL is available.

**Layout**: Uses `BackgroundImage` component (not the standard `Background`), which uses a different background style.

**Form**: Password field only: `minLength: 8`, `maxSpacesInString: 1` via `libModule/useForm`.

### 2. useGetInvite (`Hooks/useGetInvite.jsx`)

**API endpoint**: `GET https://{VITE_API_SERVER}/api/{VITE_API_VERSION}/invites/{inviteId}`

**Returns**:
```js
{
  ...inviteData,         // top-level fields from API response
  ...inviteData?.data,   // nested data object fields (flattened)
  error,
  isLoading,
  inviteId,
}
```
Spreads both top-level and `data` sub-object — gives access to `invite.user`, `invite.sender`, `invite.workspace`, `invite.success`.

**Error handling**: Sets `error` state, calls `onError(msg)` callback, error message format: `"Error: ${error.statusText}"`.

---

## Dependencies

**libModule remotes**:
- `secureURL` — ensures S3 logo URLs use HTTPS
- `useForm` — password field validation
- `getENV` — VITE_API_SERVER, VITE_API_VERSION, VITE_AWS_BUCKET_NAME
- `fetcher` — unauthenticated HTTP

---

## Integration Points

**InvitedInfo screen**: Submits collected profile data + password to `/api/v*/users/sign_up` (same endpoint as free registration). The invite_id is included in the request so the backend can associate the new user with the workspace.

**Analytics**: `useTrackSignUpEvents(invite.user?.email)` — tracks events using the invited user's email from the invite response.

---

## ac-module Implementation

`InvitedUserFlowWrapper` is rendered when `getFlowInfo().name === 'invited'` in `SignUpFlowsPage`. The `invite_id` param is captured at module evaluation time (not inside a hook), so it is read once on page load. The invited user bypasses the email screen — their email comes from the invite data.

---

## Related

**Features**: [[user-registration]], [[stepper-navigation]]
**UI Features**: [[sign-up-flow-ui]], [[public-layout]]
**Technologies**: [[react]], [[react-router-dom]]
**Projects**: [[ac-module]]
