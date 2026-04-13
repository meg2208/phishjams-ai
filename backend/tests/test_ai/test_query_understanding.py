"""Tests for query understanding."""

from phishjams.ai.query_understanding import parse_query


def test_extract_year() -> None:
    parsed = parse_query("best Tweezer 1997")
    assert 1997 in parsed.years


def test_extract_slash_date() -> None:
    parsed = parse_query("12/31/95 setlist")
    assert 1995 in parsed.years


def test_extract_era() -> None:
    parsed = parse_query("best jams from 3.0")
    assert "3.0" in parsed.eras


def test_extract_jam_descriptors() -> None:
    parsed = parse_query("dark ambient spacey jam")
    assert "dark" in parsed.jam_descriptors
    assert "ambient" in parsed.jam_descriptors
    assert "spacey" in parsed.jam_descriptors


def test_extract_superlative() -> None:
    parsed = parse_query("best Ghost ever")
    assert "best" in parsed.superlatives


def test_segue_query() -> None:
    parsed = parse_query("DWD > Gin")
    assert parsed.is_segue_query
    assert parsed.segue_songs == ["DWD", "Gin"]


def test_segue_arrow_query() -> None:
    parsed = parse_query("Disease -> Ghost")
    assert parsed.is_segue_query
    assert parsed.segue_songs == ["Disease", "Ghost"]


def test_seasonal_reference() -> None:
    parsed = parse_query("fall 97 shows")
    assert 1997 in parsed.years


def test_type_ii_descriptor() -> None:
    parsed = parse_query("best type II jams")
    assert any("type" in d for d in parsed.jam_descriptors)


def test_structural_terms() -> None:
    parsed = parse_query("best encore closers")
    assert "encore" in parsed.structural
    assert any("closer" in s for s in parsed.structural)


def test_to_filters_single_year() -> None:
    parsed = parse_query("Ghost 1997")
    filters = parsed.to_filters()
    assert filters["year"] == 1997


def test_to_filters_jamchart() -> None:
    parsed = parse_query("jam chart Tweezer")
    filters = parsed.to_filters()
    assert filters.get("jamchart_only") is True
