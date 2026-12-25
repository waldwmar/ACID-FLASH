> Historical reference: this document describes the Service Center module introduced in 0.34.0. In 0.35.0 it was removed from the primary navigation and is not the active development focus. Current servicing priorities are documented in [REMOTE_OPERATIONS.md](REMOTE_OPERATIONS.md).

# Professional service, refurbishment and pawn-shop workflows

Research snapshot: 22 December 2026. This is a product-feature survey based on public vendor documentation. It is not a claim that ACID FLASH has integrations, licenses or certifications from the vendors below.

## What the commercial products emphasize

| Product / platform | Publicly documented workflow capabilities | What ACID FLASH can adopt |
|---|---|---|
| Phonecheck | Device identity capture, lock and carrier checks, 80+ point diagnostics, battery capacity, non-OEM parts detection, cellular test, data erasure, batch processing, cloud Device History Reports, open API and QR certification labels. | Intake record, repeatable test packs, device-history report, QR/label export, batch station workflow and optional API adapter. |
| NSYS Diagnostics | 60+ tests / 100+ defect types, OEM part checks, IMEI status (SIM-lock/MDM/finance), customizable workflow, certification reports, erasure, labels and watch testing. | Configurable inspection profiles, component authenticity status, grading, device-specific report and workflow templates. |
| M360 | 80+ diagnostics, device grading with photos/accessories/notes, report and CSV exports, work history, label designer, batch manager, client/device expenses, external test submission, blacklist/SIM-lock checks and API. | Local intake, photo-based cosmetic grade, cost/expense ledger, batch queues, CSV/report export and optional M360 API adapter. |
| RepairDesk / RepairQ | Repair tickets, multi-device jobs, pre/post photos, customer and device history, technician assignment, configurable statuses, repair workflows, quotes, warranties, customer approval/signatures, barcode tickets, parts, purchase orders, stock transfers, POS and notifications. | Work orders, checklists, stage transitions, parts and labour entries, warranty fields, customer approval record, labels and repair reports. |
| PawnMate / Lombard X / Bravo / Pawn Tracker | Multi-transaction counter, pawn/buy/sell/renewal/layaway, customer CRM, inventory, barcode/RFID, cash/shift records, contract lifecycle, item valuation, employee permissions, audit and reporting; some platforms provide police/compliance exports. | Device-only buyback/pawn intake, serialized device stock, duplicate IMEI prevention, pricing/condition history, multi-user roles and configurable exports. Do not copy jurisdiction-specific forms from US vendors into the Czech/EU product. |
| Blancco Certify / Blue | Certified erasure, diagnostics, signed certificates, post-erasure verification, policy workflows, centralized processing, audit trail and integrations with ITSM/ERP. | Track erasure jobs and certificates from a licensed engine; internal records must not be called an accredited erasure certificate. |
| GSMA Device Check | Query device history/status for lost, stolen, fraudulent, ownership or financial-claim flags. | Optional licensed screening connector with provider, query timestamp, reference, status and response provenance. |
| Octoplus / service-box products | Model-specific firmware, read/write/repair of low-level device areas, NVM/EEPROM workflows, diagnostics and supported-device lists. | Vendor/model compatibility matrix, firmware package validation, device logs and supported service procedures. Do not implement identity rewriting or security-lock bypass. |

## Main product patterns discovered

1. **Every device gets one durable identity record.** Capture manufacturer, exact model/variant, storage, serial, IMEI(s), OS/build, connectivity/lock flags, intake source and device photos once; reuse it in tickets, inventory, report and resale.
2. **Intake is a workflow, not a free-text note.** Use required fields, device photos, accessories, reported fault, owner/customer approval, duplicate-IMEI check and initial condition grade.
3. **Diagnostics are repeatable and evidence-backed.** A stable checklist has named tests, explicit pass/fail/not-tested outcomes, operator, timestamp, notes and evidence. Automated tests and human tests must be distinguished.
4. **Risk screening has provenance.** Blacklist, finance, carrier, MDM and activation results must name the provider, time, reference, result and limitations. A local syntax/IMEI check does not query stolen-device registries.
5. **Repair management ties time, parts and money to a ticket.** Use technician assignment, status transitions, estimates, approvals, parts/labour costs, before/after photos, quality control, warranty and handover.
6. **Buyback/refurb workflows need standard grades.** Record cosmetic grade, functional grade, missing accessories, component authenticity, repair cost, acquisition cost, target resale value and expected margin.
7. **High-volume operations use queues and batch controls.** USB multi-device stations, operator groups, labels/QR, reusable profiles, bulk exports and audit-friendly work history are common differentiators.
8. **Erasure is a separately evidenced job.** Factory reset, app deletion and local formatting are not equivalent to a certified sanitization process. Use a licensed and validated engine for certificate-bearing erasure.

