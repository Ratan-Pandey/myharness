import typer
from rich import print

app = typer.Typer()


@app.command()
def hello() -> None:
    """Check that the harness is installed."""
    print("[green]MyHarness is alive.[/green]")


@app.command()
def version() -> None:
    """Show the version."""
    print("0.0.1")