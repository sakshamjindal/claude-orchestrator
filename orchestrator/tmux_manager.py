"""tmux session and pane management."""

import subprocess
from dataclasses import dataclass
from typing import Optional


@dataclass
class PaneInfo:
    """Information about a tmux pane."""

    window: int
    pane: int
    pid: int
    active: bool
    title: str


class TmuxError(Exception):
    """Error executing tmux command."""

    pass


class TmuxManager:
    """Manage tmux sessions, windows, and panes."""

    def __init__(self, session_name: str):
        """Initialize tmux manager.

        Args:
            session_name: Name of the tmux session.
        """
        self.session = session_name

    def _run(
        self,
        args: list[str],
        check: bool = True,
        capture: bool = True,
    ) -> subprocess.CompletedProcess:
        """Run a tmux command.

        Args:
            args: Command arguments (without 'tmux').
            check: Raise on non-zero exit.
            capture: Capture stdout/stderr.

        Returns:
            CompletedProcess result.

        Raises:
            TmuxError: If command fails and check=True.
        """
        cmd = ["tmux"] + args
        try:
            result = subprocess.run(
                cmd,
                check=check,
                capture_output=capture,
                text=True,
            )
            return result
        except subprocess.CalledProcessError as e:
            raise TmuxError(
                f"tmux command failed: {' '.join(cmd)}\n"
                f"stderr: {e.stderr}"
            ) from e

    def session_exists(self) -> bool:
        """Check if the session exists."""
        result = self._run(
            ["has-session", "-t", self.session],
            check=False,
        )
        return result.returncode == 0

    def create_session(self, start_dir: Optional[str] = None) -> None:
        """Create a new tmux session.

        Args:
            start_dir: Starting directory for the session.
        """
        args = [
            "new-session",
            "-d",
            "-s", self.session,
            "-n", "dashboard",
        ]
        if start_dir:
            args.extend(["-c", start_dir])
        self._run(args)

    def kill_session(self) -> None:
        """Kill the tmux session."""
        if self.session_exists():
            self._run(["kill-session", "-t", self.session])

    def create_window(
        self,
        name: str,
        start_dir: Optional[str] = None,
    ) -> int:
        """Create a new window in the session.

        Args:
            name: Window name.
            start_dir: Starting directory.

        Returns:
            Window index.
        """
        args = ["new-window", "-t", self.session, "-n", name, "-P", "-F", "#{window_index}"]
        if start_dir:
            args.extend(["-c", start_dir])
        result = self._run(args)
        return int(result.stdout.strip())

    def split_pane(
        self,
        window: int,
        vertical: bool = True,
        start_dir: Optional[str] = None,
        percentage: int = 50,
    ) -> int:
        """Split a pane in the window.

        Args:
            window: Window index.
            vertical: Split vertically (side by side) if True.
            start_dir: Starting directory.
            percentage: Size percentage for new pane.

        Returns:
            New pane index.
        """
        target = f"{self.session}:{window}"
        args = [
            "split-window",
            "-t", target,
            "-v" if not vertical else "-h",
            "-p", str(percentage),
            "-P", "-F", "#{pane_index}",
        ]
        if start_dir:
            args.extend(["-c", start_dir])
        result = self._run(args)
        return int(result.stdout.strip())

    def send_keys(
        self,
        window: int,
        pane: int,
        keys: str,
        enter: bool = True,
    ) -> None:
        """Send keys to a pane.

        Args:
            window: Window index.
            pane: Pane index.
            keys: Keys/text to send.
            enter: Press Enter after sending.
        """
        target = f"{self.session}:{window}.{pane}"
        args = ["send-keys", "-t", target, keys]
        if enter:
            args.append("Enter")
        self._run(args)

    def capture_pane(
        self,
        window: int,
        pane: int,
        lines: int = 50,
        start: int = -50,
    ) -> str:
        """Capture pane output.

        Args:
            window: Window index.
            pane: Pane index.
            lines: Number of lines to capture.
            start: Starting line (negative for from end).

        Returns:
            Captured pane content.
        """
        target = f"{self.session}:{window}.{pane}"
        result = self._run([
            "capture-pane",
            "-t", target,
            "-p",
            "-S", str(start),
            "-E", str(start + lines),
        ])
        return result.stdout

    def select_window(self, window: int) -> None:
        """Select a window.

        Args:
            window: Window index.
        """
        target = f"{self.session}:{window}"
        self._run(["select-window", "-t", target])

    def select_pane(self, window: int, pane: int) -> None:
        """Select a pane.

        Args:
            window: Window index.
            pane: Pane index.
        """
        target = f"{self.session}:{window}.{pane}"
        self._run(["select-pane", "-t", target])

    def get_pane_pid(self, window: int, pane: int) -> Optional[int]:
        """Get the PID of the process in a pane.

        Args:
            window: Window index.
            pane: Pane index.

        Returns:
            Process PID or None.
        """
        target = f"{self.session}:{window}.{pane}"
        result = self._run(
            ["display-message", "-t", target, "-p", "#{pane_pid}"],
            check=False,
        )
        if result.returncode == 0 and result.stdout.strip():
            try:
                return int(result.stdout.strip())
            except ValueError:
                return None
        return None

    def is_pane_running(self, window: int, pane: int) -> bool:
        """Check if a process is running in the pane.

        Args:
            window: Window index.
            pane: Pane index.

        Returns:
            True if a process is running.
        """
        pid = self.get_pane_pid(window, pane)
        if pid is None:
            return False
        # Check if shell has child processes
        result = subprocess.run(
            ["pgrep", "-P", str(pid)],
            capture_output=True,
        )
        return result.returncode == 0

    def list_panes(self, window: int) -> list[PaneInfo]:
        """List all panes in a window.

        Args:
            window: Window index.

        Returns:
            List of pane info.
        """
        target = f"{self.session}:{window}"
        fmt = "#{pane_index}:#{pane_pid}:#{pane_active}:#{pane_title}"
        result = self._run(
            ["list-panes", "-t", target, "-F", fmt],
            check=False,
        )
        if result.returncode != 0:
            return []

        panes = []
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            parts = line.split(":", 3)
            if len(parts) >= 3:
                panes.append(PaneInfo(
                    window=window,
                    pane=int(parts[0]),
                    pid=int(parts[1]) if parts[1] else 0,
                    active=parts[2] == "1",
                    title=parts[3] if len(parts) > 3 else "",
                ))
        return panes

    def set_pane_title(self, window: int, pane: int, title: str) -> None:
        """Set the title of a pane.

        Args:
            window: Window index.
            pane: Pane index.
            title: New title.
        """
        target = f"{self.session}:{window}.{pane}"
        self._run([
            "select-pane",
            "-t", target,
            "-T", title,
        ])

    def resize_pane(
        self,
        window: int,
        pane: int,
        width: Optional[int] = None,
        height: Optional[int] = None,
    ) -> None:
        """Resize a pane.

        Args:
            window: Window index.
            pane: Pane index.
            width: New width (columns).
            height: New height (rows).
        """
        target = f"{self.session}:{window}.{pane}"
        args = ["resize-pane", "-t", target]
        if width:
            args.extend(["-x", str(width)])
        if height:
            args.extend(["-y", str(height)])
        self._run(args)

    def attach(self) -> None:
        """Attach to the tmux session."""
        # This should be run directly, not captured
        subprocess.run(["tmux", "attach-session", "-t", self.session])

    def layout_even(self, window: int, horizontal: bool = True) -> None:
        """Apply even layout to window panes.

        Args:
            window: Window index.
            horizontal: Use even-horizontal layout.
        """
        target = f"{self.session}:{window}"
        layout = "even-horizontal" if horizontal else "even-vertical"
        self._run(["select-layout", "-t", target, layout])

    def layout_tiled(self, window: int) -> None:
        """Apply tiled layout to window panes.

        Args:
            window: Window index.
        """
        target = f"{self.session}:{window}"
        self._run(["select-layout", "-t", target, "tiled"])
