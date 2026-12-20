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


@app.command()
def probe(
    model: str = "llama3.2:3b",
    base_url: str = "",
    key_env: str = "",
    save: bool = True,
) -> None:
    """Test a model (tool calling and speed) and save its profile."""
    from harness.gateway.factory import make_client
    from harness.gateway.probe import run_probe
    from harness.gateway.profiles import DEFAULT_PATH, save_profile

    client, provider = make_client(model, base_url, key_env)
    typer.echo(f"Probing {model} ({provider}). This takes a little while...")
    profile = run_probe(client, provider)
    typer.echo(f"tool calling works: {profile.native_tools}")
    typer.echo(f"generation speed: {profile.gen_tps} tokens/s")
    typer.echo(
        f"prompt reading speed: {profile.prompt_tps} tokens/s "
        f"(prompt was {profile.tested_prompt_tokens} tokens)"
    )
    if save:
        save_profile(profile, DEFAULT_PATH)
        typer.echo(f"saved to {DEFAULT_PATH}")


@app.command()
def ask(
    prompt: str,
    model: str = "llama3.2:3b",
    base_url: str = "",
    key_env: str = "",
) -> None:
    """Send one prompt. Uses Ollama unless --base-url and --key-env are given."""
    from harness.gateway.base import Message
    from harness.gateway.factory import make_client

    client, _ = make_client(model, base_url, key_env)
    resp = client.chat([Message(role="user", content=prompt)])
    typer.echo(resp.message.content)
    typer.echo(
        f"-- {model}: {resp.latency_s:.1f}s, "
        f"{resp.usage.prompt_tokens} in, {resp.usage.completion_tokens} out"
    )