"""Agent status card widget."""

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static, Label

from ..models import Agent, AgentStatus


class AgentCard(Widget):
    """Widget displaying agent status and info."""

    DEFAULT_CSS = """
    AgentCard {
        width: 100%;
        height: auto;
        min-height: 5;
        border: solid $primary;
        margin: 1;
        padding: 1;
    }

    AgentCard.pending {
        border: solid $surface-lighten-2;
    }

    AgentCard.running {
        border: solid $warning;
    }

    AgentCard.done {
        border: solid $success;
    }

    AgentCard.failed {
        border: solid $error;
    }

    AgentCard .agent-header {
        width: 100%;
        height: 1;
    }

    AgentCard .agent-id {
        width: 8;
        text-style: bold;
    }

    AgentCard .agent-name {
        width: 1fr;
    }

    AgentCard .agent-status {
        width: 10;
        text-align: right;
    }

    AgentCard .agent-output {
        width: 100%;
        height: auto;
        max-height: 6;
        color: $text-muted;
        margin-top: 1;
    }

    AgentCard .status-pending {
        color: $text-muted;
    }

    AgentCard .status-running {
        color: $warning;
    }

    AgentCard .status-done {
        color: $success;
    }

    AgentCard .status-failed {
        color: $error;
    }
    """

    agent: reactive[Agent | None] = reactive(None)

    def __init__(
        self,
        agent: Agent,
        show_output: bool = True,
        output_lines: int = 3,
        **kwargs,
    ):
        """Initialize agent card.

        Args:
            agent: Agent to display.
            show_output: Whether to show output preview.
            output_lines: Number of output lines to show.
        """
        super().__init__(**kwargs)
        self._agent = agent
        self.show_output = show_output
        self.output_lines = output_lines

    def compose(self) -> ComposeResult:
        """Compose the widget."""
        with Horizontal(classes="agent-header"):
            yield Label(f"[{self._agent.full_id}]", classes="agent-id")
            yield Label(self._agent.name, classes="agent-name")
            yield Label(
                self._get_status_text(),
                classes=f"agent-status status-{self._agent.status.value}",
                id="status-label",
            )

        if self.show_output:
            output = self._get_output_text()
            yield Static(output, classes="agent-output", id="output")

    def _get_status_text(self) -> str:
        """Get status text with icon."""
        icon = self._agent.status_icon
        text = self._agent.status.value.upper()
        return f"{icon} {text}"

    def _get_output_text(self) -> str:
        """Get output preview text."""
        lines = self._agent.last_output[-self.output_lines:]
        if not lines:
            return "(no output)"
        return "\n".join(lines)

    def on_mount(self) -> None:
        """Set CSS class based on status."""
        self._update_classes()

    def _update_classes(self) -> None:
        """Update CSS classes based on status."""
        for status in AgentStatus:
            self.remove_class(status.value)
        self.add_class(self._agent.status.value)

    def update_agent(self, agent: Agent) -> None:
        """Update the agent and refresh display.

        Args:
            agent: Updated agent data.
        """
        self._agent = agent
        self._update_classes()

        # Update status label
        status_label = self.query_one("#status-label", Label)
        status_label.update(self._get_status_text())
        status_label.set_classes(
            f"agent-status status-{agent.status.value}"
        )

        # Update output
        if self.show_output:
            output = self.query_one("#output", Static)
            output.update(self._get_output_text())


class AgentCardCompact(Widget):
    """Compact agent status display for lists."""

    DEFAULT_CSS = """
    AgentCardCompact {
        width: 100%;
        height: 1;
        padding: 0 1;
    }

    AgentCardCompact .agent-id {
        width: 8;
    }

    AgentCardCompact .agent-name {
        width: 1fr;
    }

    AgentCardCompact .agent-status {
        width: 3;
        text-align: center;
    }

    AgentCardCompact .status-pending {
        color: $text-muted;
    }

    AgentCardCompact .status-running {
        color: $warning;
    }

    AgentCardCompact .status-done {
        color: $success;
    }

    AgentCardCompact .status-failed {
        color: $error;
    }
    """

    def __init__(self, agent: Agent, **kwargs):
        """Initialize compact agent card.

        Args:
            agent: Agent to display.
        """
        super().__init__(**kwargs)
        self._agent = agent

    def compose(self) -> ComposeResult:
        """Compose the widget."""
        with Horizontal():
            yield Label(self._agent.full_id, classes="agent-id")
            yield Label(self._agent.name, classes="agent-name")
            yield Label(
                self._agent.status_icon,
                classes=f"agent-status status-{self._agent.status.value}",
                id="status-icon",
            )

    def update_agent(self, agent: Agent) -> None:
        """Update the agent display.

        Args:
            agent: Updated agent data.
        """
        self._agent = agent
        status_icon = self.query_one("#status-icon", Label)
        status_icon.update(agent.status_icon)
        status_icon.set_classes(
            f"agent-status status-{agent.status.value}"
        )
