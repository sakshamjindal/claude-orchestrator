"""Data models for the orchestrator."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


class AgentStatus(Enum):
    """Status of an agent."""

    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class AgentMode(Enum):
    """Mode of agent execution."""

    INTERACTIVE = "interactive"  # claude CLI
    ONESHOT = "oneshot"  # claude -p "prompt"


@dataclass
class Agent:
    """Represents a Claude agent in the orchestrator."""

    id: str  # e.g., "1.1", "1.2", "0"
    name: str
    prompt: str
    scope: list[str] = field(default_factory=list)
    mode: AgentMode = AgentMode.INTERACTIVE
    status: AgentStatus = AgentStatus.PENDING
    phase_id: str = ""
    tmux_window: int = -1
    tmux_pane: int = -1
    pid: Optional[int] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    exit_code: Optional[int] = None
    last_output: list[str] = field(default_factory=list)
    files_changed: list[str] = field(default_factory=list)

    @property
    def full_id(self) -> str:
        """Return the full agent ID including phase."""
        if self.phase_id and not self.id.startswith(self.phase_id):
            return f"{self.phase_id}.{self.id}"
        return self.id

    @property
    def status_icon(self) -> str:
        """Return status icon for display."""
        icons = {
            AgentStatus.PENDING: "○",
            AgentStatus.RUNNING: "●",
            AgentStatus.DONE: "✓",
            AgentStatus.FAILED: "✗",
        }
        return icons.get(self.status, "?")

    @property
    def duration(self) -> Optional[float]:
        """Return duration in seconds if started."""
        if not self.started_at:
            return None
        end = self.finished_at or datetime.now()
        return (end - self.started_at).total_seconds()


@dataclass
class Phase:
    """Represents a development phase with multiple agents."""

    id: str  # e.g., "0", "1", "2"
    name: str
    agents: list[Agent] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    tmux_window: int = -1

    @property
    def status(self) -> AgentStatus:
        """Return aggregate status of the phase."""
        if not self.agents:
            return AgentStatus.PENDING

        statuses = [a.status for a in self.agents]

        if all(s == AgentStatus.DONE for s in statuses):
            return AgentStatus.DONE
        if any(s == AgentStatus.FAILED for s in statuses):
            return AgentStatus.FAILED
        if any(s == AgentStatus.RUNNING for s in statuses):
            return AgentStatus.RUNNING
        return AgentStatus.PENDING

    @property
    def progress(self) -> tuple[int, int]:
        """Return (completed, total) agent count."""
        done = sum(
            1 for a in self.agents if a.status == AgentStatus.DONE
        )
        return (done, len(self.agents))

    @property
    def status_icon(self) -> str:
        """Return status icon for display."""
        icons = {
            AgentStatus.PENDING: "○",
            AgentStatus.RUNNING: "●",
            AgentStatus.DONE: "✓",
            AgentStatus.FAILED: "✗",
        }
        return icons.get(self.status, "?")

    def can_start(self, completed_phases: set[str]) -> bool:
        """Check if all dependencies are satisfied."""
        return all(dep in completed_phases for dep in self.depends_on)


@dataclass
class OrchestratorConfig:
    """Configuration for the orchestrator."""

    project: str
    workdir: Path
    phases: list[Phase] = field(default_factory=list)
    done_file_pattern: str = ".orchestrator/{agent_id}.done"
    output_file_pattern: str = ".orchestrator/{agent_id}.log"
    session_name: str = ""

    def __post_init__(self):
        """Initialize derived fields."""
        if isinstance(self.workdir, str):
            self.workdir = Path(self.workdir)
        if not self.session_name:
            self.session_name = f"orchestrator-{self.project}"

    def get_done_file(self, agent_id: str) -> Path:
        """Get path to done file for an agent."""
        return self.workdir / self.done_file_pattern.format(
            agent_id=agent_id
        )

    def get_output_file(self, agent_id: str) -> Path:
        """Get path to output file for an agent."""
        return self.workdir / self.output_file_pattern.format(
            agent_id=agent_id
        )

    def get_agent(self, agent_id: str) -> Optional[Agent]:
        """Find an agent by ID."""
        for phase in self.phases:
            for agent in phase.agents:
                if agent.id == agent_id or agent.full_id == agent_id:
                    return agent
        return None

    def get_phase(self, phase_id: str) -> Optional[Phase]:
        """Find a phase by ID."""
        for phase in self.phases:
            if phase.id == phase_id:
                return phase
        return None
