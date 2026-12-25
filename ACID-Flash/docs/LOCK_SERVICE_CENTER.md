# Lock Service Center (0.53.0)

## Purpose

Lock Service Center classifies evidence supplied by an authorized technician and creates a service report. It does not attempt to remove or bypass authentication or management controls.

## Supported diagnostics

- Android Factory Reset Protection (FRP) indicators.
- Apple Activation Lock indicators.
- Android Enterprise Device Owner/Profile Owner, MDM and Knox enrollment indicators.
- Finance/enterprise restriction indicators.
- Carrier/SIM/network personalization indicators.
- Fastboot bootloader lock-state indicators.

The parser is heuristic. A missing indicator is not proof that a lock is absent. OEM output varies by model, region and firmware. Confidence is intentionally conservative.

## Authorized resolution paths

| Finding | Supported route |
|---|---|
| FRP | Original Google account recovery; OEM/authorized service with proof of ownership |
| Activation Lock | Previous owner removes device from Apple Account; Apple support with valid proof of purchase |
| MDM / Knox | Organization administrator releases the device from management/enrollment |
| Finance restriction | Finance provider or organization confirms release |
| SIM/network lock | Original carrier supplies official unlock or confirms IMEI eligibility |
| Bootloader | Exact-model OEM-supported unlock procedure; warn about data wipe |

## Explicit non-goals

No FRP bypass, Google account bypass, Activation Lock bypass, MDM/Knox removal without administrator authorization, finance-lock defeat, credential/token manipulation, exploit chains or hidden service-mode bypasses.

## Use

1. Select the device or enter a device label.
2. Paste a relevant ADB/Fastboot/service diagnostic excerpt. Remove personal data, IMEI, serial numbers, passwords and tokens first.
3. Attest that the service case is authorized.
4. Run analysis and export the JSON service record.

The authorization checkbox is a local audit attestation, not remote verification of ownership or permission.
