# Licensed service-provider integrations

ACID FLASH 0.36.0 adds a provider catalogue and launcher for Octoplus FRP Tool, Chimera Tool and UnlockTool. The catalogue records public, high-level capabilities, operating modes, licensing prerequisites, release references and source links. It can launch a locally installed Windows EXE selected by the operator.

## Why this is a launcher, not a fake API

The public vendor material reviewed for this release describes model-specific procedures inside each vendor's own application, often backed by vendor accounts, server entitlements or credits. It does not provide a documented public API/SDK for ACID FLASH to submit those service operations directly. The provider catalogue therefore does not invent command-line switches, automate a vendor UI or claim it has performed an FRP/reset service. The operator completes and confirms the operation inside the vendor application, which remains responsible for model coverage, licensing and device authorization.

## Provider sources checked on 2026-12-22

- Octoplus FRP Tool 3.1.3, release notes dated 2026-12-10: https://octopusbox.com/eng/news/details/1107
- Chimera Tool official download / changelog page: https://chimeratool.com.cn/en/download
- UnlockTool vendor update channel: https://t.me/s/unlocktool_channel

These sources document high-level service coverage and vendor release announcements, not a reusable API contract. Model support changes frequently and must be checked in the vendor application before an operation.

## Future adapter contract

A direct connector may be added only when a provider publishes or grants a documented integration contract. It must expose provider identity, capability discovery, operation preflight, explicit user confirmation, operation ID/status polling and a redacted audit result. Credentials must remain in OS-protected storage and must never be copied into ACID FLASH logs/settings.

## Security and ownership

The provider catalogue is informational and opens external applications only. ACID FLASH does not implement a generic FRP bypass, remove Google accounts from locked unmanaged devices, bypass Activation Lock / Knox Guard / MDM / financing controls, or reproduce undocumented service procedures. Use official owner/administrator release paths or a vendor service performed under its own authorization and licence.
