"""Query understanding — extract structured intent from natural language Phish queries.

Two-tier approach:
  Tier 1: Rule-based fast path (regex patterns, <10ms)
  Tier 2: LLM fallback for ambiguous queries (future, Sprint 3+)
"""

import re
from dataclasses import dataclass, field


@dataclass
class ParsedQuery:
    """Structured representation of a parsed search query."""

    original: str
    cleaned: str  # query with extracted entities removed/resolved
    songs: list[str] = field(default_factory=list)
    suite_name: str | None = None  # detected jam suite (e.g., "Mike's Groove")
    suite_songs: list[str] = field(default_factory=list)  # component songs
    years: list[int] = field(default_factory=list)
    year_range: tuple[int, int] | None = None
    eras: list[str] = field(default_factory=list)
    venues: list[str] = field(default_factory=list)
    jam_descriptors: list[str] = field(default_factory=list)
    structural: list[str] = field(default_factory=list)
    superlatives: list[str] = field(default_factory=list)
    is_segue_query: bool = False
    segue_songs: list[str] = field(default_factory=list)  # ["DWD", "Gin"] for "DWD > Gin"
    is_vibe_query: bool = False  # True when query is about a jam style, not a specific song
    position: str | None = None  # opener, closer, encore
    set_filter: int | None = None  # 1, 2, 3, 10 (encore)

    def to_search_query(self) -> str:
        """Rewrite the query to be better for embedding search.

        For vibe queries (cowfunk, dark ambient, etc.), rewrite to search
        for the style in jam chart descriptions rather than matching song names.
        """
        if not self.jam_descriptors:
            return self.original

        # Map community terms to jam chart description language
        vibe_expansions: dict[str, str] = {
            "cowfunk": "funky groove rhythmic bass-driven funk jam",
            "dark": "dark menacing minor key tension heavy",
            "ambient": "ambient spacey atmospheric floating textural",
            "bliss": "blissful euphoric soaring uplifting peak beautiful",
            "blissful": "blissful euphoric soaring uplifting peak",
            "hose": "relentless groove locked-in driving wall of sound",
            "spacey": "spacey ambient floating ethereal atmospheric",
            "funky": "funky groove rhythmic dance bass-driven",
            "raging": "raging intense aggressive powerful explosive",
            "rage": "raging intense aggressive powerful explosive",
            "peak": "peak climax explosive soaring triumphant",
            "mellow": "mellow gentle quiet soft introspective patient",
            "evil": "dark evil menacing dissonant heavy sinister",
            "heavy": "heavy powerful crushing thunderous intense",
            "crunchy": "crunchy distorted grinding heavy aggressive",
            "melodic": "melodic beautiful lyrical singing tonal",
            "ethereal": "ethereal floating atmospheric dreamlike ambient",
            "psychedelic": "psychedelic trippy swirling exploratory mind-bending",
            "groovy": "groovy funky rhythmic dance groove",
            "machine gun": "machine gun rapid staccato aggressive Trey shredding",
            "jam": "notable extended improvisation exploration jam chart",
        }

        # Build an expanded query focused on jam descriptions
        expanded_parts = []
        for desc in self.jam_descriptors:
            expansion = vibe_expansions.get(desc.lower(), desc)
            expanded_parts.append(expansion)

        # Keep any song names from the original query
        base = " ".join(expanded_parts)
        return f"notable jam {base} extended improvisation jam chart"

    def to_filters(self) -> dict:
        """Convert parsed query to search filter dict."""
        filters: dict = {}
        if self.year_range:
            filters["year_range"] = list(self.year_range)
        elif len(self.years) == 2:
            # Two years detected → treat as range (e.g., "2014 - 2016")
            filters["year_range"] = [min(self.years), max(self.years)]
        elif len(self.years) == 1:
            filters["year"] = self.years[0]
        if self.eras:
            filters["era"] = self.eras[0]
        if self.songs:
            filters["song"] = self.songs[0]
        if any(d in ("jamchart", "jam chart", "jam-chart") for d in self.structural):
            filters["jamchart_only"] = True
        if "bustout" in self.structural:
            filters["min_gap"] = 50
            filters["sort"] = "gap_desc"
        # Jam descriptors suggest we want notable performances
        if self.jam_descriptors and "best" in self.superlatives:
            filters["jamchart_only"] = True
        # Positional filters
        if self.set_filter:
            filters["set_number"] = self.set_filter
        if self.position == "opener":
            filters["position_in_set"] = 1
        elif self.position == "closer":
            filters["is_closer"] = True
        return filters


