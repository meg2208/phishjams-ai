"""Tests for the era mapping utility."""

from datetime import date

import pytest

from phishjams.models.shows import compute_era


@pytest.mark.parametrize(
    "show_date,expected_era",
    [
        # 1.0 — The Original Run
        (date(1983, 12, 2), "1.0"),
        (date(1995, 12, 31), "1.0"),
        (date(1997, 11, 17), "1.0"),
        (date(2000, 10, 7), "1.0"),  # last show of 1.0
        # Hiatus
        (date(2000, 10, 8), "hiatus"),
        (date(2002, 12, 31), "hiatus"),
        # 2.0 — Reunion
        (date(2003, 1, 1), "2.0"),
        (date(2004, 8, 15), "2.0"),  # last Coventry show
        # gap2 — Second hiatus
        (date(2004, 8, 16), "gap2"),
        (date(2009, 3, 5), "gap2"),
        # 3.0
        (date(2009, 3, 6), "3.0"),  # Hampton comeback
        (date(2019, 12, 31), "3.0"),
        (date(2020, 3, 6), "3.0"),
        # 4.0 — Post-COVID
        (date(2021, 8, 10), "4.0"),  # AC comeback
        (date(2025, 9, 1), "4.0"),
    ],
)
def test_compute_era(show_date: date, expected_era: str) -> None:
    """Era mapping returns the correct era for boundary and non-boundary dates."""
    assert compute_era(show_date) == expected_era
