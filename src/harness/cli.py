from typing import Annotated

import httpx
import typer
from rich import print

app = typer.Typer()


def _fail(error: Exception) -> None:
    typer.echo(f"ERROR: {error}", err=True)
    raise typer.Exit(1)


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
    try:
        profile = run_probe(client, provider)
    except (RuntimeError, httpx.HTTPError) as e:
        _fail(e)
    typer.echo(f"tool calling works: {profile.native_tools}")
    if profile.notes:
        typer.echo(f"note: {profile.notes}")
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
    try:
        resp = client.chat([Message(role="user", content=prompt)])
    except (RuntimeError, httpx.HTTPError) as e:
        _fail(e)
    typer.echo(resp.message.content)
    typer.echo(
        f"-- {model}: {resp.latency_s:.1f}s, "
        f"{resp.usage.prompt_tokens} in, {resp.usage.completion_tokens} out"
    )


@app.command()
def agent(
    task: str,
    workspace: str = "C:/dev/sandbox",
    model: str = "llama3.1:8b",
    base_url: str = "",
    key_env: str = "",
    max_steps: int = 12,
    auto_approve: bool = False,
    no_gate: bool = False,
    tools: str = "v2",
    no_lint: bool = False,
    drop: str = "",
    max_repeats: int = 3,
    no_hints: bool = False,
    no_policy: bool = False,
    rules: str = "",
    ask_writes: bool = False,
    no_checkpoints: bool = False,
    no_redact: bool = False,
    sandbox: str = "docker",
) -> None:
    """Run the agent on a task inside a throwaway workspace folder."""
    from dataclasses import replace
    from pathlib import Path

    from harness.checkpoints import CheckpointError, Checkpoints
    from harness.events.log import EventLog, new_log_path
    from harness.gateway.factory import make_client
    from harness.loop.agent import run_agent
    from harness.policy.engine import DEFAULT_RULES, Policy
    from harness.tools.basic import make_basic_tools
    from harness.tools.diff import Change, visible
    from harness.tools.docker_runner import check_docker, docker_run_command
    from harness.tools.files import make_v2_tools
    from harness.tools.registry import ToolRegistry

    root = Path(workspace)
    root.mkdir(parents=True, exist_ok=True)
    client, _ = make_client(model, base_url, key_env)
    policy = None
    if not no_policy:
        try:
            policy = Policy(root, Path(rules) if rules else DEFAULT_RULES)
        except (OSError, ValueError, KeyError) as e:
            _fail(e)
    if ask_writes:
        if policy is None:
            _fail(ValueError("--ask-writes needs the policy; remove --no-policy"))
        policy.defaults["write"] = "ask"
    if no_redact and policy:
        policy.redact = False
    checkpoints = None
    if not no_checkpoints:
        try:
            checkpoints = Checkpoints(root)
        except CheckpointError as e:
            _fail(e)
    if tools not in ("basic", "v2"):
        _fail(ValueError("--tools must be 'basic' or 'v2'"))
    if tools == "basic":
        toolset = make_basic_tools(root)
    else:
        toolset = make_v2_tools(root, lint=not no_lint, hints=not no_hints,
                                hidden=policy.unreadable if policy else None)
    dropped = {name.strip() for name in drop.split(",") if name.strip()}
    unknown = dropped - {t.name for t in toolset}
    if unknown:
        _fail(ValueError(f"--drop has unknown tool names: {', '.join(sorted(unknown))}"))
    toolset = [t for t in toolset if t.name not in dropped]
    if sandbox == "docker":
        problem = check_docker()
        if problem:
            _fail(RuntimeError(problem))
        # Never fall back to running on this machine without being asked.
        handler = docker_run_command(root, policy.unreadable if policy else None)
        toolset = [replace(t, handler=handler) if t.name == "run_command" else t for t in toolset]
    elif sandbox == "host":
        typer.echo("WARNING: no sandbox. Commands run on this computer with your account.")
    else:
        _fail(ValueError("--sandbox must be docker or host"))
    registry = ToolRegistry(toolset)

    def show(event: dict) -> None:
        kind = event["type"]
        if kind == "model_response":
            if event["content"]:
                typer.echo(f"[step {event['step']}] agent: {event['content'][:300]}")
            for call in event["tool_calls"]:
                typer.echo(f"[step {event['step']}] -> {call['name']} {str(call['arguments'])[:200]}")
        elif kind == "tool_result":
            typer.echo(f"[step {event['step']}] <- {event['result'][:200]!r}")
        elif kind == "nudge":
            why = event.get("reason", "last command looked like a failure")
            typer.echo(f"[step {event['step']}] harness: {why}, asking the agent to fix it")
        elif kind == "stop":
            typer.echo(f"stopped: {event['reason']} after {event['steps']} steps")

    def approve(tool: str, args: dict) -> bool:
        if auto_approve:
            return True
        why = ""
        if policy:
            decision = policy.check(registry.get(tool).risk, args)
            why = f" (rule: {decision.rule}) {decision.reason}"
        typer.echo(f"\nAPPROVAL NEEDED: {tool}{why}")
        planned = registry.plan(tool, args)
        if isinstance(planned, Change):
            colours = {"+": "green", "-": "red", "@": "cyan"}
            for line in planned.diff().split("\n"):
                typer.secho(line, fg=colours.get(line[:1]))
        else:
            for key, value in args.items():
                lines = "\n    ".join(visible(line) for line in str(value).split("\n"))
                typer.echo(f"  {key}: {lines}")
        return typer.confirm("Allow?")

    log_path = new_log_path()
    log = EventLog(log_path, echo=show)
    typer.echo(f"workspace: {root.resolve()}  log: {log_path}")
    try:
        result = run_agent(
            client,
            task,
            registry,
            log,
            max_steps=max_steps,
            approve=approve,
            completion_gate=not no_gate,
            max_repeats=max_repeats,
            policy=policy,
            checkpoints=checkpoints,
            shell_os="Linux" if sandbox == "docker" else None,
        )
    except (RuntimeError, httpx.HTTPError) as e:
        _fail(e)
    typer.echo(f"tokens: {result.prompt_tokens} in, {result.completion_tokens} out")
    if result.final_text:
        typer.echo(f"\nFINAL: {result.final_text}")



