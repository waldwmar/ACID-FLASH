# USB Lab

USB Lab extends existing Windows PnP inspection with a bounded ADB push/pull test. Test files are random, capped at 8 MiB, transferred to a unique `/data/local/tmp` path and removed after use. SHA-256 equality is checked. Throughput includes ADB, host and device storage; it is not a physical USB link-speed measurement. USB-PD voltage/current are shown only when supported hardware exposes them.
