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
class PlanStep:
    """A single step in a plan."""

    id: str
    description: str
    done: bool = False
    substeps: list["PlanStep"] = field(default_factory=list)

    @property
    def status_icon(self) -> str:
        """Return status icon."""
        return "✓" if self.done else "○"

    def to_markdown(self, indent: int = 0) -> str:
        """Convert step to markdown format."""
        prefix = "  " * indent
        icon = "[x]" if self.done else "[ ]"
        lines = [f"{prefix}- {icon} {self.description}"]
        for substep in self.substeps:
            lines.append(substep.to_markdown(indent + 1))
        return "\n".join(lines)


@dataclass
class Plan:
    """A hierarchical plan with goals, context, and steps."""

    title: str
    goal: str
    context: str = ""
    steps: list[PlanStep] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    acceptance_criteria: list[str] = field(default_factory=list)

    @property
    def progress(self) -> tuple[int, int]:
        """Return (completed, total) step count."""
        def count_steps(steps: list[PlanStep]) -> tuple[int, int]:
            done = 0
            total = 0
            for step in steps:
                total += 1
                if step.done:
                    done += 1
                sub_done, sub_total = count_steps(step.substeps)
                done += sub_done
                total += sub_total
            return done, total
        return count_steps(self.steps)

    def to_markdown(self) -> str:
        """Convert plan to markdown format."""
        lines = [
            f"# {self.title}",
            "",
            "## Goal",
            self.goal,
            "",
        ]

        if self.context:
            lines.extend([
                "## Context",
                self.context,
                "",
            ])

        if self.references:
            lines.extend([
                "## References",
                *[f"- {ref}" for ref in self.references],
                "",
            ])

        lines.extend([
            "## Steps",
        ])
        for step in self.steps:
            lines.append(step.to_markdown())

        if self.acceptance_criteria:
            lines.extend([
                "",
                "## Acceptance Criteria",
                *[f"- [ ] {c}" for c in self.acceptance_criteria],
            ])

        return "\n".join(lines)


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
    # Plan integration
    plan: Optional[Plan] = None
    contributes_to: list[str] = field(default_factory=list)  # main plan step IDs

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
    # Plan integration
    description: str = ""
    plan: Optional[Plan] = None
    contributes_to: list[str] = field(default_factory=list)  # main plan step IDs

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
    # Main plan for the entire project
    plan: Optional[Plan] = None
    description: str = ""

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

    def get_plan_step(self, step_id: str) -> Optional[PlanStep]:
        """Find a step in the main plan by ID."""
        if not self.plan:
            return None

        def find_step(
            steps: list[PlanStep],
            target_id: str,
        ) -> Optional[PlanStep]:
            for step in steps:
                if step.id == target_id:
                    return step
                found = find_step(step.substeps, target_id)
                if found:
                    return found
            return None

        return find_step(self.plan.steps, step_id)

    def get_plan_hierarchy(self) -> dict:
        """Get the full plan hierarchy with phase/agent mappings.

        Returns:
            Dictionary with main plan and mappings to phases/agents.
        """
        hierarchy = {
            "project": self.project,
            "description": self.description,
            "main_plan": self.plan,
            "phases": [],
        }

        for phase in self.phases:
            phase_info = {
                "id": phase.id,
                "name": phase.name,
                "description": phase.description,
                "plan": phase.plan,
                "contributes_to": phase.contributes_to,
                "agents": [],
            }

            for agent in phase.agents:
                agent_info = {
                    "id": agent.full_id,
                    "name": agent.name,
                    "plan": agent.plan,
                    "contributes_to": agent.contributes_to,
                    "scope": agent.scope,
                }
                phase_info["agents"].append(agent_info)

            hierarchy["phases"].append(phase_info)

        return hierarchy

    def render_plan_tree(self) -> str:
        """Render the full plan hierarchy as a tree string."""
        lines = []

        # Main plan
        if self.plan:
            lines.append(f"╔══ {self.project.upper()} ══╗")
            lines.append(f"║ {self.plan.title}")
            lines.append(f"║ Goal: {self.plan.goal[:60]}...")
            done, total = self.plan.progress
            lines.append(f"║ Progress: {done}/{total} steps")
            lines.append("╚" + "═" * 40)
            lines.append("")

            # Main plan steps
            lines.append("Main Plan Steps:")
            for step in self.plan.steps:
                lines.append(f"  {step.status_icon} [{step.id}] {step.description}")

            lines.append("")

        # Phases
        lines.append("Phases & Agents:")
        for i, phase in enumerate(self.phases):
            is_last_phase = i == len(self.phases) - 1
            prefix = "└──" if is_last_phase else "├──"

            phase_status = phase.status_icon
            contrib = ""
            if phase.contributes_to:
                contrib = f" → [{', '.join(phase.contributes_to)}]"

            lines.append(
                f"{prefix} {phase_status} Phase {phase.id}: {phase.name}{contrib}"
            )

            if phase.plan:
                done, total = phase.plan.progress
                child_prefix = "    " if is_last_phase else "│   "
                lines.append(f"{child_prefix}Plan: {phase.plan.title} ({done}/{total})")

            # Agents
            for j, agent in enumerate(phase.agents):
                is_last_agent = j == len(phase.agents) - 1
                child_prefix = "    " if is_last_phase else "│   "
                agent_prefix = "└──" if is_last_agent else "├──"

                agent_status = agent.status_icon
                agent_contrib = ""
                if agent.contributes_to:
                    agent_contrib = f" → [{', '.join(agent.contributes_to)}]"

                lines.append(
                    f"{child_prefix}{agent_prefix} {agent_status} "
                    f"[{agent.full_id}] {agent.name}{agent_contrib}"
                )

                if agent.plan:
                    done, total = agent.plan.progress
                    nested_prefix = child_prefix + ("    " if is_last_agent else "│   ")
                    lines.append(
                        f"{nested_prefix}Plan: {agent.plan.title} ({done}/{total})"
                    )

        return "\n".join(lines)
