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
def probe(model: str = "llama3.2:3b") -> None:
    """Check whether a local model makes a proper tool call."""
    from harness.gateway.base import Message
    from harness.gateway.ollama import OllamaClient

    tool = {
        "type": "function",
        "function": {
            "name": "add",
            "description": "Add two integers.",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                "required": ["a", "b"],
            },
        },
    }
    resp = OllamaClient(model).chat(
        [Message(role="user", content="Use the add tool to add 17 and 25.")], tools=[tool]
    )
    calls = resp.message.tool_calls
    print(f"model: {model}")
    print(f"tool call made: {bool(calls)}")
    if calls:
        print(f"call: {calls[0].name} {calls[0].arguments}")
    else:
        print(f"text reply instead: {resp.message.content[:120]}")
    print(f"seconds: {resp.latency_s:.1f}, tokens out: {resp.usage.completion_tokens}")


@app.command()
def ask(
    prompt: str,
    model: str = "llama3.2:3b",
    base_url: str = "",
    key_env: str = "",
) -> None:
    """Send one prompt. Uses Ollama unless --base-url and --key-env are given."""
    from harness.gateway.base import Message
    from harness.gateway.ollama import OllamaClient
    from harness.gateway.openai_compat import OpenAICompatClient

    if base_url:
        client = OpenAICompatClient(model, base_url, key_env)
    else:
        client = OllamaClient(model)
    resp = client.chat([Message(role="user", content=prompt)])
    typer.echo(resp.message.content)
    typer.echo(
        f"-- {model}: {resp.latency_s:.1f}s, "
        f"{resp.usage.prompt_tokens} in, {resp.usage.completion_tokens} out"
    )