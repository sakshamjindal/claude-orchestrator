"""Phase progress bar widget."""

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label, ProgressBar

from ..models import Phase, AgentStatus


class PhaseBar(Widget):
    """Widget showing phase progress."""

    DEFAULT_CSS = """
    PhaseBar {
        width: 100%;
        height: 3;
        padding: 0 1;
        border: solid $primary-darken-2;
        margin-bottom: 1;
    }

    PhaseBar.pending {
        border: solid $surface-lighten-2;
    }

    PhaseBar.running {
        border: solid $warning;
    }

    PhaseBar.done {
        border: solid $success;
    }

    PhaseBar.failed {
        border: solid $error;
    }

    PhaseBar .phase-header {
        width: 100%;
        height: 1;
    }

    PhaseBar .phase-id {
        width: 4;
        text-style: bold;
    }

    PhaseBar .phase-name {
        width: 1fr;
    }

    PhaseBar .phase-progress-text {
        width: 8;
        text-align: right;
    }

    PhaseBar .phase-status {
        width: 3;
        text-align: center;
    }

    PhaseBar ProgressBar {
        width: 100%;
        height: 1;
        margin-top: 1;
    }

    PhaseBar .status-pending {
        color: $text-muted;
    }

    PhaseBar .status-running {
        color: $warning;
    }

    PhaseBar .status-done {
        color: $success;
    }

    PhaseBar .status-failed {
        color: $error;
    }
    """

    def __init__(self, phase: Phase, **kwargs):
        """Initialize phase bar.

        Args:
            phase: Phase to display.
        """
        super().__init__(**kwargs)
        self._phase = phase

    def compose(self) -> ComposeResult:
        """Compose the widget."""
        done, total = self._phase.progress

        with Horizontal(classes="phase-header"):
            yield Label(f"[{self._phase.id}]", classes="phase-id")
            yield Label(self._phase.name, classes="phase-name")
            yield Label(
                f"{done}/{total}",
                classes="phase-progress-text",
                id="progress-text",
            )
            yield Label(
                self._phase.status_icon,
                classes=f"phase-status status-{self._phase.status.value}",
                id="status-icon",
            )

        yield ProgressBar(
            total=total,
            show_eta=False,
            show_percentage=False,
            id="progress-bar",
        )

    def on_mount(self) -> None:
        """Initialize progress bar value."""
        done, _ = self._phase.progress
        bar = self.query_one("#progress-bar", ProgressBar)
        bar.advance(done)
        self._update_classes()

    def _update_classes(self) -> None:
        """Update CSS classes based on status."""
        for status in AgentStatus:
            self.remove_class(status.value)
        self.add_class(self._phase.status.value)

    def update_phase(self, phase: Phase) -> None:
        """Update the phase display.

        Args:
            phase: Updated phase data.
        """
        self._phase = phase
        done, total = phase.progress
        self._update_classes()

        # Update progress text
        progress_text = self.query_one("#progress-text", Label)
        progress_text.update(f"{done}/{total}")

        # Update status icon
        status_icon = self.query_one("#status-icon", Label)
        status_icon.update(phase.status_icon)
        status_icon.set_classes(
            f"phase-status status-{phase.status.value}"
        )

        # Update progress bar
        bar = self.query_one("#progress-bar", ProgressBar)
        bar.update(total=total, progress=done)
