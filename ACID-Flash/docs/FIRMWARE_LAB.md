# Firmware Lab

Firmware Lab orchestrates the existing OTA payload and IMG inspectors, computes SHA-256, classifies supported and unsupported OTA operations, and compares inputs. It does not flash firmware. Delta operations requiring source images must be supplied with matching base images and pass the existing hash/extent validation. Optional `payload-dumper-go` is not bundled automatically; verify upstream license, release provenance and binary hash before use.

Upstream: https://github.com/xishang0128/payload-dumper-go

Optional `payload-dumper-go` integration supports read-only `list` output when the operator selects a local executable. It is not downloaded or bundled by ACID FLASH; verify its release origin, license and SHA-256 before use. Extraction is not exposed through this optional wrapper in 0.51.0.
