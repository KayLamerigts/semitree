import typer

app = typer.Typer()


@app.command()
def hello(name: str = "world"):
  """Say hello."""
  print(f"Hello, {name}!")


def cli() -> None:
  app()


if __name__ == "__main__":
  cli()
