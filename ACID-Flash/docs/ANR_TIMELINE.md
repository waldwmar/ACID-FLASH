# Bugreport ANR Timeline (v0.52.0)

## Extracted evidence

Bugreport Inspector now builds a bounded ANR timeline from explicit report evidence:

- event-log `am_anr: [...]` records;
- ActivityManager `ANR in <package>` blocks;
- PID and Reason fields within the ANR block;
- process stack blocks marked with a PID and `Cmd line`.

Nearby duplicate `am_anr` and `ANR in` presentations are merged when the package/PID match and the source positions are close. The ActivityManager Reason line is preferred when available. Stack excerpts are associated by exact PID. When the ANR PID is absent, package-only association is accepted only if exactly one candidate stack exists for that package. Ambiguous associations are left empty.

## Interpretation

The event timestamp, package, PID and reason are evidence, not proof of cause. A stack is a snapshot from a time around the report and may not be the root cause. The UI intentionally does not rank a stack as guilty or infer a causal chain.

The extractor is bounded to 500 ANR events and 10 lines from the selected stack excerpt. The original bugreport ZIP is inspected offline; entries are not extracted to disk or executed.

## Technical basis

AOSP documents searching bugreports for `am_anr`, `ANR in`, PID and stack information. See [AOSP: Read bug reports](https://source.android.com/docs/core/tests/debug/read-bug-reports).
