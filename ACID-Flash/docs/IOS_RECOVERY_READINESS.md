# iOS Recovery Readiness

The planner validates a local IPSW ZIP and BuildManifest.plist, extracts build and DeviceClass metadata, checks the requested product type and detects idevicerestore availability. This is a local readiness check only: it does not verify Apple's live signing status, bypass Activation Lock, or replace Apple's Recovery Assistant.
