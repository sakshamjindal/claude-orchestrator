"""Dashboard screen for the orchestrator."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Static

from ..models import AgentStatus, OrchestratorConfig, Phase
from ..widgets.agent_card import AgentCard
from ..widgets.nav_bar import HeaderBar
from ..widgets.phase_bar import PhaseBar


def _sanitize_id(agent_id: str) -> str:
    """Sanitize agent ID for use in CSS selectors.

    Replaces periods with hyphens since CSS IDs cannot contain periods.
    """
    return agent_id.replace(".", "-")


class DashboardScreen(Screen):
    """Main dashboard showing all phases and agents."""

    BINDINGS = [
        Binding("d", "dashboard", "Dashboard", show=True),
        Binding("r", "refresh", "Refresh", show=True),
        Binding("s", "start_pending", "Start", show=True),
        Binding("a", "abort_agent", "Abort", show=True),
        Binding("q", "quit", "Quit", show=True),
        Binding("0", "goto_phase('0')", "Phase 0", show=False),
        Binding("1", "goto_phase('1')", "Phase 1", show=False),
        Binding("2", "goto_phase('2')", "Phase 2", show=False),
        Binding("3", "goto_phase('3')", "Phase 3", show=False),
        Binding("4", "goto_phase('4')", "Phase 4", show=False),
        Binding("5", "goto_phase('5')", "Phase 5", show=False),
        Binding("6", "goto_phase('6')", "Phase 6", show=False),
        Binding("7", "goto_phase('7')", "Phase 7", show=False),
        Binding("8", "goto_phase('8')", "Phase 8", show=False),
        Binding("9", "goto_phase('9')", "Phase 9", show=False),
    ]

    DEFAULT_CSS = """
    DashboardScreen {
        layout: vertical;
    }

    DashboardScreen #main-content {
        width: 100%;
        height: 1fr;
        padding: 1;
    }

    DashboardScreen .phase-section {
        width: 100%;
        height: auto;
        margin-bottom: 2;
    }

    DashboardScreen .agents-container {
        width: 100%;
        height: auto;
        padding-left: 2;
    }

    DashboardScreen .summary-bar {
        width: 100%;
        height: 1;
        dock: bottom;
        background: $surface-darken-1;
        padding: 0 1;
    }
    """

    def __init__(
        self,
        config: OrchestratorConfig,
        **kwargs,
    ):
        """Initialize dashboard screen.

        Args:
            config: Orchestrator configuration.
        """
        super().__init__(**kwargs)
        self.config = config

    def compose(self) -> ComposeResult:
        """Compose the dashboard."""
        # Header
        yield HeaderBar(
            title=f"Orchestrator - {self.config.project}",
            status=self._get_summary_text(),
        )

        # Main scrollable content
        with VerticalScroll(id="main-content"):
            for phase in self.config.phases:
                yield from self._compose_phase(phase)

        # Summary bar
        yield Static(
            self._get_summary_text(),
            classes="summary-bar",
            id="summary-bar",
        )

        # Footer with keybindings
        yield Footer()

    def _compose_phase(self, phase: Phase) -> ComposeResult:
        """Compose a phase section.

        Args:
            phase: Phase to render.

        Yields:
            Phase widgets.
        """
        with Container(classes="phase-section", id=f"phase-{phase.id}"):
            yield PhaseBar(phase, id=f"phase-bar-{phase.id}")

            with Vertical(classes="agents-container"):
                for agent in phase.agents:
                    yield AgentCard(
                        agent,
                        show_output=True,
                        output_lines=3,
                        id=f"agent-card-{_sanitize_id(agent.full_id)}",
                    )

    def _get_summary_text(self) -> str:
        """Get summary text for the status bar."""
        total_agents = sum(
            len(p.agents) for p in self.config.phases
        )
        done_agents = sum(
            1 for p in self.config.phases
            for a in p.agents
            if a.status == AgentStatus.DONE
        )
        running_agents = sum(
            1 for p in self.config.phases
            for a in p.agents
            if a.status == AgentStatus.RUNNING
        )
        failed_agents = sum(
            1 for p in self.config.phases
            for a in p.agents
            if a.status == AgentStatus.FAILED
        )

        parts = [f"Agents: {done_agents}/{total_agents} done"]
        if running_agents:
            parts.append(f"{running_agents} running")
        if failed_agents:
            parts.append(f"{failed_agents} failed")

        return " | ".join(parts)

    def refresh_dashboard(self) -> None:
        """Refresh all widgets with current data."""
        # Update phase bars
        for phase in self.config.phases:
            try:
                phase_bar = self.query_one(
                    f"#phase-bar-{phase.id}",
                    PhaseBar,
                )
                phase_bar.update_phase(phase)
            except Exception:
                pass

            # Update agent cards
            for agent in phase.agents:
                try:
                    agent_card = self.query_one(
                        f"#agent-card-{_sanitize_id(agent.full_id)}",
                        AgentCard,
                    )
                    agent_card.update_agent(agent)
                except Exception:
                    pass

        # Update summary bar
        try:
            summary = self.query_one("#summary-bar", Static)
            summary.update(self._get_summary_text())
        except Exception:
            pass

        # Update header
        try:
            header = self.query_one(HeaderBar)
            header.set_status(self._get_summary_text())
        except Exception:
            pass

    def action_refresh(self) -> None:
        """Refresh the dashboard."""
        self.refresh_dashboard()

    def action_dashboard(self) -> None:
        """Go to dashboard (already here)."""
        pass

    def action_start_pending(self) -> None:
        """Start pending agents."""
        self.app.start_pending_agents()

    def action_abort_agent(self) -> None:
        """Abort selected agent."""
        # TODO: Implement agent selection
        pass

    def action_goto_phase(self, phase_id: str) -> None:
        """Jump to a phase window in tmux.

        Args:
            phase_id: Phase ID to jump to.
        """
        phase = self.config.get_phase(phase_id)
        if phase and phase.tmux_window >= 0:
            self.app.jump_to_phase(phase)


class AgentDetailScreen(Screen):
    """Full-screen view of a single agent."""

    BINDINGS = [
        Binding("d", "dashboard", "Dashboard", show=True),
        Binding("escape", "dashboard", "Back", show=True),
        Binding("r", "refresh", "Refresh", show=True),
    ]

    DEFAULT_CSS = """
    AgentDetailScreen {
        layout: vertical;
    }

    AgentDetailScreen #agent-info {
        width: 100%;
        height: 5;
        padding: 1;
        border-bottom: solid $primary-darken-2;
    }

    AgentDetailScreen #agent-output {
        width: 100%;
        height: 1fr;
        padding: 1;
    }
    """

    def __init__(self, agent, **kwargs):
        """Initialize agent detail screen.

        Args:
            agent: Agent to display.
        """
        super().__init__(**kwargs)
        self.agent = agent

    def compose(self) -> ComposeResult:
        """Compose the screen."""
        yield HeaderBar(
            title=f"[{self.agent.full_id}] {self.agent.name}",
            status=f"{self.agent.status_icon} {self.agent.status.value}",
        )

        with Container(id="agent-info"):
            yield Static(
                self._get_info_text(),
                id="info-text",
            )

        with VerticalScroll(id="agent-output"):
            yield Static(
                self._get_output_text(),
                id="output-text",
            )

        yield Footer()

    def _get_info_text(self) -> str:
        """Get agent info text."""
        lines = [
            f"Mode: {self.agent.mode.value}",
            f"Phase: {self.agent.phase_id}",
        ]
        if self.agent.started_at:
            lines.append(f"Started: {self.agent.started_at}")
        if self.agent.duration:
            lines.append(f"Duration: {self.agent.duration:.1f}s")
        if self.agent.scope:
            lines.append(f"Scope: {', '.join(self.agent.scope)}")
        return "\n".join(lines)

    def _get_output_text(self) -> str:
        """Get agent output text."""
        if not self.agent.last_output:
            return "(no output captured)"
        return "\n".join(self.agent.last_output)

    def action_dashboard(self) -> None:
        """Return to dashboard."""
        self.app.pop_screen()

    def action_refresh(self) -> None:
        """Refresh the display."""
        info = self.query_one("#info-text", Static)
        info.update(self._get_info_text())

        output = self.query_one("#output-text", Static)
        output.update(self._get_output_text())
