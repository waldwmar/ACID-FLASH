# Firmware Manager

Firmware Manager builds a read-only local catalogue from a folder selected by the user.

## Supported files

- ZIP, 7Z, TAR, TAR.GZ and TGZ firmware archives
- Android `.img` partition images
- files named `payload.bin`

The scanner skips symbolic links, common development/cache folders, unsupported file types and files it cannot read. It does not move, extract, modify or delete source files. SHA-256 is streamed in fixed-size chunks. The catalogue can be exported to CSV.

Double-clicking a catalogue row or selecting **Otevřít v analyzátoru** opens the selected item in the existing ROM Inspector, IMG Analyzer or Payload Dumper.

## Limits

- This is a local file catalogue, not a firmware download service.
- It does not guarantee that firmware is genuine, signed, current or compatible with a specific phone.
- A matching filename or SHA-256 value is an integrity identifier, not proof of authenticity.
- Large files can take a while to hash; scanning runs in a background worker.
- The scanner stops if more than 5,000 supported files are found.
