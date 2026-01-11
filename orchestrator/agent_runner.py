"""Agent runner for spawning and managing Claude agents."""

import shlex
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .models import Agent, AgentMode, AgentStatus, OrchestratorConfig
from .tmux_manager import TmuxManager


class AgentRunner:
    """Manages Claude agent execution in tmux panes."""

    def __init__(
        self,
        config: OrchestratorConfig,
        tmux: TmuxManager,
        on_status_change: Optional[Callable[[Agent], None]] = None,
    ):
        """Initialize agent runner.

        Args:
            config: Orchestrator configuration.
            tmux: TmuxManager instance.
            on_status_change: Callback when agent status changes.
        """
        self.config = config
        self.tmux = tmux
        self.on_status_change = on_status_change

    def _build_command(self, agent: Agent) -> str:
        """Build the claude command for an agent.

        Args:
            agent: Agent to build command for.

        Returns:
            Command string to execute.
        """
        if agent.mode == AgentMode.ONESHOT:
            # One-shot mode: claude -p "prompt"
            prompt = agent.prompt.replace('"', '\\"')
            cmd = f'claude -p "{prompt}"'
        else:
            # Interactive mode: just claude
            cmd = "claude"

        return cmd

    def _build_done_command(self, agent: Agent) -> str:
        """Build command to create done signal file.

        Args:
            agent: Agent to create done command for.

        Returns:
            Command to create .done file.
        """
        done_file = self.config.get_done_file(agent.full_id)
        return f"touch {shlex.quote(str(done_file))}"

    def start_agent(self, agent: Agent) -> None:
        """Start an agent in its assigned tmux pane.

        Args:
            agent: Agent to start.
        """
        if agent.tmux_window < 0 or agent.tmux_pane < 0:
            raise ValueError(
                f"Agent {agent.id} not assigned to a tmux pane"
            )

        # Set pane title
        self.tmux.set_pane_title(
            agent.tmux_window,
            agent.tmux_pane,
            f"[{agent.full_id}] {agent.name}",
        )

        # Change to workdir
        self.tmux.send_keys(
            agent.tmux_window,
            agent.tmux_pane,
            f"cd {shlex.quote(str(self.config.workdir))}",
        )

        # Build and send the command
        cmd = self._build_command(agent)

        if agent.mode == AgentMode.ONESHOT:
            # For oneshot, chain with done signal
            done_cmd = self._build_done_command(agent)
            full_cmd = f"{cmd} && {done_cmd}"
            self.tmux.send_keys(
                agent.tmux_window,
                agent.tmux_pane,
                full_cmd,
            )
        else:
            # For interactive, just start claude
            self.tmux.send_keys(
                agent.tmux_window,
                agent.tmux_pane,
                cmd,
            )

        # Update agent state
        agent.status = AgentStatus.RUNNING
        agent.started_at = datetime.now()
        agent.pid = self.tmux.get_pane_pid(
            agent.tmux_window,
            agent.tmux_pane,
        )

        if self.on_status_change:
            self.on_status_change(agent)

    def start_interactive(self, agent: Agent) -> None:
        """Start an agent in interactive mode.

        Args:
            agent: Agent to start.
        """
        agent.mode = AgentMode.INTERACTIVE
        self.start_agent(agent)

    def start_oneshot(self, agent: Agent) -> None:
        """Start an agent in one-shot mode.

        Args:
            agent: Agent to start.
        """
        agent.mode = AgentMode.ONESHOT
        self.start_agent(agent)

    def is_running(self, agent: Agent) -> bool:
        """Check if an agent is still running.

        Args:
            agent: Agent to check.

        Returns:
            True if agent process is running.
        """
        if agent.tmux_window < 0 or agent.tmux_pane < 0:
            return False
        return self.tmux.is_pane_running(
            agent.tmux_window,
            agent.tmux_pane,
        )

    def get_output(self, agent: Agent, lines: int = 20) -> list[str]:
        """Get recent output from an agent's pane.

        Args:
            agent: Agent to get output from.
            lines: Number of lines to capture.

        Returns:
            List of output lines.
        """
        if agent.tmux_window < 0 or agent.tmux_pane < 0:
            return []

        output = self.tmux.capture_pane(
            agent.tmux_window,
            agent.tmux_pane,
            lines=lines,
        )
        return [
            line for line in output.split("\n")
            if line.strip()
        ]

    def send_input(self, agent: Agent, text: str) -> None:
        """Send input to an interactive agent.

        Args:
            agent: Agent to send input to.
            text: Text to send.
        """
        if agent.tmux_window < 0 or agent.tmux_pane < 0:
            return

        self.tmux.send_keys(
            agent.tmux_window,
            agent.tmux_pane,
            text,
        )

    def mark_done(self, agent: Agent, success: bool = True) -> None:
        """Mark an agent as done.

        Args:
            agent: Agent to mark done.
            success: Whether agent completed successfully.
        """
        agent.status = AgentStatus.DONE if success else AgentStatus.FAILED
        agent.finished_at = datetime.now()
        agent.exit_code = 0 if success else 1

        # Create done signal file
        done_file = self.config.get_done_file(agent.full_id)
        done_file.parent.mkdir(parents=True, exist_ok=True)
        done_file.touch()

        if self.on_status_change:
            self.on_status_change(agent)

    def abort_agent(self, agent: Agent) -> None:
        """Abort a running agent.

        Args:
            agent: Agent to abort.
        """
        if agent.tmux_window < 0 or agent.tmux_pane < 0:
            return

        # Send Ctrl+C to interrupt
        self.tmux.send_keys(
            agent.tmux_window,
            agent.tmux_pane,
            "C-c",
            enter=False,
        )

        agent.status = AgentStatus.FAILED
        agent.finished_at = datetime.now()

        if self.on_status_change:
            self.on_status_change(agent)

    def jump_to_agent(self, agent: Agent) -> None:
        """Jump to an agent's pane.

        Args:
            agent: Agent to jump to.
        """
        if agent.tmux_window < 0:
            return

        self.tmux.select_window(agent.tmux_window)
        if agent.tmux_pane >= 0:
            self.tmux.select_pane(agent.tmux_window, agent.tmux_pane)


