import csv
import io
import json
import zipfile

import pytest

from uri_core.scientific_ingest import (
    IngestionLimits, IngestionStatus, ScientificIngestor,
)


def test_csv_ingestion_builds_checksum_manifest_and_preserves_cells():
    raw = b"id,value\n001,=SUM(A1:A2)\n"
    result = ScientificIngestor().ingest(raw, "table.csv", source_id="dataset-1")
    assert result.status is IngestionStatus.SUCCESS
    assert result.records == ({"id": "001", "value": "=SUM(A1:A2)"},)
    assert result.manifest.sha256
    assert result.manifest.source_id == "dataset-1"


def test_tsv_and_json_are_parsed():
    ingestor = ScientificIngestor()
    assert ingestor.ingest(b"a\tb\n1\t2\n", "x.tsv").records == ({"a": "1", "b": "2"},)
    assert ingestor.ingest(b'[{"x":1}]', "x.json").records == ({"x": 1},)


@pytest.mark.parametrize("raw", [
    b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}',
])
def test_json_rejects_non_finite_numbers(raw):
    assert ScientificIngestor().ingest(raw, "x.json").status is IngestionStatus.REJECTED


def test_json_depth_limit():
    ingestor = ScientificIngestor(IngestionLimits(max_json_depth=3))
    assert ingestor.ingest(b'{"a":{"b":{"c":1}}}', "x.json").status is IngestionStatus.TOO_LARGE


@pytest.mark.parametrize("raw", [
    b'<!DOCTYPE x [<!ENTITY e "boom">]><x>&e;</x>',
    b'<!ENTITY x SYSTEM "file:///etc/passwd">',
])
def test_xml_rejects_dtd_and_entities(raw):
    assert ScientificIngestor().ingest(raw, "x.xml").status is IngestionStatus.REJECTED


def test_xml_parses_well_formed_document():
    result = ScientificIngestor().ingest(b'<root><item>ok</item></root>', "x.xml")
    assert result.status is IngestionStatus.SUCCESS


def _zip(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, raw in entries:
            archive.writestr(name, raw)
    return stream.getvalue()


def test_zip_ingestion_parses_members_without_extracting_to_disk():
    raw = _zip([("data/table.csv", b"a,b\n1,2\n")])
    result = ScientificIngestor().ingest(raw, "bundle.zip")
    assert result.status is IngestionStatus.SUCCESS
    assert result.children[0].records == ({"a": "1", "b": "2"},)


@pytest.mark.parametrize("name", ["../escape.csv", "/absolute.csv", "folder\\escape.csv"])
def test_zip_rejects_path_traversal(name):
    raw = _zip([(name, b"a\nb\n")])
    assert ScientificIngestor().ingest(raw, "bundle.zip").status is IngestionStatus.REJECTED


def test_zip_rejects_high_compression_ratio():
    raw = _zip([("data.csv", b"x\n" * 10000)])
    ingestor = ScientificIngestor(IngestionLimits(max_compression_ratio=2))
    assert ingestor.ingest(raw, "bundle.zip").status is IngestionStatus.TOO_LARGE


def test_input_and_member_size_limits():
    ingestor = ScientificIngestor(IngestionLimits(max_input_bytes=3))
    assert ingestor.ingest(b"1234", "x.csv").status is IngestionStatus.TOO_LARGE


def test_rejects_unsafe_filename_and_unsupported_type():
    ingestor = ScientificIngestor()
    assert ingestor.ingest(b"x", "../x.csv").status is IngestionStatus.REJECTED
    assert ingestor.ingest(b"x", "script.py").status is IngestionStatus.UNSUPPORTED


def test_csv_duplicate_headers_rejected():
    assert ScientificIngestor().ingest(b"a,a\n1,2\n", "x.csv").status is IngestionStatus.REJECTED


def test_pdf_signature_checked_before_optional_dependency():
    result = ScientificIngestor().ingest(b"not pdf", "x.pdf")
    assert result.status is IngestionStatus.REJECTED

def test_json_rejects_duplicate_object_keys():
    assert ScientificIngestor().ingest(b'{"x":1,"x":2}', "x.json").status is IngestionStatus.REJECTED


def test_zip_rejects_empty_path_components():
    raw = _zip([("folder//table.csv", b"a,b\\n1,2\\n")])
    assert ScientificIngestor().ingest(raw, "bundle.zip").status is IngestionStatus.REJECTED


def test_zip_rejects_nested_archive():
    nested = _zip([("nested.zip", b"PK\\x03\\x04")])
    assert ScientificIngestor().ingest(nested, "bundle.zip").status is IngestionStatus.REJECTED


def test_zip_entry_count_limit():
    raw = _zip([(f"{i}.csv", b"a\\nb\\n") for i in range(3)])
    ingestor = ScientificIngestor(IngestionLimits(max_archive_entries=2))
    assert ingestor.ingest(raw, "bundle.zip").status is IngestionStatus.TOO_LARGE

def test_csv_column_and_field_limits():
    ingestor = ScientificIngestor(IngestionLimits(max_columns=2, max_field_chars=3))
    assert ingestor.ingest(b"a,b,c\\n1,2,3\\n", "x.csv").status is IngestionStatus.TOO_LARGE
    assert ingestor.ingest(b"a\\n1234\\n", "x.csv").status is IngestionStatus.TOO_LARGE


def test_provenance_requires_https_and_bounded_strings():
    ingestor = ScientificIngestor()
    assert ingestor.ingest(b'{"x":1}', "x.json", source_url="file:///etc/passwd").status is IngestionStatus.REJECTED
    assert ingestor.ingest(b'{"x":1}', "x.json", source_id="x" * 2049).status is IngestionStatus.REJECTED
