# Scientific document and dataset ingestion

The `ScientificIngestor` accepts bytes only. It does not fetch URLs or grant permission to reuse content. The caller must first acquire bytes through an authorized source-policy path and pass provenance fields into the ingestor.

## Supported formats

- CSV and TSV: UTF-8/UTF-8 BOM, strict CSV parser, required unique headers, bounded rows.
- JSON: UTF-8/UTF-8 BOM, bounded nesting/node count, rejects non-finite numbers and duplicate object keys.
- XML/RDF/Atom/XSD: UTF-8 only, rejects DTD/entity declarations, bounded characters, nodes and depth.
- ZIP: bounded entry count, per-member and total uncompressed bytes, compression ratio, rejects traversal, absolute paths, ambiguous path components, symlinks, encrypted entries, duplicate names, nested archives and unsupported member types. Members are read in memory and are never extracted to the filesystem.
- PDF: signature validation and optional `pypdf` text extraction via the `documents` extra (`pip install .[documents]`). Page and extracted-text caps apply.

## Provenance and statuses

Successful parses produce a SHA-256 manifest with input length, media type, parser, record count and caller-supplied source provenance. A provider's license label is recorded only as a claim; it is not authorization. Non-success results are explicit: unsupported, rejected, too large, parse error or missing optional dependency.

## Security boundary

This is bounded parsing, not a hardened multi-tenant parser sandbox. PDF and XML parsing still execute inside the calling process; deployments processing hostile public inputs must isolate parser workers at the OS/container level with memory, CPU, filesystem and network restrictions before treating this as a production hostile-file boundary. The ingestor itself does not create that OS isolation. It does not perform malware scanning, PDF content disarm/reconstruction, OCR, table reconstruction, formula evaluation or scientific semantic validation. CSV cells are returned as data and are never evaluated.

## Verification

The regression suite exercises malformed data, DTD/entity rejection, duplicate JSON keys, path traversal, archive limits, high compression ratios, unsupported members and provenance. GitHub Actions is the authoritative test execution for this repository; no CI result is claimed until the exact head has a completed run.