# Known multi-song jam suites
JAM_SUITES: dict[str, list[str]] = {
    "mike's groove": ["Mike's Song", "I Am Hydrogen", "Weekapaug Groove"],
    "mikes groove": ["Mike's Song", "I Am Hydrogen", "Weekapaug Groove"],
    "forbin > mockingbird": ["Colonel Forbin's Ascent", "Fly Famous Mockingbird"],
    "forbin mockingbird": ["Colonel Forbin's Ascent", "Fly Famous Mockingbird"],
    "curtain with": ["The Curtain", "The Curtain With"],
    # "Tweezerfest" is a show-level concept, not a song suite — handled by the
    # nickname_lookup category-tag path, which fans out to all tagged shows.
    "cities combo": ["Cities", "Cities"],
    "mango song combo": ["The Mango Song", "The Mango Song"],
    "horse > silent": ["The Horse", "Silent in the Morning"],
    "hold your head up": ["Hold Your Head Up", "Love You", "Hold Your Head Up"],
}


# Date patterns
DATE_EXACT_SLASH = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b")
DATE_EXACT_DASH = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
YEAR_PATTERN = re.compile(r"\b(19[8-9]\d|20[0-2]\d)\b")

# Era patterns
ERA_PATTERN = re.compile(r"\b([1-4]\.0)\b")
ERA_NAMES = {
    "1.0": "1.0",
    "2.0": "2.0",
    "3.0": "3.0",
    "4.0": "4.0",
}

# Seasonal/tour patterns
SEASON_YEAR = re.compile(
    r"\b(fall|summer|spring|winter|nye|new years?|halloween)\s*'?(\d{2,4})\b", re.IGNORECASE
)

# Jam descriptors
JAM_DESCRIPTORS = re.compile(
    r"\b(ambient|bliss|blissful|dark|funky|cowfunk|hose|machine.gun|"
    r"type.?[i1]|type.?(?:ii|2)|raging?|peak|mellow|spacey|"
    r"evil|heavy|crunchy|melodic|ethereal|psychedelic|groov[ey])\b",
    re.IGNORECASE,
)

# Structural terms
STRUCTURAL = re.compile(
    r"\b(segue|unfinished|encore|debut|openers?|closers?|bustout|"
    r"first.set|second.set|jamchart|jam.chart)\b",
    re.IGNORECASE,
)

# Superlatives
SUPERLATIVES = re.compile(
    r"\b(best|top|greatest|worst|longest|shortest|highest.rated|favorite)\b",
    re.IGNORECASE,
)

# Segue query pattern: "Song1 > Song2" or "Song1 -> Song2"
SEGUE_PATTERN = re.compile(r"(.+?)\s*(->|>)\s*(.+)")


def _normalize_year(y: str) -> int:
    """Convert 2-digit year to 4-digit."""
    year = int(y)
    if year < 100:
        year = year + 1900 if year >= 80 else year + 2000
    return year


def _parse_season_to_year_range(season: str, year: int) -> tuple[int, int] | None:
    """Convert seasonal reference to approximate year range."""
    # We just extract the year; seasonal filtering is a future enhancement
    return None


