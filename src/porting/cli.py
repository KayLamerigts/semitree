from pathlib import Path
from typing import Annotated

import typer

from kaytree.graph import source_storage
from porting import compare_legacy as porting_compare_legacy
from porting import gedcom as porting_gedcom
from porting import init_json

app = typer.Typer()


@app.command()
def convert(
  input_path: Path = Path("data/init_input"),
  output_path: Path = Path("data/init_converted"),
) -> None:
  """Convert init JSON format to kaytree sources."""
  sources = init_json.load(input_path)
  source_storage.write(output_path, sources)
  typer.echo(f"Converted {len(sources)} sources to {output_path}")


@app.command()
def gedcom(input_path: Path, output_path: Path, reference_id: str, num_generations: int) -> None:
  """Import GEDCOM file as kaytree sources."""
  sources = porting_gedcom.load(input_path, reference_id, num_generations)
  source_storage.write(output_path, sources)
  typer.echo(f"Imported {len(sources)} sources from GEDCOM to {output_path}")


@app.command("compare-legacy")
def compare_legacy(
  source_dirs: Annotated[list[Path], typer.Argument(help="Directories containing our graph sources")],
  person_id: Annotated[str, typer.Argument(help="Person ID from our graph to start comparison from")],
  legacy_dir: Annotated[
    Path, typer.Option("--legacy-dir", "-l", help="Directory containing legacy algorithm output")
  ] = Path("/workspace/previous_algorithm_sources"),
) -> None:
  """Compare our graph against legacy algorithm output."""
  porting_compare_legacy.compare(source_dirs, person_id, legacy_dir)


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
