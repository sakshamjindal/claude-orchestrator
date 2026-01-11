"""Main Textual application for the orchestrator."""

import asyncio
from pathlib import Path
from typing import Optional

from textual.app import App

from .agent_runner import AgentRunner, PhaseRunner
from .config import load_config
from .models import AgentStatus, OrchestratorConfig, Phase
from .screens.dashboard import DashboardScreen
from .signal_watcher import AgentStatusChecker, SignalWatcher
from .tmux_manager import TmuxManager


class OrchestratorApp(App):
    """Main orchestrator TUI application."""

    TITLE = "Claude Agent Orchestrator"
    CSS = """
    Screen {
        background: $surface;
    }
    """

    def __init__(
        self,
        config: OrchestratorConfig,
        **kwargs,
    ):
        """Initialize the orchestrator app.

        Args:
            config: Orchestrator configuration.
        """
        super().__init__(**kwargs)
        self.config = config

        # Initialize managers
        self.tmux = TmuxManager(config.session_name)
        self.agent_runner = AgentRunner(
            config,
            self.tmux,
            on_status_change=self._on_agent_status_change,
        )
        self.phase_runner = PhaseRunner(
            config,
            self.tmux,
            self.agent_runner,
        )
        self.signal_watcher = SignalWatcher(
            config,
            on_done=self._on_agent_done,
        )
        self.status_checker = AgentStatusChecker(
            config,
            self.signal_watcher,
        )

        self._refresh_task: Optional[asyncio.Task] = None

    async def on_mount(self) -> None:
        """Handle app mount."""
        # Set up tmux session
        await self._setup_tmux()

        # Start signal watcher
        self.signal_watcher.start()

        # Start refresh loop
        self._refresh_task = asyncio.create_task(
            self._refresh_loop()
        )

        # Push dashboard screen
        await self.push_screen(DashboardScreen(self.config))

    async def _setup_tmux(self) -> None:
        """Set up tmux session and windows."""
        # Create session if it doesn't exist
        if not self.tmux.session_exists():
            self.tmux.create_session(str(self.config.workdir))

        # Set up windows for each phase
        for phase in self.config.phases:
            self.phase_runner.setup_phase(phase)

    async def _refresh_loop(self) -> None:
        """Periodically refresh agent status."""
        while True:
            await asyncio.sleep(2)
            self._refresh_agents()

    def _refresh_agents(self) -> None:
        """Refresh agent status from all sources."""
        # Sync status from signal files
        changed = self.status_checker.sync_all_agents()

        # Update output for running agents
        for phase in self.config.phases:
            for agent in phase.agents:
                if agent.status == AgentStatus.RUNNING:
                    agent.last_output = self.agent_runner.get_output(
                        agent,
                        lines=10,
                    )

        # Refresh dashboard if on it
        if isinstance(self.screen, DashboardScreen):
            self.screen.refresh_dashboard()

        # Check for phase completion
        self._check_phase_completion()

    def _check_phase_completion(self) -> None:
        """Check if any phases have completed."""
        for phase in self.config.phases:
            if self.phase_runner.is_phase_complete(phase):
                self.phase_runner.mark_phase_complete(phase)

    def _on_agent_status_change(self, agent) -> None:
        """Handle agent status change.

        Args:
            agent: Agent whose status changed.
        """
        # Refresh dashboard
        if isinstance(self.screen, DashboardScreen):
            self.screen.refresh_dashboard()

    def _on_agent_done(self, agent_id: str) -> None:
        """Handle agent done signal.

        Args:
            agent_id: ID of agent that completed.
        """
        agent = self.config.get_agent(agent_id)
        if agent:
            agent.status = AgentStatus.DONE
            self._on_agent_status_change(agent)

    def start_pending_agents(self) -> None:
        """Start all pending agents whose dependencies are met."""
        for phase in self.config.phases:
            if not self.phase_runner.can_start_phase(phase):
                continue

            for agent in phase.agents:
                if agent.status == AgentStatus.PENDING:
                    self.agent_runner.start_agent(agent)

    def start_phase(self, phase: Phase) -> None:
        """Start all agents in a phase.

        Args:
            phase: Phase to start.
        """
        if not self.phase_runner.can_start_phase(phase):
            pending = self.phase_runner.get_pending_deps(phase)
            self.notify(
                f"Cannot start phase {phase.id}: "
                f"waiting on {', '.join(pending)}",
                severity="warning",
            )
            return

        self.phase_runner.start_phase(phase)

    def jump_to_phase(self, phase: Phase) -> None:
        """Jump to a phase window in tmux.

        Args:
            phase: Phase to jump to.
        """
        if phase.tmux_window >= 0:
            self.tmux.select_window(phase.tmux_window)

    def jump_to_agent(self, agent) -> None:
        """Jump to an agent's pane in tmux.

        Args:
            agent: Agent to jump to.
        """
        self.agent_runner.jump_to_agent(agent)

    async def action_quit(self) -> None:
        """Quit the application."""
        # Stop refresh task
        if self._refresh_task:
            self._refresh_task.cancel()

        # Stop signal watcher
        self.signal_watcher.stop()

        await super().action_quit()


def run_app(config_path: Path) -> None:
    """Run the orchestrator app.

    Args:
        config_path: Path to configuration file.
    """
    config = load_config(config_path)
    app = OrchestratorApp(config)
    app.run()


def run_app_with_config(config: OrchestratorConfig) -> None:
    """Run the orchestrator app with a config object.

    Args:
        config: Orchestrator configuration.
    """
    app = OrchestratorApp(config)
    app.run()