## ACID FLASH implementation plan

### v0.34.0 — delivered in this branch
- Local Service Center intake for repair, buyback, trade-in, pawn-device intake and inspection.
- 35-point phone checklist with per-check result and note.
- IMEI Luhn validation, duplicate serial/IMEI warning, technician assignment and ticket status graph.
- Cosmetic grade, repair labour/parts cost lines, attachments with SHA-256 and append-only audit events.
- External-risk evidence log for GSMA / Phonecheck / M360 / NSYS results, with provider and reference. No result is fabricated when API credentials are absent.
- Printable HTML inspection report explicitly labelled as an internal ACID FLASH report, not a third-party certification.

### v0.35.x — automated test packs
- Introduce manufacturer/model-aware diagnostic profiles.
- Read-only automated probes for battery, storage, OS build, boot state, sensor inventory, connection state and ADB/Fastboot support.
- An on-device interactive companion or browser test page for touch-grid, dead-pixel, speaker/mic loopback, camera and sensor tests requiring human action.
- Preserve the distinction `AUTO_PASS`, `MANUAL_PASS`, `FAIL`, `NOT_TESTED`, `NOT_APPLICABLE` and evidence capture.

### v0.36.x — parts and serialized inventory
- Part catalogue / SKU, suppliers, purchase orders, goods received, stock counts, low-stock alerts and transfers.
- Link each consumed part to a repair ticket; calculate actual cost, sale price, margin and warranty/return window.
- QR/Code128 label printing for device, ticket and parts.

### v0.37.x — external screening connectors
- Add an adapter interface for GSMA Device Check, M360 API and Phonecheck/NSYS where supported by the vendor's current commercial account.
- Store API secrets in Windows Credential Manager, never in the SQLite database or source tree.
- Persist provider response, check timestamp, reference, request quota and provider error; allow operator review when a service is unavailable.
- Do not display `CLEAR` unless the provider actually returned it; distinguish not queried, inconclusive, unavailable and flagged.

### v0.38.x — refurbishment and certification flow
- Batch intake, workstations, operator accounts, reusable test profiles and queue routing.
- Signed report hashes, QR-coded internal inspection labels and customer-visible reports.
- Optional import/integration with a licensed erasure provider. Keep erasure certificates separate from ACID FLASH inspection reports.

### v0.39.x — pawn / buyback operations
- Device-only buy/sell/trade-in records, seller declaration/consent, appraisal evidence, purchase cost, valuation range, stock state and inventory aging.
- Later, evaluate a separate regulated pawn-contract module only after Czech legal and accounting requirements are reviewed. U.S. interest-rate tables, ATF forms and U.S. police-report interfaces must not be reused as Czech compliance logic.

## Current limitations of v0.34.0

- The Service Center database is local to one Windows user profile and is not yet a multi-workstation synchronized database.
- The first version records externally obtained IMEI/finance/MDM results but does not yet call paid vendor APIs.
- Diagnostics checklist items are operator-entered; only device identity can be prefilled from an attached ADB/Fastboot device in this release.
- A generated HTML report is an internal inspection record, not an independent certification, a clean-title confirmation or proof of secure data erasure.
- Customer contact fields are ordinary local application data. Limit collection to what the shop needs and protect the Windows user profile; avoid storing full identity-document scans or unnecessary sensitive data.

## Public vendor references

- Phonecheck features: https://www.phonecheck.com/features
- Phonecheck certification / report: https://www.phonecheck.com/device-certification
- Phonecheck buyback workflow: https://www.phonecheck.com/industries/buyback
- NSYS Diagnostics: https://nsysgroup.com/products/nsys-diagnostics/
- M360 features: https://m360soft.com/en/features
- M360 diagnostics: https://m360soft.com/en
- M360 pricing / API access: https://m360soft.com/en/pricing/monthly
- RepairDesk phone-repair workflow: https://www.repairdesk.co/cell-phone-repair-shop-software/
- RepairDesk ticketing: https://www.repairdesk.co/features/repair-ticket-management-software/
- RepairDesk inventory: https://www.repairdesk.co/features/inventory-management-software/
- RepairQ workflow: https://www.repairq.io/products/repair-q/
- PawnMate features: https://www.pawnmate.com/features
- Lombard X (European pawnshop platform): https://lombardx.com/
- Bravo pawn software: https://www.bravostoresystems.com/point-of-sale-for-pawnbrokers
- Pawn Tracker: https://www.pawntracker.com/software-for-pawn-shops.php
- Blancco mobile processing: https://blancco.com/solution/mobile-processors/
- Blancco pricing / certified workflows: https://blancco.com/blancco-cost-bundles-pricing/
- GSMA Device Check: https://www.gsmaservices.com/device-services/device-check/
- Octoplus features: https://octoplusbox.com/en/features/features/
