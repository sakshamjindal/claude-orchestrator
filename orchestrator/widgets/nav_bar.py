"""Navigation bar widget."""

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Static


class NavBar(Widget):
    """Navigation bar showing keybindings."""

    DEFAULT_CSS = """
    NavBar {
        width: 100%;
        height: 1;
        dock: bottom;
        background: $surface;
        border-top: solid $primary-darken-2;
    }

    NavBar Horizontal {
        width: 100%;
        height: 1;
    }

    NavBar .nav-item {
        padding: 0 1;
    }

    NavBar .nav-key {
        text-style: bold;
        color: $accent;
    }

    NavBar .nav-desc {
        color: $text-muted;
    }
    """

    def __init__(
        self,
        items: list[tuple[str, str]] | None = None,
        **kwargs,
    ):
        """Initialize nav bar.

        Args:
            items: List of (key, description) tuples.
        """
        super().__init__(**kwargs)
        self.items = items or [
            ("d", "Dashboard"),
            ("0-9", "Phase"),
            ("s", "Start"),
            ("a", "Abort"),
            ("r", "Refresh"),
            ("q", "Quit"),
        ]

    def compose(self) -> ComposeResult:
        """Compose the widget."""
        with Horizontal():
            for key, desc in self.items:
                yield Static(
                    f"[bold]{key}[/bold]:{desc}",
                    classes="nav-item",
                    markup=True,
                )


class HeaderBar(Widget):
    """Header bar showing project info."""

    DEFAULT_CSS = """
    HeaderBar {
        width: 100%;
        height: 1;
        dock: top;
        background: $primary;
        color: $text;
        text-style: bold;
    }

    HeaderBar Horizontal {
        width: 100%;
        height: 1;
        padding: 0 1;
    }

    HeaderBar .header-title {
        width: 1fr;
    }

    HeaderBar .header-status {
        width: auto;
    }
    """

    def __init__(
        self,
        title: str = "Orchestrator",
        status: str = "",
        **kwargs,
    ):
        """Initialize header bar.

        Args:
            title: Header title.
            status: Status text.
        """
        super().__init__(**kwargs)
        self._title = title
        self._status = status

    def compose(self) -> ComposeResult:
        """Compose the widget."""
        with Horizontal():
            yield Static(
                f" {self._title}",
                classes="header-title",
                id="header-title",
            )
            yield Static(
                self._status,
                classes="header-status",
                id="header-status",
            )

    def set_title(self, title: str) -> None:
        """Update the title.

        Args:
            title: New title.
        """
        self._title = title
        title_widget = self.query_one("#header-title", Static)
        title_widget.update(f" {title}")

    def set_status(self, status: str) -> None:
        """Update the status.

        Args:
            status: New status text.
        """
        self._status = status
        status_widget = self.query_one("#header-status", Static)
        status_widget.update(status)
