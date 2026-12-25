# ADB mDNS Health Check (v0.52.0)

## What the check reads

The **Rychlá kontrola zdraví** action collects:

1. `adb server-status` fields for version, mDNS enabled state and backend;
2. `adb mdns check` output;
3. parsed entries from `adb mdns services`;
4. counts for `_adb-tls-connect._tcp` and `_adb-tls-pairing._tcp` services.

The report distinguishes TLS connection services from pairing services. A pairing service is not treated as a connect endpoint. It also indicates disabled/unknown mDNS state, missing connect services and mDNS subcommand errors.

## Explicit operations remain separate

Health checking is read-only. It does not start/kill/restart the ADB server, pair a device, connect to a discovered endpoint or reconnect an offline device. Those actions remain separate, visible operator commands.

mDNS rows can expose LAN hostnames and IP addresses. Review the report before sharing it.

## Technical basis

See [Android Debug Bridge documentation](https://developer.android.com/tools/adb), including mDNS backend and wireless debugging sections.
