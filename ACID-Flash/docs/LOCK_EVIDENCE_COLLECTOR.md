# Read-only Lock Evidence Collector (0.55.0)

Lock Service Center now has an optional live evidence collector for a selected ADB or Fastboot device. It runs only a fixed allowlist:

- ADB: four individual `getprop` reads (`ro.boot.flash.locked`, `ro.boot.vbmeta.device_state`, `ro.boot.verifiedbootstate`, `ro.frp.pst`) and `dumpsys device_policy`.
- Fastboot: `getvar unlocked`, `getvar secure`, and `getvar product`.

The collector does not use a shell, `getvar all`, reset/erase/flash/reboot commands, account operations, or credential access. Outputs are capped and common identifiers/secrets are redacted before display. The operator must attest authorization before starting collection.

OEM implementations vary. Missing or contradictory properties are not proof that a lock is absent. `dumpsys device_policy` may expose organization-specific information; inspect output before sharing. The collector does not remove FRP, Activation Lock, MDM/Knox, finance restrictions, or carrier locks. Use the original account owner, organization administrator, OEM, or carrier for authorized release.