def parse_query(query: str) -> ParsedQuery:
    """Parse a natural language Phish query into structured components."""
    parsed = ParsedQuery(original=query, cleaned=query)

    # Check for jam suite names first (e.g., "Mike's Groove", "Forbin > Mockingbird")
    query_lower = query.lower()
    for suite_name, suite_songs in JAM_SUITES.items():
        if suite_name in query_lower:
            parsed.suite_name = suite_name
            parsed.suite_songs = suite_songs
            parsed.songs = suite_songs  # treat component songs as the song filter
            break

    # Check for segue query
    segue_match = SEGUE_PATTERN.match(query)
    if segue_match:
        parsed.is_segue_query = True
        parsed.segue_songs = [segue_match.group(1).strip(), segue_match.group(3).strip()]

    # Extract exact dates (MM/DD/YY or YYYY-MM-DD)
    for match in DATE_EXACT_SLASH.finditer(query):
        month, day, year = match.groups()
        y = _normalize_year(year)
        parsed.years.append(y)
        # Replace with ISO date in cleaned query
        parsed.cleaned = parsed.cleaned.replace(
            match.group(), f"{y}-{int(month):02d}-{int(day):02d}"
        )

    # Extract explicit year ranges ("2014 - 2016", "2014-2016", "2014 to 2016")
    year_range_pattern = re.compile(r"\b(19[8-9]\d|20[0-2]\d)\s*[-–to]+\s*(19[8-9]\d|20[0-2]\d)\b")
    range_match = year_range_pattern.search(parsed.cleaned)
    if range_match:
        y1, y2 = int(range_match.group(1)), int(range_match.group(2))
        parsed.year_range = (min(y1, y2), max(y1, y2))

    # Extract individual years (if no range was found)
    for match in YEAR_PATTERN.finditer(parsed.cleaned):
        y = int(match.group())
        if y not in parsed.years:
            parsed.years.append(y)

    # Extract seasonal references (fall 97, summer '99, etc.)
    for match in SEASON_YEAR.finditer(query):
        season, year_str = match.groups()
        y = _normalize_year(year_str)
        if y not in parsed.years:
            parsed.years.append(y)

    # Extract eras
    for match in ERA_PATTERN.finditer(query):
        era = match.group()
        if era in ERA_NAMES:
            parsed.eras.append(ERA_NAMES[era])

    # Extract jam descriptors
    for match in JAM_DESCRIPTORS.finditer(query):
        parsed.jam_descriptors.append(match.group().lower())

    # Detect "cow funk" as two words (in addition to "cowfunk" as one word)
    if (
        re.search(r"\bcow\s*funk\b", query, re.IGNORECASE)
        and "cowfunk" not in parsed.jam_descriptors
    ):
        parsed.jam_descriptors.append("cowfunk")

    # Detect "jam/jams" as a descriptor when used with other context
    # "best jams" = descriptor, "best Tweezer jams" = descriptor
    # "Jam" alone = could be the song (don't flag as descriptor)
    query_words = [w.lower() for w in re.findall(r"\w+", query)]
    if (
        ("jam" in query_words or "jams" in query_words)
        and len(query_words) > 1
        and "jam" not in parsed.jam_descriptors
    ):
        parsed.jam_descriptors.append("jam")

    # Mark as vibe query if REAL vibe descriptors found (not just "jam" alone)
    # "best jams of 2024" → vibe query (jam is only descriptor, no other words suggest a song)
    # "best Tweezer jams" → NOT vibe query (Tweezer is likely a song, keep it in search)
    # "best cowfunk jams" → vibe query (cowfunk is a real vibe descriptor)
    real_vibe_descriptors = [d for d in parsed.jam_descriptors if d != "jam"]
    if real_vibe_descriptors and not parsed.songs:
        parsed.is_vibe_query = True
    elif parsed.jam_descriptors == ["jam"] and not parsed.songs:
        # Only "jam" descriptor with no song — check if other words look like songs
        non_noise = [
            w
            for w in query_words
            if w
            not in (
                "best",
                "top",
                "greatest",
                "worst",
                "favorite",
                "jam",
                "jams",
                "of",
                "the",
                "from",
                "in",
                "a",
                "an",
                "era",
                "period",
                "ever",
                "all",
                "time",
            )
            and not w.isdigit()
        ]
        # If no meaningful non-noise words, it's a generic jam query → vibe
        parsed.is_vibe_query = len(non_noise) == 0

    # Extract structural terms
    for match in STRUCTURAL.finditer(query):
        parsed.structural.append(match.group().lower())

    # Extract positional terms
    ql = query.lower()
    if "opener" in ql or "opened" in ql or "first song" in ql:
        parsed.position = "opener"
    elif "closer" in ql or "closed" in ql or "last song" in ql:
        parsed.position = "closer"

    # Set-specific patterns
    if re.search(r"\bfirst\s+set\b", ql) or re.search(r"\bset\s*1\b", ql):
        parsed.set_filter = 1
    elif re.search(r"\bsecond\s+set\b", ql) or re.search(r"\bset\s*2\b", ql):
        parsed.set_filter = 2
    elif "encore" in ql:
        parsed.set_filter = 10

    # "second set opener" = set 2 + position 1
    if re.search(r"\bsecond\s+set\s+opener\b", ql):
        parsed.set_filter = 2
        parsed.position = "opener"
    elif re.search(r"\bfirst\s+set\s+closer\b", ql):
        parsed.set_filter = 1
        parsed.position = "closer"

    # Extract superlatives
    for match in SUPERLATIVES.finditer(query):
        parsed.superlatives.append(match.group().lower())

    return parsed
