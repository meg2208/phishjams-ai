"""Data quality validation rules for the canonical schema."""

import logging
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from phishjams.models.performances import Performance
from phishjams.models.shows import Show

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of a single validation rule."""

    rule_id: int
    name: str
    severity: str  # ERROR or WARN
    passed: bool
    count: int  # number of violations (0 = pass)
    details: str


async def rule_1_shows_have_performances(db: AsyncSession) -> ValidationResult:
    """Every show should have at least one performance."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM shows s
            LEFT JOIN performances p ON s.id = p.show_id
            WHERE p.id IS NULL
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=1,
        name="Every show has at least one performance",
        severity="WARN",  # Some shows (very early, side projects) may have no setlist data
        passed=count == 0,
        count=count,
        details=f"{count} shows without performances" if count else "All shows have performances",
    )


async def rule_2_performances_have_songs(db: AsyncSession) -> ValidationResult:
    """Every performance should have a linked song."""
    result = await db.execute(select(func.count()).where(Performance.song_id.is_(None)))
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=2,
        name="Every performance has a linked song",
        severity="ERROR",
        passed=count == 0,
        count=count,
        details=f"{count} performances without songs" if count else "All performances have songs",
    )


async def rule_3_no_orphaned_venues(db: AsyncSession) -> ValidationResult:
    """No venues without any shows."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM venues v
            LEFT JOIN shows s ON v.id = s.venue_id
            WHERE s.id IS NULL
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=3,
        name="No orphaned venues",
        severity="WARN",
        passed=count == 0,
        count=count,
        details=f"{count} venues with no shows" if count else "All venues have shows",
    )


async def rule_4_dates_in_range(db: AsyncSession) -> ValidationResult:
    """All show dates between 1983 and today."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM shows
            WHERE show_date < '1983-01-01' OR show_date > CURRENT_DATE + INTERVAL '1 year'
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=4,
        name="All show dates in valid range (1983 to present)",
        severity="ERROR",
        passed=count == 0,
        count=count,
        details=f"{count} shows with out-of-range dates" if count else "All dates valid",
    )


async def rule_5_provenance_populated(db: AsyncSession) -> ValidationResult:
    """Source system and content hash populated on all source tables."""
    violations = 0
    for table in ["shows", "songs", "venues", "performances", "reviews", "recordings"]:
        result = await db.execute(
            text(
                f"SELECT COUNT(*) FROM {table} WHERE source_system IS NULL OR content_hash IS NULL"
            )
        )
        violations += result.scalar() or 0
    return ValidationResult(
        rule_id=5,
        name="Provenance columns populated on all source tables",
        severity="ERROR",
        passed=violations == 0,
        count=violations,
        details=(
            f"{violations} records missing provenance" if violations else "All provenance populated"
        ),
    )


async def rule_6_jamchart_perfs_valid(db: AsyncSession) -> ValidationResult:
    """Jam chart performances reference existing songs and shows."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM performances p
            WHERE p.is_jamchart = true
            AND (p.song_id IS NULL OR p.show_id IS NULL)
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=6,
        name="Jam chart performances have valid song and show links",
        severity="ERROR",
        passed=count == 0,
        count=count,
        details=f"{count} invalid jam chart entries" if count else "All jam chart entries valid",
    )


async def rule_7_landmark_shows_exist(db: AsyncSession) -> ValidationResult:
    """Key landmark shows exist in the database."""
    landmarks = [
        "1995-12-31",  # NYE MSG
        "1997-11-17",  # Denver
        "1997-08-17",  # Great Went
        "1999-12-31",  # Big Cypress
        "2013-07-31",  # Tahoe Tweezer
        "2018-10-31",  # Kasvot Vaxt
        "2017-07-21",  # Baker's Dozen start
    ]
    missing = []
    for date_str in landmarks:
        result = await db.execute(
            select(func.count())
            .select_from(Show)
            .where(Show.show_date == date.fromisoformat(date_str))
        )
        if (result.scalar() or 0) == 0:
            missing.append(date_str)
    return ValidationResult(
        rule_id=7,
        name="Landmark shows exist in database",
        severity="ERROR",
        passed=len(missing) == 0,
        count=len(missing),
        details=f"Missing: {', '.join(missing)}" if missing else "All landmark shows present",
    )


async def rule_8_landmark_setlists_correct(db: AsyncSession) -> ValidationResult:
    """Spot-check that landmark shows have correct setlist data."""
    issues = []

    # 1997-11-17 Denver should have Tweezer as Set 1 opener
    result = await db.execute(
        text("""
            SELECT so.name FROM performances p
            JOIN shows s ON p.show_id = s.id
            JOIN songs so ON p.song_id = so.id
            WHERE s.show_date = '1997-11-17' AND p.set_number = 1 AND p.position_in_set = 1
        """)
    )
    row = result.first()
    if row is None or row[0] != "Tweezer":
        actual = row[0] if row else "nothing"
        issues.append(f"11/17/97 Set 1 opener: expected Tweezer, got {actual}")

    # Big Cypress should have lots of songs
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM performances p
            JOIN shows s ON p.show_id = s.id
            WHERE s.show_date = '1999-12-31'
        """)
    )
    count = result.scalar() or 0
    if count < 40:
        issues.append(f"Big Cypress: expected 40+ songs, got {count}")

    return ValidationResult(
        rule_id=8,
        name="Landmark show setlists spot-check",
        severity="ERROR",
        passed=len(issues) == 0,
        count=len(issues),
        details="; ".join(issues) if issues else "Spot-checks passed",
    )


