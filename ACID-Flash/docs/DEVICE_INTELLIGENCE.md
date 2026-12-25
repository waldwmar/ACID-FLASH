# Device Intelligence

Device Intelligence aggregates existing DeviceService and DeviceHealthMonitor output into a timestamped report. Each fact carries its source and confidence label. Values read from Android properties or `dumpsys` are system-reported values, not independent laboratory measurements. Missing permissions or unavailable commands are reported as unavailable rather than guessed.
