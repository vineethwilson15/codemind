"""
CodeMind CLI — entry point for all terminal commands.

Usage:
    python -m cli index --repo /path/to/project
    python -m cli index --repo /path/to/project --verbose
"""
import logging
import sys

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn
from rich.table import Table

console = Console()


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )
    # Silence noisy third-party loggers unless verbose
    if not verbose:
        for noisy in ("neo4j", "httpx", "httpcore", "sentence_transformers"):
            logging.getLogger(noisy).setLevel(logging.WARNING)


@click.group()
@click.option("--verbose", "-v", is_flag=True, default=False, help="Enable debug logs")
@click.pass_context
def cli(ctx: click.Context, verbose: bool) -> None:
    """CodeMind — AI-powered codebase brain."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    _configure_logging(verbose)


# ---------------------------------------------------------------------------
# codemind index
# ---------------------------------------------------------------------------


@cli.command()
@click.option(
    "--repo",
    "-r",
    required=True,
    type=click.Path(exists=True, file_okay=False, resolve_path=True),
    help="Path to the repository to index.",
)
@click.option(
    "--neo4j-uri",
    default=None,
    envvar="NEO4J_URI",
    show_envvar=True,
    help="Neo4j bolt URI (default: bolt://localhost:7687).",
)
@click.option(
    "--qdrant-host",
    default=None,
    envvar="QDRANT_HOST",
    show_envvar=True,
    help="Qdrant host (default: localhost).",
)
@click.pass_context
def index(
    ctx: click.Context,
    repo: str,
    neo4j_uri: str | None,
    qdrant_host: str | None,
) -> None:
    """Index a repository into the knowledge graph."""
    from core.config import settings
    from core.indexer import RepoIndexer

    # Build kwargs — only override settings when the user explicitly passed values
    kwargs: dict = {"repo_path": repo}
    if neo4j_uri:
        kwargs["neo4j_uri"] = neo4j_uri
    if qdrant_host:
        kwargs["qdrant_host"] = qdrant_host

    console.print(
        Panel(
            f"[bold cyan]Indexing[/bold cyan] [green]{repo}[/green]\n"
            f"Neo4j  → [dim]{kwargs.get('neo4j_uri', settings.NEO4J_URI)}[/dim]\n"
            f"Qdrant → [dim]{kwargs.get('qdrant_host', settings.QDRANT_HOST)}:{settings.QDRANT_PORT}[/dim]",
            title="CodeMind Indexer",
            expand=False,
        )
    )

    try:
        indexer = RepoIndexer(**kwargs)
        stats = indexer.index()
    except Exception as exc:  # noqa: BLE001
        console.print_exception()
        console.print(f"[bold red]Indexing failed:[/bold red] {exc}")
        sys.exit(1)

    # Print results table
    table = Table(title="Indexing Results", show_header=True)
    table.add_column("Status", style="bold")
    table.add_column("Count", justify="right")
    table.add_row("[green]Indexed[/green]", str(stats["indexed"]))
    table.add_row("[yellow]Errors[/yellow]", str(stats["errors"]))
    console.print(table)

    if stats["errors"] > 0:
        sys.exit(1)
