# IMG Analyzer 0.7.0

Read-only image inspection recognizes common Android image types and validates
Android Sparse Image version 1 chunk structure. The companion Sparse IMG
Converter can expand valid sparse images to raw `.img` files on the PC.

Conversion supports RAW, FILL, DONT_CARE, and CRC32 chunks, validates optional
CRC32 checksums, and computes output SHA-256. It does not modify the source or
write to a connected device. It is not a filesystem repair tool or full AVB,
boot-image, or device-compatibility validator.
