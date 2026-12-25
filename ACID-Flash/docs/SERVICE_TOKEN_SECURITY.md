# Service Token Center

ACID FLASH 0.51.0 supports token lifecycle automation only for documented, authorized provider integrations. Secrets are stored in the operating-system credential store; if a secure backend is unavailable, persistent storage is disabled. Settings JSON and application logs must never contain access tokens, refresh tokens, service-account private keys, passwords, or raw authorization headers.

The first adapter wraps the existing Google Android Management client and its `google-auth` refresh flow. It does not duplicate OAuth or assume that a vendor APK exposes a supported API. CROM ServiceUnlock, Octoplus, Chimera and UnlockTool remain external-app-only until the provider supplies an integration contract.

Operations that may incur credits or change a device require a preflight, a cost/impact preview, and explicit confirmation. A timeout after a non-idempotent request must be resolved by checking the provider's operation status; the client must not blindly retry.

References: Google OAuth 2.0 best practices, https://developers.google.com/identity/protocols/oauth2/resources/best-practices
