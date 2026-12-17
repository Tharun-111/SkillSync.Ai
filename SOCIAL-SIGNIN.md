# Google and Microsoft sign-in: private pilot only
Both /#/login and /#/register show only providers that are fully configured.
Existing email/password login and signup remain separate. The public demo
has no social sign-in. The private pilot access code is still required.

Before enabling:
- Keep production data out of the pilot. Register separate test OAuth clients
  in Google Auth Platform (External, Testing, allowlisted testers) and
  Microsoft Entra App registrations. Use the owner's approved accounts and
  complete any consent or provider verification there. Never paste credentials
  in chat or commit them. No Gmail, Microsoft Graph, or offline access scopes
  are requested.
- Use Web callback URLs:
  `https://tharun-skillsync-private-test.onrender.com/api/auth/social/google/callback`
  and `https://tharun-skillsync-private-test.onrender.com/api/auth/social/microsoft/callback`.
- For Microsoft, default to personal accounts (`consumers`). For a work/school
  deployment, set `SKILLSYNC_MICROSOFT_TENANT` to the approved tenant GUID and
  use a single-tenant registration. Do not use the common authority.
- Set `SKILLSYNC_GOOGLE_CLIENT_ID` and `SKILLSYNC_GOOGLE_CLIENT_SECRET`, and/or
  `SKILLSYNC_MICROSOFT_CLIENT_ID` and `SKILLSYNC_MICROSOFT_CLIENT_SECRET` directly
  in the separate Render test service. After checking its gate and origins,
  set `SKILLSYNC_ENABLE_SOCIAL_AUTH=1`, redeploy the intended commit,
  then enter the pilot code again so the browser can return from the provider.
  No provider button appears when this flag or that provider's credentials
  are missing.
- Test first login, repeat login, denial, wrong state, signed-out access,
  session handoff and account separation with approved test identities before
  promoting this branch. OAuth users get a separate account even if a provider
  account happens to use a local user's email. Only the persistent
  provider/issuer/subject reference is kept, not provider email, name, tokens,
  or credentials. The app currently gives social accounts an internal alias.
- To disable, unset the feature flag and redeploy; email/password remains active.
