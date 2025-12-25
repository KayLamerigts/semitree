from pathlib import Path

import typer

from kaytree.graph import source_storage
from porting import legacy_json

app = typer.Typer()


@app.command()
def convert(input_path: Path, output_path: Path) -> None:
  """Convert legacy JSON format to kaytree sources."""
  sources = legacy_json.load(input_path)
  source_storage.write(output_path, sources)
  typer.echo(f"Converted {len(sources)} sources to {output_path}")


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
