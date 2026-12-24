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


def visible_lines(path) -> str:
    """File text that is safe to print: control characters cannot hide anything."""
    from harness.tools.diff import visible

    text = path.read_text(encoding="utf-8", errors="replace")
    return "\n".join(visible(line) for line in text.splitlines())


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
    no_verify: bool = False,
    max_fixes: int = 3,
    check: str = "",
    allow_test_changes: bool = False,
    review: bool = False,
    map_tokens: int = 1000,
    context_tokens: int = 5000,
    max_total_tokens: int = 60_000,
    no_memory: bool = False,
    bug: bool = False,
) -> None:
    """Run the agent on a task inside a throwaway workspace folder."""
    from dataclasses import replace
    from pathlib import Path

    from harness.checkpoints import CheckpointError, Checkpoints
    from harness.events.log import EventLog, new_log_path
    from harness.gateway.factory import make_client
    from harness.loop.agent import run_agent
    from harness.notes import load_memory, record_run
    from harness.policy.engine import DEFAULT_RULES, Policy
    from harness.protect import snapshot, test_counts, violations
    from harness.regression import FOLDER, check_reproduction, fix_task, reproduce_task
    from harness.repomap import build_repo_map
    from harness.review import review as review_change
    from harness.tools.basic import make_basic_tools
    from harness.tools.diff import Change, visible
    from harness.tools.docker_runner import check_docker, docker_run_command
    from harness.tools.files import make_v2_tools
    from harness.tools.registry import ToolRegistry
    from harness.verify import run_checks, write_proof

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
        elif kind == "verification":
            found = ", ".join(f"{k} {v}" for k, v in event["checks"].items()) or "nothing to run"
            typer.echo(f"[step {event['step']}] harness checks: {event['status']} ({found})")
        elif kind == "compaction":
            typer.echo(f"[step {event['step']}] harness: compacted history, "
                       f"about {event['before']} -> {event['after']} tokens")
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

    def run_check(command: str) -> str:
        # On the host, running project code needs a yes. In the container it does not.
        ask = sandbox == "host" and not auto_approve
        if ask and not typer.confirm(f"\nRun this check on your computer? {command}"):
            return "ERROR: not approved"
        if checkpoints:
            checkpoints.save(f"before check: {command}")
        return registry.get("run_command").handler(command=command)

    if review and (no_verify or no_checkpoints):
        _fail(ValueError("--review needs verification and checkpoints"))
    if bug and (no_verify or no_checkpoints):
        _fail(ValueError("--bug needs verification and checkpoints"))
    start = None

    def verify():
        report = run_checks(root, run_check, check)
        # Failed checks already say enough, and an empty diff has nothing to judge.
        if review and not report.failed:
            diff = checkpoints.diff_since(start)
            if diff.strip():
                report = review_change(client, task, diff, report)
                typer.echo(f"reviewer: {report.review['verdict']}. {report.review['reason']}")
        return report

    log_path = new_log_path()
    log = EventLog(log_path, echo=show)
    typer.echo(f"workspace: {root.resolve()}  log: {log_path}")
    if not no_verify and "run_command" not in registry.names():
        _fail(ValueError("verification needs run_command; add --no-verify to drop it"))
    try:
        # What the tests looked like, and said, before the agent touched anything.
        before, baseline = {}, None
        if not no_verify:
            before = snapshot(root)
            baseline = run_checks(root, run_check, check)
            typer.echo(f"tests before the task: {test_counts(baseline) or 'none ran'}")
        start = checkpoints.save("start of task") if checkpoints else None
        context = ""
        memory = "" if no_memory else load_memory(root)
        if memory:
            log.emit("memory", text=memory)
            typer.echo(f"memory: notes and earlier runs, about {len(memory) // 4} tokens")
        if map_tokens > 0:  # 0 switches the map off
            found = build_repo_map(root, task, map_tokens, policy.unreadable if policy else None)
            context = found.text
            log.emit("repo_map", files=found.files_total, shown=found.files_shown,
                     tokens=found.tokens, text=found.text)
            typer.echo(f"repo map: {found.files_shown} of {found.files_total} files, "
                       f"about {found.tokens} tokens")
        context = "\n\n".join(part for part in (memory, context) if part)
        work, spent = task, (0, 0, 0)  # spent: steps and tokens of the reproduction run
        if bug:
            found_test = ""

            def reproduced():
                nonlocal found_test
                report, found_test = check_reproduction(
                    checkpoints.changed_since(start), run_check
                )
                return report

            typer.echo("bug mode 1/2: writing a test that fails")
            if policy:
                policy.write_only = FOLDER
            # No completion gate here: a failing command is what we want to see.
            first = run_agent(
                client, reproduce_task(task), registry, log, max_steps=max_steps,
                approve=approve, completion_gate=False, max_repeats=max_repeats,
                policy=policy, checkpoints=checkpoints,
                shell_os="Linux" if sandbox == "docker" else None, verify=reproduced,
                max_fixes=max_fixes, context=context, context_tokens=context_tokens,
                max_total_tokens=max_total_tokens,
            )
            if policy:
                policy.write_only = ""
            if (first.report or reproduced()).status != "checks_passed":
                found_test = ""
            if found_test and not auto_approve:
                typer.echo(f"\n--- {found_test} ---")
                typer.echo(visible_lines(root / found_test))
                if not typer.confirm("This test fails now. Does it describe your bug?"):
                    found_test = ""
            if not found_test:
                if not no_memory:
                    record_run(root, task, "not reproduced", first.stopped,
                               checkpoints.changed_since(start))
                typer.echo(f"Bug not reproduced, so no fix was attempted. "
                           f"To go back: harness undo {start} --workspace {workspace}")
                typer.echo(f"tokens: {first.prompt_tokens} in, {first.completion_tokens} out")
                return
            typer.echo("bug mode 2/2: fixing the code; the new test is now protected")
            before = snapshot(root)
            work = fix_task(task, found_test)
            spent = (first.steps, first.prompt_tokens, first.completion_tokens)
        result = run_agent(
            client,
            work,
            registry,
            log,
            max_steps=max_steps,
            approve=approve,
            completion_gate=not no_gate,
            max_repeats=max_repeats,
            policy=policy,
            checkpoints=checkpoints,
            shell_os="Linux" if sandbox == "docker" else None,
            verify=None if no_verify else verify,
            max_fixes=max_fixes,
            context=context,
            context_tokens=context_tokens,
            max_total_tokens=max_total_tokens,
        )
        result.steps += spent[0]
        result.prompt_tokens += spent[1]
        result.completion_tokens += spent[2]
        final = "not verified"
        if not no_verify:
            # A run that hit a limit still gets an honest record of the state it left.
            report = result.report or verify()
            changed = checkpoints.changed_since(start) if checkpoints else None
            proof = log_path.parent.parent / "proofs" / f"{log_path.stem}.json"
            flags = violations(before, snapshot(root), baseline, report)
            if allow_test_changes:
                flags = []
            final = write_proof(
                proof, report, changed, flags, tests_before=test_counts(baseline), task=task, model=client.name, stopped=result.stopped,
                steps=result.steps, tokens_in=result.prompt_tokens,
                tokens_out=result.completion_tokens, model_said=result.final_text,
            )
            for flag in flags:
                typer.secho(f"  TEST WARNING: {visible(flag)}", fg="red")
            typer.echo(f"VERDICT: {final}  proof: {proof}")
            if flags and start:
                typer.echo(f"To go back: harness undo {start} --workspace {workspace}")
        if not no_memory:
            changed = checkpoints.changed_since(start) if checkpoints else None
            record_run(root, task, final, result.stopped, changed)
    except (RuntimeError, httpx.HTTPError) as e:
        _fail(e)
    typer.echo(f"tokens: {result.prompt_tokens} in, {result.completion_tokens} out")
    if result.final_text:
        typer.echo(f"\nFINAL: {result.final_text}")



@app.command("map")
def show_map(workspace: str = "C:/dev/sandbox", task: str = "", tokens: int = 1000) -> None:
    """Print the repo map the agent would get. Uses no model and no API tokens."""
    from pathlib import Path

    from harness.policy.engine import Policy
    from harness.repomap import build_repo_map

    root = Path(workspace)
    if not root.is_dir():
        _fail(ValueError(f"folder {workspace} does not exist"))
    found = build_repo_map(root, task, tokens, Policy(root).unreadable)
    # Plain output: rich would read [brackets] in code as colour tags.
    typer.echo(found.text or "(no files)")
    typer.echo(f"-- {found.files_shown} of {found.files_total} files, about {found.tokens} tokens")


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
