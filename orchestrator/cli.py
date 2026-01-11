"""CLI entry point for the orchestrator."""

from pathlib import Path

import click

from .app import run_app, run_app_with_config
from .config import (
    create_default_config,
    load_config,
    save_config,
)
from .models import AgentStatus
from .signal_watcher import SignalWatcher
from .tmux_manager import TmuxManager


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """Claude Agent Orchestrator - TUI for parallel Claude agents."""
    pass


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=False, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
@click.option(
    "--project",
    "-p",
    default=None,
    help="Project name (defaults to directory name)",
)
def init(config_path: Path, project: str):
    """Initialize orchestrator configuration."""
    if config_path.exists():
        click.confirm(
            f"{config_path} already exists. Overwrite?",
            abort=True,
        )

    workdir = Path.cwd()
    if project is None:
        project = workdir.name

    config = create_default_config(project, workdir)
    save_config(config, config_path)

    click.echo(f"Created {config_path}")
    click.echo(f"Project: {project}")
    click.echo(f"Workdir: {workdir}")
    click.echo()
    click.echo("Edit the configuration file to add phases and agents.")
    click.echo("Then run: orchestrator start")


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
@click.option(
    "--phase",
    "-p",
    "start_phase",
    default=None,
    help="Start specific phase only",
)
def start(config_path: Path, start_phase: str | None):
    """Start the orchestrator TUI."""
    config = load_config(config_path)

    if start_phase:
        phase = config.get_phase(start_phase)
        if not phase:
            click.echo(f"Phase {start_phase} not found", err=True)
            raise SystemExit(1)

    run_app_with_config(config)


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
def status(config_path: Path):
    """Show orchestrator status without TUI."""
    config = load_config(config_path)
    signal_watcher = SignalWatcher(config)

    click.echo(f"Project: {config.project}")
    click.echo(f"Session: {config.session_name}")
    click.echo()

    for phase in config.phases:
        done, total = phase.progress
        status_icon = phase.status_icon

        # Check tmux session
        tmux = TmuxManager(config.session_name)
        session_exists = tmux.session_exists()

        click.echo(f"{status_icon} Phase {phase.id}: {phase.name}")
        click.echo(f"  Progress: {done}/{total} agents")

        if phase.depends_on:
            click.echo(f"  Depends on: {', '.join(phase.depends_on)}")

        for agent in phase.agents:
            # Check if done file exists
            is_done = signal_watcher.is_done(agent.full_id)
            if is_done:
                agent.status = AgentStatus.DONE

            agent_icon = agent.status_icon
            click.echo(
                f"    {agent_icon} [{agent.full_id}] {agent.name}"
            )

        click.echo()

    if session_exists:
        click.echo("tmux session exists. Attach with:")
        click.echo(f"  tmux attach -t {config.session_name}")
    else:
        click.echo("No tmux session. Start with:")
        click.echo("  orchestrator start")


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
@click.confirmation_option(
    prompt="Are you sure you want to abort all agents?",
)
def abort(config_path: Path):
    """Abort all running agents."""
    config = load_config(config_path)
    tmux = TmuxManager(config.session_name)

    if not tmux.session_exists():
        click.echo("No tmux session running")
        return

    click.echo("Killing tmux session...")
    tmux.kill_session()
    click.echo("Done")


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
def clean(config_path: Path):
    """Clean signal files and reset state."""
    config = load_config(config_path)
    signal_watcher = SignalWatcher(config)

    click.echo("Cleaning signal files...")
    signal_watcher.clear_signals()
    click.echo("Done")


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default="orchestrator.yaml",
    help="Configuration file path",
)
def attach(config_path: Path):
    """Attach to the tmux session."""
    config = load_config(config_path)
    tmux = TmuxManager(config.session_name)

    if not tmux.session_exists():
        click.echo("No tmux session running. Start with:")
        click.echo("  orchestrator start")
        raise SystemExit(1)

    tmux.attach()


def main():
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()
