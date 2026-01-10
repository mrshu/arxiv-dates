import re

from arxiv_dates.cli import _parse_abs, _parse_atom, _parse_input, _strip_html


def test_parse_input_url_and_version() -> None:
    arxiv_id, ver = _parse_input("https://arxiv.org/abs/2410.21169v4")
    assert arxiv_id == "2410.21169"
    assert ver == "v4"


def test_parse_input_pdf_trailing_slash() -> None:
    arxiv_id, ver = _parse_input("https://arxiv.org/pdf/2410.21169v2.pdf/")
    assert arxiv_id == "2410.21169"
    assert ver == "v2"


def test_strip_html() -> None:
    html = "<html><head><style>p{}</style></head><body><script>x()</script><p>Hi</p></body></html>"
    assert _strip_html(html) == "Hi"


def test_parse_abs_header_and_history() -> None:
    text = (
        "Submitted on 28 Oct 2024 (v1), last revised 16 Apr 2025 (this version, v4) "
        "[v1] Mon, 28 Oct 2024 16:11:35 UTC (1,804 KB) "
        "[v2] Tue, 29 Oct 2024 11:00:00 UTC (1,900 KB)"
    )
    parsed = _parse_abs(text)
    assert parsed["header"] == {
        "submitted_on_date": "2024-10-28",
        "submitted_version": "v1",
        "last_revised_date": "2025-04-16",
        "this_version": "v4",
    }
    assert parsed["submission_history"][0]["version"] == "v1"
    assert parsed["submission_history"][0]["submitted_utc"] == "2024-10-28T16:11:35Z"
    assert parsed["submission_history"][0]["announcement_utc_est"] == "2024-10-29T00:00:00Z"


def test_parse_atom_normalizes_to_utc() -> None:
    xml = (
        "<entry>"
        "<published>2024-10-28T12:11:35-04:00</published>"
        "<updated>2024-10-29T00:00:00Z</updated>"
        "</entry>"
    )
    parsed = _parse_atom(xml)
    assert parsed["published"] == "2024-10-28T16:11:35Z"
    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$", parsed["updated"])
