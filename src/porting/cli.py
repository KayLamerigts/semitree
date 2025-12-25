from pathlib import Path

import typer

from kaytree.graph import source_storage
from porting import gedcom as porting_gedcom
from porting import legacy_json

app = typer.Typer()


@app.command()
def convert(
  input_path: Path = Path("data/legacy_input"),
  output_path: Path = Path("data/legacy_converted"),
) -> None:
  """Convert legacy JSON format to kaytree sources."""
  sources = legacy_json.load(input_path)
  source_storage.write(output_path, sources)
  typer.echo(f"Converted {len(sources)} sources to {output_path}")


@app.command()
def gedcom(input_path: Path, output_path: Path, reference_id: str, num_generations: int) -> None:
  """Import GEDCOM file as kaytree sources."""
  sources = porting_gedcom.load(input_path, reference_id, num_generations)
  source_storage.write(output_path, sources)
  typer.echo(f"Imported {len(sources)} sources from GEDCOM to {output_path}")


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
