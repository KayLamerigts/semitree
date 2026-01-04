import tempfile
from pathlib import Path
from typing import Annotated

import typer

from kaytree.engine import pipeline

app = typer.Typer()


def _get_output_dir(output_dir: Path | None) -> Path:
  """Get output directory, creating a temp dir in data/test-runs if not specified."""
  if output_dir is not None:
    return output_dir
  base_dir = Path("data/test-runs")
  base_dir.mkdir(parents=True, exist_ok=True)
  return Path(tempfile.mkdtemp(dir=base_dir))


def _parse_debug_ids(debug_ids: str | None) -> list[str] | None:
  """Parse --debug-ids argument. Returns None for 'all', empty list for None, list of IDs otherwise."""
  if debug_ids is None:
    return []
  if debug_ids.lower() == "all":
    return None
  return [p.strip() for p in debug_ids.split(",") if p.strip()]


@app.command()
def print_tree(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  reference_id: Annotated[str, typer.Argument(help="Reference person ID to start from")],
  urls: Annotated[bool, typer.Option("--urls/--no-urls", help="Show source URLs")] = True,
) -> None:
  """Print the family tree starting from a reference person."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import cli_tree

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  cli_tree.print_graph(graph, reference_id, show_urls=urls)


@app.command()
def render_heatmap(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  output: Annotated[Path, typer.Option("--output", "-o", help="Output HTML file")] = Path("heatmap.html"),
  cache_dir: Annotated[Path | None, typer.Option("--cache-dir", help="Geocoding cache directory")] = None,
) -> None:
  """Render a heatmap showing density of birth/death/marriage places."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import heatmap

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  heatmap.render_heatmap(graph, output, cache_dir)


@app.command()
def render_life_paths(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  output: Annotated[Path, typer.Option("--output", "-o", help="Output HTML file")] = Path("life_paths.html"),
  cache_dir: Annotated[Path | None, typer.Option("--cache-dir", help="Geocoding cache directory")] = None,
) -> None:
  """Render animated life journeys from birth to marriage to death."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import life_paths

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  life_paths.render_life_paths(graph, output, cache_dir)


@app.command()
def render_fan_chart(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  reference_id: Annotated[str, typer.Argument(help="Reference person ID (center of fan)")],
  output: Annotated[Path, typer.Option("--output", "-o", help="Output image file (PNG/SVG/PDF)")] = Path(
    "fan_chart.png"
  ),
  max_generations: Annotated[int | None, typer.Option("--max-gen", "-g", help="Max generations to display")] = None,
) -> None:
  """Render a static fan chart (PNG/SVG) showing ancestors in circular layout."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import fan_chart_static

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  fan_chart_static.render_fan_chart_static(graph, reference_id, output, max_generations)


@app.command()
def render_fan_chart_interactive(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  reference_id: Annotated[str, typer.Argument(help="Reference person ID (center of fan)")],
  output: Annotated[Path, typer.Option("--output", "-o", help="Output HTML file")] = Path("fan_chart.html"),
  max_generations: Annotated[int | None, typer.Option("--max-gen", "-g", help="Max generations to display")] = None,
) -> None:
  """Render an interactive fan chart (HTML) with hover details and zoom."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import fan_chart_interactive

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  fan_chart_interactive.render_fan_chart_interactive(graph, reference_id, output, max_generations)


@app.command()
def export_gedcom(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  output: Annotated[Path, typer.Option("--output", "-o", help="Output GEDCOM file")] = Path("family.ged"),
) -> None:
  """Export family tree to GEDCOM format."""
  from kaytree.graph import querying, source_storage
  from kaytree.visualization import gedcom

  sources: list = []
  for source_dir in source_dirs:
    sources.extend(source_storage.load(source_dir))

  graph = querying.create_graph(sources)
  gedcom.export_gedcom(graph, output)
  typer.echo(f"Exported {len(graph.source_map)} persons to {output}")


@app.command()
def create_tree(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  reference_ids: Annotated[str, typer.Argument(help="Reference person IDs (comma-separated)")],
  output_dir: Annotated[
    Path | None, typer.Option("--output", "-o", help="Output directory (default: temp dir in data/test-runs)")
  ] = None,
  max_couples: Annotated[
    int | None, typer.Option("--max-couples", "-m", help="Max couples to process (default: all)")
  ] = None,
  debug_ids: Annotated[
    str | None, typer.Option("--debug-ids", "-d", help="Person IDs to debug (comma-separated or 'all')")
  ] = None,
) -> None:
  """Build a family tree from reference persons by discovering ancestors."""
  output = _get_output_dir(output_dir)
  typer.echo(f"Output directory: {output}")
  if max_couples:
    typer.echo(f"Max couples: {max_couples}")
  parsed_debug_ids = _parse_debug_ids(debug_ids)
  if parsed_debug_ids is None:
    typer.echo("Debug: all persons")
  elif parsed_debug_ids:
    typer.echo(f"Debug: {parsed_debug_ids}")
  ref_ids = [r.strip() for r in reference_ids.split(",") if r.strip()]
  typer.echo(f"Reference IDs: {ref_ids}")
  graph, couples_processed, unknown_types = pipeline.run(source_dirs, ref_ids, output, max_couples, parsed_debug_ids)

  typer.echo("")
  typer.echo("=" * 50)
  typer.echo("Summary:")
  typer.echo(f"  Output directory: {output}")
  typer.echo(f"  Total sources: {len(graph.sources)}")
  typer.echo(f"  Couples processed: {couples_processed}")
  typer.echo(f"  Unknown types: {len(unknown_types)}")

  if unknown_types:
    typer.echo("")
    typer.echo("Unknown Event/Source Types:")
    for url, type_str in unknown_types:
      typer.echo(f"  - {type_str}")
      typer.echo(f"    {url}")


@app.command()
def debug(
  run_dir: Annotated[Path, typer.Argument(help="Path to test run directory (contains debug/ folder)")],
  person_id: Annotated[str, typer.Argument(help="Person ID to view (e.g., 'person:42' or just '42')")],
  urls: Annotated[list[str] | None, typer.Option("--url", "-u", help="URLs to trace through debug data")] = None,
) -> None:
  """View debug data for a person in a test run."""
  from kaytree.engine import debug_viewer

  debug_viewer.view_person(run_dir, person_id, urls)


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
