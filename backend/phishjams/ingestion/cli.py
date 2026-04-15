"""Phish Jams AI CLI — ingestion, generation, and validation commands."""

import asyncio
import logging

import typer

app = typer.Typer(name="phishjams", help="Phish Jams AI management CLI")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-5s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)


async def _run_phishnet_ingestion(force: bool = False) -> None:
    """Run all Phish.net ingestion steps."""
    from phishjams.db.session import async_session
    from phishjams.ingestion.clients.phishnet import PhishNetClient
    from phishjams.ingestion.ingest_phishnet import (
        ingest_reviews,
        ingest_shows_and_setlists,
        ingest_songs,
        ingest_venues,
    )

    client = PhishNetClient()
    try:
        async with async_session() as db:
            await ingest_venues(db, client, force=force)
            await ingest_songs(db, client, force=force)
            await ingest_shows_and_setlists(db, client, force=force)
            await ingest_reviews(db, client, force=force)
    finally:
        await client.close()


async def _run_phishin_ingestion(force: bool = False) -> None:
    """Run all Phish.in ingestion steps."""
    from phishjams.db.session import async_session
    from phishjams.ingestion.clients.phishin import PhishInClient
    from phishjams.ingestion.ingest_phishin import (
        ingest_recordings_and_tracks,
        ingest_tags,
    )

    client = PhishInClient()
    try:
        async with async_session() as db:
            await ingest_tags(db, client, force=force)
            await ingest_recordings_and_tracks(db, client, force=force)
    finally:
        await client.close()


@app.command()
def ingest(
    source: str = typer.Argument("all", help="Data source: 'phishnet', 'phishin', or 'all'"),
    force: bool = typer.Option(
        False, "--force", "-f", help="Force re-ingestion of completed steps"
    ),
) -> None:
    """Ingest data from Phish.net and/or Phish.in APIs."""
    if source in ("phishnet", "all"):
        typer.echo("=== Ingesting from Phish.net API v5 ===")
        asyncio.run(_run_phishnet_ingestion(force=force))

    if source in ("phishin", "all"):
        typer.echo("=== Ingesting from Phish.in API v2 ===")
        asyncio.run(_run_phishin_ingestion(force=force))

    typer.echo("=== Ingestion complete ===")


@app.command()
def classify() -> None:
    """Classify jam chart performances with vibe tags and Type I/II using Haiku."""
    asyncio.run(_run_classification())


async def _run_classification() -> None:
    """Run vibe classification."""
    from phishjams.db.session import async_session
    from phishjams.generation.vibe_classifier import classify_all_jamchart_performances

    typer.echo("=== Classifying jam chart performances ===")
    async with async_session() as db:
        count = await classify_all_jamchart_performances(db)
        typer.echo(f"Classified {count} performances")


@app.command()
def generate(
    what: str = typer.Argument("all", help="What to generate: 'docs', 'embeddings', or 'all'"),
) -> None:
    """Generate retrieval documents and/or embeddings."""
    asyncio.run(_run_generation(what))


async def _run_generation(what: str) -> None:
    """Run document and/or embedding generation."""
    from phishjams.db.session import async_session

    if what in ("docs", "all"):
        from phishjams.generation.documents import (
            generate_performance_docs,
            generate_show_summaries,
        )

        typer.echo("=== Generating retrieval documents ===")
        async with async_session() as db:
            show_count = await generate_show_summaries(db)
            perf_count = await generate_performance_docs(db)
            typer.echo(f"Generated {show_count} show summaries, {perf_count} performance docs")

    if what in ("embeddings", "all"):
        from phishjams.generation.embeddings import generate_embeddings

        typer.echo("=== Generating embeddings ===")
        async with async_session() as db:
            embed_count = await generate_embeddings(db)
            typer.echo(f"Generated {embed_count} embeddings")

    typer.echo("=== Generation complete ===")


@app.command()
def seed() -> None:
    """Seed the database with sample development data."""
    typer.echo("Seeding database with sample data...")
    typer.echo("Done.")


@app.command()
def validate() -> None:
    """Run data quality validation checks."""
    asyncio.run(_run_validation())


@app.command(name="backfill-tweezerfest")
def backfill_tweezerfest() -> None:
    """Tag every Tweezerfest show and seed nickname_lookup. Idempotent."""
    asyncio.run(_run_backfill_tweezerfest())


async def _run_backfill_tweezerfest() -> None:
    from phishjams.db.session import async_session
    from phishjams.generation.tweezerfest import backfill

    async with async_session() as db:
        stats = await backfill(db)
        typer.echo(
            "Tweezerfest backfill: "
            f"{stats['candidate_shows']} shows, "
            f"{stats['documents_tagged']} docs tagged, "
            f"{stats['nicknames_inserted']} new nicknames, "
            f"{stats['bodies_augmented']} bodies augmented, "
            f"{stats['documents_re_embedded']} docs re-embedded"
        )


async def _run_validation() -> None:
    """Run all validation rules."""
    from phishjams.db.session import async_session
    from phishjams.ingestion.validators.quality import print_validation_report, run_all_validations

    async with async_session() as db:
        results = await run_all_validations(db)
        passed = print_validation_report(results)
        if not passed:
            raise SystemExit(1)


if __name__ == "__main__":
    app()