@app.command()
def checkpoints(workspace: str = "C:/dev/sandbox") -> None:
    """List the saved checkpoints of a project folder, newest first."""
    from pathlib import Path

    from harness.checkpoints import CheckpointError, Checkpoints

    try:
        lines = Checkpoints(Path(workspace)).list()
    except CheckpointError as e:
        _fail(e)
    typer.echo("\n".join(lines) or "no checkpoints yet")


@app.command()
def undo(checkpoint: str, workspace: str = "C:/dev/sandbox", yes: bool = False) -> None:
    """Put the files back as they were at a checkpoint."""
    from pathlib import Path

    from harness.checkpoints import CheckpointError, Checkpoints
    from harness.tools.diff import visible

    try:
        store = Checkpoints(Path(workspace))
        changes = store.changes(checkpoint)
        if not changes:
            typer.echo("The files already match that checkpoint.")
            return
        typer.echo("Restoring will (A = bring back, D = delete, M = revert):")
        for line in changes.split("\n"):
            typer.echo(f"  {visible(line)}")
        if not yes and not typer.confirm("Restore?"):
            return
        safety = store.restore(checkpoint)
    except CheckpointError as e:
        _fail(e)
    typer.echo(f"restored. To reverse this: harness undo {safety} --workspace {workspace}")


@app.command()
def report(
    paths: Annotated[
        list[str] | None,
        typer.Argument(help="Log files. Default: the newest logs in .harness/logs"),
    ] = None,
    last: Annotated[int, typer.Option(help="How many newest logs to show when no paths are given")] = 5,
) -> None:
    """Compare agent runs: print one table row per session log."""
    from pathlib import Path

    from harness.events.summary import markdown_table, summarize

    files = [Path(p) for p in paths] if paths else sorted(Path(".harness/logs").glob("*.jsonl"))[-last:]
    if not files:
        typer.echo("No logs found in .harness/logs")
        raise typer.Exit(1)
    typer.echo(markdown_table([summarize(f) for f in files]))        