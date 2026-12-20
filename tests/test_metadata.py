from datetime import timezone

from uri_core.metadata import extract_html_page


def test_extracts_common_metadata_and_visible_text():
    html = """<!doctype html><html><head>
      <title>Fallback title</title>
      <meta property="og:title" content="Research Paper">
      <meta name="author" content="Dr. A. Author">
      <meta property="og:site_name" content="Science Journal">
      <meta property="article:published_time" content="2026-12-18T10:30:00Z">
      <meta name="license" content="CC BY 4.0">
      <link rel="canonical" href="/papers/123">
    </head><body><h1>Research Paper</h1><p>Useful <b>visible</b> text.</p>
      <script>secret_token = 'do-not-index'</script><style>.hidden{}</style>
    </body></html>"""
    page = extract_html_page(html, "https://science.example/paper")

    assert page.title == "Research Paper"
    assert page.author == "Dr. A. Author"
    assert page.publisher == "Science Journal"
    assert page.published_at.isoformat() == "2026-12-18T10:30:00+00:00"
    assert page.published_at.utcoffset().total_seconds() == 0
    assert page.license_name == "CC BY 4.0"
    assert page.canonical_url == "https://science.example/papers/123"
    assert "Useful visible text." in page.text
    assert "secret_token" not in page.text
    assert ".hidden" not in page.text


def test_uses_title_element_and_ignores_malformed_date():
    page = extract_html_page(
        "<html><head><title> Page title </title>"
        "<meta name='date' content='not-a-date'></head><body>Body</body></html>",
        "https://example.org/page",
    )
    assert page.title == "Page title"
    assert page.published_at is None
    assert page.text == "Body"


def test_relative_license_link_is_preserved_as_source_url():
    page = extract_html_page(
        "<html><head><link rel='license' href='/license'></head><body>Text</body></html>",
        "https://example.org/article",
    )
    assert page.license_name == "https://example.org/license"
