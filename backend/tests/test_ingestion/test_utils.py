"""Tests for ingestion utilities."""

import pytest

from phishjams.ingestion.utils import (
    compute_content_hash,
    map_set_number,
    map_transition,
    strip_html,
)


class TestContentHash:
    """Tests for content hash computation."""

    def test_deterministic(self) -> None:
        """Same data produces same hash."""
        data = {"name": "Tweezer", "songid": 627}
        assert compute_content_hash(data) == compute_content_hash(data)

    def test_order_independent(self) -> None:
        """Key order doesn't affect hash."""
        a = {"name": "Tweezer", "songid": 627}
        b = {"songid": 627, "name": "Tweezer"}
        assert compute_content_hash(a) == compute_content_hash(b)

    def test_excludes_volatile_fields(self) -> None:
        """Timestamps don't affect hash."""
        base = {"name": "Tweezer", "songid": 627}
        with_ts = {
            "name": "Tweezer",
            "songid": 627,
            "extracted_at": "2026-04-12",
            "updated_at": "2026-04-12",
        }
        assert compute_content_hash(base) == compute_content_hash(with_ts)

    def test_different_data_different_hash(self) -> None:
        """Different data produces different hash."""
        a = {"name": "Tweezer"}
        b = {"name": "Ghost"}
        assert compute_content_hash(a) != compute_content_hash(b)


class TestStripHtml:
    """Tests for HTML stripping."""

    def test_strips_tags(self) -> None:
        assert strip_html("<p>Hello <em>world</em></p>") == "Hello world"

    def test_decodes_entities(self) -> None:
        assert strip_html("Dave&#39;s Energy Guide") == "Dave's Energy Guide"

    def test_handles_none(self) -> None:
        assert strip_html(None) == ""

    def test_handles_empty(self) -> None:
        assert strip_html("") == ""

    def test_collapses_whitespace(self) -> None:
        assert strip_html("<p>Line 1</p>\r\n<p>Line 2</p>") == "Line 1 Line 2"

    def test_real_phishnet_notes(self) -> None:
        """Test with actual Phish.net show notes HTML."""
        html = (
            "<p>Reba did not have the whistling ending and Disease was "
            "unfinished. Ghost included a Super Bad tease and Johnny B. "
            "Goode contained Dave&#39;s Energy Guide teases. This show "
            "was officially released as <em>Live Phish 11</em>.</p>\r\n"
        )
        result = strip_html(html)
        assert "Reba did not have the whistling ending" in result
        assert "Dave's Energy Guide" in result
        assert "Live Phish 11" in result
        assert "<" not in result


class TestTransitionMapping:
    """Tests for Phish.net transition code mapping."""

    @pytest.mark.parametrize(
        "code,expected",
        [
            (1, ","),
            (2, ">"),
            (3, "->"),
            (4, None),
            (5, None),
            (6, None),
        ],
    )
    def test_transition_codes(self, code: int, expected: str | None) -> None:
        assert map_transition(code) == expected


class TestSetMapping:
    """Tests for Phish.net set string mapping."""

    @pytest.mark.parametrize(
        "set_str,expected",
        [
            ("1", 1),
            ("2", 2),
            ("3", 3),
            ("4", 4),
            ("e", 10),
            ("e2", 11),
        ],
    )
    def test_set_mapping(self, set_str: str, expected: int) -> None:
        assert map_set_number(set_str) == expected
