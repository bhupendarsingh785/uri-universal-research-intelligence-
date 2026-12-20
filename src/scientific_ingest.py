"""Bounded, non-executing ingestion for scientific documents and datasets.

This module parses bytes already acquired through an authorized transport.
It never fetches URLs, extracts archives to disk, executes embedded content,
or treats provider license labels as permission.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import stat
import zipfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any
from xml.etree import ElementTree


class IngestionStatus(StrEnum):
    SUCCESS = "success"
    UNSUPPORTED = "unsupported"
    REJECTED = "rejected"
    TOO_LARGE = "too_large"
    PARSE_ERROR = "parse_error"
    DEPENDENCY_MISSING = "dependency_missing"


@dataclass(frozen=True, slots=True)
class IngestionLimits:
    max_input_bytes: int = 20_000_000
    max_text_chars: int = 5_000_000
    max_records: int = 100_000
    max_columns: int = 2_000
    max_field_chars: int = 1_000_000
    max_json_depth: int = 64
    max_xml_nodes: int = 250_000
    max_xml_depth: int = 128
    max_archive_entries: int = 500
    max_archive_total_uncompressed: int = 50_000_000
    max_archive_member_bytes: int = 10_000_000
    max_compression_ratio: float = 100.0
    max_pdf_pages: int = 2_000

    def __post_init__(self) -> None:
        for name in (
            "max_input_bytes", "max_text_chars", "max_records", "max_columns", "max_field_chars", "max_json_depth",
            "max_xml_nodes", "max_xml_depth", "max_archive_entries",
            "max_archive_total_uncompressed", "max_archive_member_bytes", "max_pdf_pages",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if (isinstance(self.max_compression_ratio, bool)
                or not isinstance(self.max_compression_ratio, (int, float))
                or not math.isfinite(self.max_compression_ratio)
                or self.max_compression_ratio < 1):
            raise ValueError("max_compression_ratio must be finite and at least 1")


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    sha256: str
    byte_length: int
    media_type: str
    parser: str
    record_count: int
    source_url: str | None = None
    source_id: str | None = None
    license_claim: str | None = None
    permission_policy_id: str | None = None


@dataclass(frozen=True, slots=True)
class IngestionResult:
    status: IngestionStatus
    manifest: DatasetManifest | None = None
    text: str | None = None
    records: tuple[Any, ...] = ()
    children: tuple["IngestionResult", ...] = ()
    detail: str | None = None


class ScientificIngestor:
    """Parse a small allow-list of scientific formats under explicit resource caps."""

    def __init__(self, limits: IngestionLimits | None = None) -> None:
        self.limits = limits or IngestionLimits()

    def ingest(
        self,
        payload: bytes,
        filename: str,
        *,
        source_url: str | None = None,
        source_id: str | None = None,
        license_claim: str | None = None,
        permission_policy_id: str | None = None,
    ) -> IngestionResult:
        if not isinstance(payload, bytes):
            raise TypeError("payload must be bytes")
        if not isinstance(filename, str) or not filename or len(filename) > 255:
            return IngestionResult(IngestionStatus.REJECTED, detail="invalid filename")
        if any(c in filename for c in ("/", "\\", "\x00", ":")) or filename in {".", ".."}:
            return IngestionResult(IngestionStatus.REJECTED, detail="unsafe filename")
        if len(payload) > self.limits.max_input_bytes:
            return IngestionResult(IngestionStatus.TOO_LARGE, detail="input exceeds byte limit")

        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        try:
            if ext in {"csv", "tsv"}:
                media = "text/csv" if ext == "csv" else "text/tab-separated-values"
                records = self._delimited(payload, "\t" if ext == "tsv" else ",")
                return self._success(payload, media, "stdlib-csv", records=records, **self._provenance(
                    source_url, source_id, license_claim, permission_policy_id))
            if ext == "json":
                records = self._json(payload)
                return self._success(payload, "application/json", "stdlib-json", records=records,
                                     **self._provenance(source_url, source_id, license_claim, permission_policy_id))
            if ext in {"xml", "xsd", "rdf", "atom"}:
                text = self._xml(payload)
                return self._success(payload, "application/xml", "stdlib-elementtree", text=text,
                                     **self._provenance(source_url, source_id, license_claim, permission_policy_id))
            if ext == "pdf":
                text = self._pdf(payload)
                return self._success(payload, "application/pdf", "pypdf", text=text,
                                     **self._provenance(source_url, source_id, license_claim, permission_policy_id))
            if ext == "zip":
                children = self._zip(payload, source_url, source_id, license_claim, permission_policy_id)
                return self._success(payload, "application/zip", "stdlib-zipfile",
                                     children=children, record_count=len(children),
                                     **self._provenance(source_url, source_id, license_claim, permission_policy_id))
            return IngestionResult(IngestionStatus.UNSUPPORTED, detail="format is not allow-listed")
        except _TooLarge as exc:
            return IngestionResult(IngestionStatus.TOO_LARGE, detail=str(exc))
        except _Rejected as exc:
            return IngestionResult(IngestionStatus.REJECTED, detail=str(exc))
        except ImportError:
            return IngestionResult(IngestionStatus.DEPENDENCY_MISSING,
                                   detail="optional PDF parser dependency is not installed")
        except (UnicodeError, ValueError, csv.Error, json.JSONDecodeError,
                ElementTree.ParseError, zipfile.BadZipFile, OSError, RecursionError) as exc:
            return IngestionResult(IngestionStatus.PARSE_ERROR,
                                   detail=f"input could not be parsed ({type(exc).__name__})")

    @staticmethod
    def _provenance(source_url, source_id, license_claim, permission_policy_id):
        if source_url is not None:
            from urllib.parse import urlsplit
            if not isinstance(source_url, str):
                raise _Rejected("source_url must be an HTTPS URL or None")
            parsed = urlsplit(source_url)
            if (parsed.scheme != "https" or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None):
                raise _Rejected("source_url must be an absolute HTTPS URL without credentials")
        for name, value in (("source_id", source_id), ("license_claim", license_claim),
                            ("permission_policy_id", permission_policy_id)):
            if value is not None and (not isinstance(value, str) or len(value) > 2048):
                raise _Rejected(f"{name} must be a string of at most 2048 characters")
        return {
            "source_url": source_url, "source_id": source_id,
            "license_claim": license_claim, "permission_policy_id": permission_policy_id,
        }

    def _success(self, payload, media_type, parser, *, text=None, records=(), children=(),
                 record_count=None, source_url=None, source_id=None, license_claim=None,
                 permission_policy_id=None):
        count = len(records) if record_count is None else record_count
        manifest = DatasetManifest(
            sha256=hashlib.sha256(payload).hexdigest(), byte_length=len(payload),
            media_type=media_type, parser=parser, record_count=count,
            source_url=source_url, source_id=source_id, license_claim=license_claim,
            permission_policy_id=permission_policy_id,
        )
        return IngestionResult(IngestionStatus.SUCCESS, manifest, text, tuple(records), tuple(children))

    def _delimited(self, payload: bytes, delimiter: str) -> tuple[dict[str, str], ...]:
        text = payload.decode("utf-8-sig", errors="strict")
        if len(text) > self.limits.max_text_chars:
            raise _TooLarge("delimited text exceeds character limit")
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
        if not reader.fieldnames or any(not name for name in reader.fieldnames):
            raise _Rejected("header row is missing or contains empty names")
        if len(reader.fieldnames) > self.limits.max_columns:
            raise _TooLarge("column count exceeds configured limit")
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise _Rejected("duplicate column names are ambiguous")
        rows = []
        for row in reader:
            if len(rows) >= self.limits.max_records:
                raise _TooLarge("record count exceeds configured limit")
            if None in row:
                raise _Rejected("row contains more fields than the header")
            if any(value is not None and len(value) > self.limits.max_field_chars
                   for value in row.values()):
                raise _TooLarge("field length exceeds configured limit")
            rows.append(dict(row))
        return tuple(rows)

    def _json(self, payload: bytes) -> tuple[Any, ...]:
        text = payload.decode("utf-8-sig", errors="strict")
        if len(text) > self.limits.max_text_chars:
            raise _TooLarge("JSON text exceeds character limit")
        def reject_duplicate_keys(pairs):
            result = {}
            for key, item in pairs:
                if key in result:
                    raise _Rejected("JSON object contains duplicate keys")
                result[key] = item
            return result

        value = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=lambda value: (_ for _ in ()).throw(
                _Rejected(f"non-finite JSON number {value} is forbidden")),
        )
        stack = [(value, 1)]
        nodes = 0
        while stack:
            item, depth = stack.pop()
            nodes += 1
            if nodes > self.limits.max_records * 20:
                raise _TooLarge("JSON node count exceeds configured limit")
            if depth > self.limits.max_json_depth:
                raise _TooLarge("JSON nesting exceeds configured depth")
            if isinstance(item, dict):
                stack.extend((v, depth + 1) for v in item.values())
            elif isinstance(item, list):
                stack.extend((v, depth + 1) for v in item)
        if isinstance(value, list):
            if len(value) > self.limits.max_records:
                raise _TooLarge("record count exceeds configured limit")
            return tuple(value)
        return (value,)

    def _xml(self, payload: bytes) -> str:
        upper = payload.upper()
        if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
            raise _Rejected("DTD and entity declarations are forbidden")
        text = payload.decode("utf-8-sig", errors="strict")
        if len(text) > self.limits.max_text_chars:
            raise _TooLarge("XML text exceeds character limit")
        root = ElementTree.fromstring(text)
        stack = [(root, 1)]
        nodes = 0
        while stack:
            element, depth = stack.pop()
            nodes += 1
            if nodes > self.limits.max_xml_nodes:
                raise _TooLarge("XML node count exceeds configured limit")
            if depth > self.limits.max_xml_depth:
                raise _TooLarge("XML nesting exceeds configured depth")
            stack.extend((child, depth + 1) for child in list(element))
        return text

    def _pdf(self, payload: bytes) -> str:
        if not payload.startswith(b"%PDF-"):
            raise _Rejected("PDF signature is missing")
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(payload), strict=True)
        if reader.is_encrypted:
            raise _Rejected("encrypted PDFs are not ingested")
        if len(reader.pages) > self.limits.max_pdf_pages:
            raise _TooLarge("PDF page count exceeds configured limit")
        chunks = []
        for page in reader.pages:
            chunks.append(page.extract_text() or "")
            if sum(map(len, chunks)) > self.limits.max_text_chars:
                raise _TooLarge("extracted PDF text exceeds character limit")
        return "\n".join(chunks)

    def _zip(self, payload, source_url, source_id, license_claim, permission_policy_id):
        if not payload.startswith(b"PK"):
            raise _Rejected("ZIP signature is missing")
        results = []
        total = 0
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            infos = archive.infolist()
            if len(infos) > self.limits.max_archive_entries:
                raise _TooLarge("archive entry count exceeds configured limit")
            seen = set()
            for info in infos:
                name = info.filename
                path = PurePosixPath(name)
                # PurePosixPath normalizes repeated separators and dot segments.
                # Validate the original archive name as well, or "a//b" can
                # silently become "a/b" before the security check sees it.
                raw_path = name[:-1] if name.endswith("/") else name
                raw_parts = raw_path.split("/")
                mode = info.external_attr >> 16
                if (not name or name.startswith("/") or "\\" in name
                    or any(part in {"", ".", ".."} for part in raw_parts)
                    or (len(raw_parts) and ":" in raw_parts[0])
                    or stat.S_ISLNK(mode)):
                    raise _Rejected("archive contains unsafe path or symbolic link")
                if name in seen:
                    raise _Rejected("archive contains duplicate entry names")
                seen.add(name)
                if info.is_dir():
                    continue
                if info.flag_bits & 0x1:
                    raise _Rejected("encrypted archive entries are not supported")
                if info.file_size > self.limits.max_archive_member_bytes:
                    raise _TooLarge("archive member exceeds configured byte limit")
                total += info.file_size
                if total > self.limits.max_archive_total_uncompressed:
                    raise _TooLarge("archive total uncompressed size exceeds limit")
                ratio = info.file_size / max(info.compress_size, 1)
                if ratio > self.limits.max_compression_ratio:
                    raise _TooLarge("archive compression ratio exceeds limit")
                ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
                if ext not in {"csv", "tsv", "json", "xml", "rdf", "atom", "pdf"}:
                    raise _Rejected("archive contains a non-allow-listed file type")
                raw = archive.read(info)
                child = self.ingest(
                    raw, name.rsplit("/", 1)[-1], source_url=source_url, source_id=source_id,
                    license_claim=license_claim, permission_policy_id=permission_policy_id)
                if child.status is not IngestionStatus.SUCCESS:
                    raise _Rejected(f"archive member rejected: {child.detail or child.status.value}")
                results.append(child)
        return tuple(results)


class _TooLarge(Exception):
    pass


class _Rejected(Exception):
    pass
