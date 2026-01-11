"""File-based signal watching for agent coordination."""

import asyncio
from pathlib import Path
from typing import Callable, Optional

from watchfiles import awatch, Change

from .models import AgentStatus, OrchestratorConfig


class SignalWatcher:
    """Watch for .done signal files to coordinate agents."""

    def __init__(
        self,
        config: OrchestratorConfig,
        on_done: Optional[Callable[[str], None]] = None,
    ):
        """Initialize signal watcher.

        Args:
            config: Orchestrator configuration.
            on_done: Callback when an agent signals done.
        """
        self.config = config
        self.on_done = on_done
        self._watch_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()

    @property
    def signal_dir(self) -> Path:
        """Get the signal directory path."""
        # Extract directory from pattern
        pattern = self.config.done_file_pattern
        parts = pattern.split("/")
        if len(parts) > 1:
            dir_name = parts[0]
        else:
            dir_name = ".orchestrator"
        return self.config.workdir / dir_name

    def ensure_signal_dir(self) -> None:
        """Ensure the signal directory exists."""
        self.signal_dir.mkdir(parents=True, exist_ok=True)

    def is_done(self, agent_id: str) -> bool:
        """Check if an agent has signaled done.

        Args:
            agent_id: Agent ID to check.

        Returns:
            True if done file exists.
        """
        done_file = self.config.get_done_file(agent_id)
        return done_file.exists()

    def mark_done(self, agent_id: str) -> None:
        """Create done signal for an agent.

        Args:
            agent_id: Agent ID to mark done.
        """
        done_file = self.config.get_done_file(agent_id)
        done_file.parent.mkdir(parents=True, exist_ok=True)
        done_file.touch()

    def clear_signals(self) -> None:
        """Clear all signal files."""
        if self.signal_dir.exists():
            for f in self.signal_dir.glob("*.done"):
                f.unlink()

    def get_done_agents(self) -> set[str]:
        """Get set of agent IDs that have signaled done.

        Returns:
            Set of done agent IDs.
        """
        done = set()
        if self.signal_dir.exists():
            for f in self.signal_dir.glob("*.done"):
                agent_id = f.stem
                done.add(agent_id)
        return done

    async def watch(self) -> None:
        """Start watching for signal files.

        This is an async generator that yields agent IDs when they
        signal done.
        """
        self.ensure_signal_dir()
        self._stop_event.clear()

        try:
            async for changes in awatch(
                self.signal_dir,
                stop_event=self._stop_event,
            ):
                for change_type, path in changes:
                    if change_type == Change.added:
                        path = Path(path)
                        if path.suffix == ".done":
                            agent_id = path.stem
                            if self.on_done:
                                self.on_done(agent_id)
        except asyncio.CancelledError:
            pass

    def start(self) -> asyncio.Task:
        """Start watching in the background.

        Returns:
            The watch task.
        """
        self._watch_task = asyncio.create_task(self.watch())
        return self._watch_task

    def stop(self) -> None:
        """Stop watching."""
        self._stop_event.set()
        if self._watch_task:
            self._watch_task.cancel()


class AgentStatusChecker:
    """Check agent status from multiple sources."""

    def __init__(
        self,
        config: OrchestratorConfig,
        signal_watcher: SignalWatcher,
    ):
        """Initialize status checker.

        Args:
            config: Orchestrator configuration.
            signal_watcher: SignalWatcher instance.
        """
        self.config = config
        self.signal_watcher = signal_watcher

    def check_agent_status(self, agent) -> AgentStatus:
        """Check the current status of an agent.

        Uses multiple signals:
        1. Done file exists -> DONE
        2. Process still running -> RUNNING
        3. Otherwise -> depends on context

        Args:
            agent: Agent to check.

        Returns:
            Current agent status.
        """
        # Check done signal first
        if self.signal_watcher.is_done(agent.full_id):
            return AgentStatus.DONE

        # If already marked as done/failed, keep that status
        if agent.status in (AgentStatus.DONE, AgentStatus.FAILED):
            return agent.status

        # If has started, check if still running
        if agent.started_at:
            return AgentStatus.RUNNING

        return AgentStatus.PENDING

    def sync_agent_status(self, agent) -> bool:
        """Sync agent status from signals.

        Args:
            agent: Agent to sync.

        Returns:
            True if status changed.
        """
        old_status = agent.status
        new_status = self.check_agent_status(agent)

        if new_status != old_status:
            agent.status = new_status
            return True
        return False

    def sync_all_agents(self) -> list:
        """Sync status for all agents.

        Returns:
            List of agents whose status changed.
        """
        changed = []
        for phase in self.config.phases:
            for agent in phase.agents:
                if self.sync_agent_status(agent):
                    changed.append(agent)
        return changed
