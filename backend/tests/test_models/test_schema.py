"""Tests verifying the canonical schema structure."""

from phishjams.models import Base


def test_all_tables_defined() -> None:
    """All 17 expected tables are registered in metadata."""
    tables = set(Base.metadata.tables.keys())
    expected = {
        "songs",
        "song_aliases",
        "venues",
        "tours",
        "shows",
        "performances",
        "jam_segments",
        "notes",
        "reviews",
        "recordings",
        "tags",
        "performance_tags",
        "edges",
        "nickname_lookup",
        "retrieval_documents",
        "document_embeddings",
        "ingestion_checkpoints",
    }
    assert expected.issubset(tables), f"Missing tables: {expected - tables}"


def test_provenance_columns_on_source_tables() -> None:
    """Source-derived tables include provenance columns."""
    provenance_cols = {
        "source_system",
        "source_url",
        "source_entity_id",
        "content_hash",
        "extracted_at",
        "rights_class",
        "confidence",
        "parent_id",
    }
    # Tables that must have provenance
    source_tables = [
        "songs",
        "venues",
        "tours",
        "shows",
        "performances",
        "jam_segments",
        "notes",
        "reviews",
        "recordings",
        "tags",
        "edges",
        "retrieval_documents",
    ]
    for table_name in source_tables:
        table = Base.metadata.tables[table_name]
        col_names = {c.name for c in table.columns}
        missing = provenance_cols - col_names
        assert not missing, f"Table '{table_name}' missing provenance columns: {missing}"


def test_performances_unique_constraint() -> None:
    """Performances has a unique constraint on (show_id, set_number, position_in_set)."""
    table = Base.metadata.tables["performances"]
    constraints = {c.name for c in table.constraints if hasattr(c, "name") and c.name}
    assert "uq_perf_show_set_pos" in constraints
