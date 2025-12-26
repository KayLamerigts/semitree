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


@app.command()
def create_tree(
  source_dirs: Annotated[list[Path], typer.Argument(help="Paths to source directories")],
  reference_id: Annotated[str, typer.Argument(help="Reference person ID to start from")],
  output_dir: Annotated[
    Path | None, typer.Option("--output", "-o", help="Output directory (default: temp dir in data/test-runs)")
  ] = None,
) -> None:
  """Build a family tree from a reference person by discovering ancestors."""
  output = _get_output_dir(output_dir)
  typer.echo(f"Output directory: {output}")
  graph = pipeline.run(source_dirs, reference_id, output)
  typer.echo(f"Tree built with {len(graph.sources)} sources")


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