class PhaseRunner:
    """Manages phase execution and coordination."""

    def __init__(
        self,
        config: OrchestratorConfig,
        tmux: TmuxManager,
        agent_runner: AgentRunner,
    ):
        """Initialize phase runner.

        Args:
            config: Orchestrator configuration.
            tmux: TmuxManager instance.
            agent_runner: AgentRunner instance.
        """
        self.config = config
        self.tmux = tmux
        self.agent_runner = agent_runner
        self._completed_phases: set[str] = set()

    def setup_phase(self, phase) -> None:
        """Set up tmux window and panes for a phase.

        Args:
            phase: Phase to set up.
        """
        # Create window for the phase
        window = self.tmux.create_window(
            f"Phase {phase.id}: {phase.name}",
            start_dir=str(self.config.workdir),
        )
        phase.tmux_window = window

        # Create panes for each agent (first agent uses the initial pane)
        for i, agent in enumerate(phase.agents):
            if i == 0:
                agent.tmux_window = window
                agent.tmux_pane = 0
            else:
                # Split existing pane
                pane = self.tmux.split_pane(
                    window,
                    vertical=(i % 2 == 1),  # Alternate split direction
                    start_dir=str(self.config.workdir),
                )
                agent.tmux_window = window
                agent.tmux_pane = pane

        # Apply tiled layout if multiple panes
        if len(phase.agents) > 1:
            self.tmux.layout_tiled(window)

    def start_phase(self, phase) -> None:
        """Start all agents in a phase.

        Args:
            phase: Phase to start.
        """
        for agent in phase.agents:
            self.agent_runner.start_agent(agent)

    def is_phase_complete(self, phase) -> bool:
        """Check if a phase is complete.

        Args:
            phase: Phase to check.

        Returns:
            True if all agents are done.
        """
        return all(
            agent.status == AgentStatus.DONE
            for agent in phase.agents
        )

    def can_start_phase(self, phase) -> bool:
        """Check if a phase can be started.

        Args:
            phase: Phase to check.

        Returns:
            True if all dependencies are satisfied.
        """
        return phase.can_start(self._completed_phases)

    def mark_phase_complete(self, phase) -> None:
        """Mark a phase as complete.

        Args:
            phase: Phase to mark complete.
        """
        self._completed_phases.add(phase.id)

    def get_pending_deps(self, phase) -> list[str]:
        """Get unsatisfied dependencies for a phase.

        Args:
            phase: Phase to check.

        Returns:
            List of pending dependency phase IDs.
        """
        return [
            dep for dep in phase.depends_on
            if dep not in self._completed_phases
        ]
