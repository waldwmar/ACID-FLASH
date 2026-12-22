# Sparse IMG Converter 0.7.0

The converter expands Android Sparse Images into raw image files on the PC.
It does not communicate with a connected Android device and does not flash or
write any phone partition.

## Supported chunks

- `CHUNK_TYPE_RAW`: writes the stored block bytes.
- `CHUNK_TYPE_FILL`: expands the four-byte fill pattern across the declared blocks.
- `CHUNK_TYPE_DONT_CARE`: emits zero bytes for the corresponding logical range.
- `CHUNK_TYPE_CRC32`: checks the cumulative CRC32 of all expanded bytes so far.

The converter validates the sparse file header, block size, chunk sizes, block
count, trailing data, optional whole-image CRC32, and the final output length.
It streams data in bounded chunks and computes SHA-256 while writing.

## Output and safety

The output is named `<source-name>.raw.img` in the selected directory. A
pre-existing output is not overwritten unless the user confirms it. The output
is built as a temporary file in the destination directory and replaces the
final path only after successful validation. The source image is never modified.

The default maximum expanded output is 64 GiB. This limit can be adjusted by
calling the core converter API with a different `max_output_size` value.

## Limitations

- The converter is for Android Sparse format version 1 only.
- It does not interpret filesystem structures or repair a damaged sparse image.
- `DONT_CARE` ranges are expanded as zeros; output can be much larger than input.
- It does not verify Android AVB signatures, boot image compatibility, ROM origin,
  or device-specific partition layout.