async def rule_9_segue_edges_valid(db: AsyncSession) -> ValidationResult:
    """Segue edges reference existing performances."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM edges e
            WHERE e.edge_type = 'segue_to'
            AND (
                NOT EXISTS (SELECT 1 FROM performances WHERE id = e.from_entity_id)
                OR NOT EXISTS (SELECT 1 FROM performances WHERE id = e.to_entity_id)
            )
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=9,
        name="Segue edges reference valid performances",
        severity="ERROR",
        passed=count == 0,
        count=count,
        details=f"{count} orphaned segue edges" if count else "All segue edges valid",
    )


async def rule_10_recording_matches(db: AsyncSession) -> ValidationResult:
    """Recordings are linked to existing shows."""
    result = await db.execute(
        text("""
            SELECT COUNT(*) FROM recordings r
            LEFT JOIN shows s ON r.show_id = s.id
            WHERE s.id IS NULL
        """)
    )
    count = result.scalar() or 0
    return ValidationResult(
        rule_id=10,
        name="Recordings linked to existing shows",
        severity="ERROR",
        passed=count == 0,
        count=count,
        details=f"{count} orphaned recordings" if count else "All recordings linked",
    )


ALL_RULES = [
    rule_1_shows_have_performances,
    rule_2_performances_have_songs,
    rule_3_no_orphaned_venues,
    rule_4_dates_in_range,
    rule_5_provenance_populated,
    rule_6_jamchart_perfs_valid,
    rule_7_landmark_shows_exist,
    rule_8_landmark_setlists_correct,
    rule_9_segue_edges_valid,
    rule_10_recording_matches,
]


async def run_all_validations(db: AsyncSession) -> list[ValidationResult]:
    """Run all validation rules and return results."""
    results = []
    for rule_fn in ALL_RULES:
        result = await rule_fn(db)
        results.append(result)
    return results


def print_validation_report(results: list[ValidationResult]) -> bool:
    """Print validation report and return True if all critical rules pass."""
    print("\n" + "=" * 60)
    print("  DATA QUALITY VALIDATION REPORT")
    print("=" * 60 + "\n")

    errors = 0
    warnings = 0

    for r in results:
        if r.passed:
            status = "PASS "
        elif r.severity == "ERROR":
            status = "ERROR"
            errors += 1
        else:
            status = "WARN "
            warnings += 1

        print(f"  {status}  Rule {r.rule_id}: {r.name}")
        if not r.passed:
            print(f"         {r.details}")

    print(f"\n{'=' * 60}")
    print(f"  Summary: {len(results) - errors - warnings} PASS, {warnings} WARN, {errors} ERROR")

    if errors > 0:
        print("  Status: BLOCKED (errors must be resolved)")
    elif warnings > 0:
        print("  Status: PASSED with warnings")
    else:
        print("  Status: PASSED")

    print("=" * 60 + "\n")

    return errors == 0
