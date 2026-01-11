"""Configuration loading for the orchestrator."""

from pathlib import Path
from typing import Any

import yaml

from .models import (
    Agent,
    AgentMode,
    OrchestratorConfig,
    Phase,
    Plan,
    PlanStep,
)


def load_config(config_path: Path) -> OrchestratorConfig:
    """Load orchestrator configuration from a YAML file.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        OrchestratorConfig instance with all phases and agents.

    Raises:
        FileNotFoundError: If config file doesn't exist.
        ValueError: If config format is invalid.
    """
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_path) as f:
        data = yaml.safe_load(f)

    return parse_config(data)


def parse_plan_step(data: dict[str, Any]) -> PlanStep:
    """Parse a plan step from config.

    Args:
        data: Step configuration dictionary.

    Returns:
        PlanStep instance.
    """
    substeps = []
    for substep_data in data.get("substeps", []):
        substeps.append(parse_plan_step(substep_data))

    return PlanStep(
        id=str(data.get("id", "")),
        description=data.get("description", ""),
        done=data.get("done", False),
        substeps=substeps,
    )


def parse_plan(data: dict[str, Any]) -> Plan:
    """Parse a plan from config.

    Args:
        data: Plan configuration dictionary.

    Returns:
        Plan instance.
    """
    steps = []
    for step_data in data.get("steps", []):
        steps.append(parse_plan_step(step_data))

    return Plan(
        title=data.get("title", "Untitled Plan"),
        goal=data.get("goal", ""),
        context=data.get("context", ""),
        steps=steps,
        references=data.get("references", []),
        acceptance_criteria=data.get("acceptance_criteria", []),
    )


def parse_config(data: dict[str, Any]) -> OrchestratorConfig:
    """Parse configuration dictionary into OrchestratorConfig.

    Args:
        data: Configuration dictionary from YAML.

    Returns:
        OrchestratorConfig instance.

    Raises:
        ValueError: If required fields are missing.
    """
    if "project" not in data:
        raise ValueError("Config missing required field: project")
    if "workdir" not in data:
        raise ValueError("Config missing required field: workdir")

    # Parse main plan if present
    main_plan = None
    if "plan" in data:
        main_plan = parse_plan(data["plan"])

    phases = []
    for phase_data in data.get("phases", []):
        phase = parse_phase(phase_data)
        phases.append(phase)

    signals = data.get("signals", {})
    done_pattern = signals.get(
        "done_file", ".orchestrator/{agent_id}.done"
    )
    output_pattern = signals.get(
        "output_file", ".orchestrator/{agent_id}.log"
    )

    return OrchestratorConfig(
        project=data["project"],
        workdir=Path(data["workdir"]),
        phases=phases,
        done_file_pattern=done_pattern,
        output_file_pattern=output_pattern,
        session_name=data.get("session_name", ""),
        plan=main_plan,
        description=data.get("description", ""),
    )


def parse_phase(data: dict[str, Any]) -> Phase:
    """Parse phase configuration.

    Args:
        data: Phase configuration dictionary.

    Returns:
        Phase instance with agents.
    """
    phase_id = str(data.get("id", ""))
    if not phase_id:
        raise ValueError("Phase missing required field: id")

    # Parse phase plan if present
    phase_plan = None
    if "plan" in data:
        phase_plan = parse_plan(data["plan"])

    agents = []
    for agent_data in data.get("agents", []):
        agent = parse_agent(agent_data, phase_id)
        agents.append(agent)

    return Phase(
        id=phase_id,
        name=data.get("name", f"Phase {phase_id}"),
        agents=agents,
        depends_on=data.get("depends_on", []),
        description=data.get("description", ""),
        plan=phase_plan,
        contributes_to=data.get("contributes_to", []),
    )


def parse_agent(data: dict[str, Any], phase_id: str) -> Agent:
    """Parse agent configuration.

    Args:
        data: Agent configuration dictionary.
        phase_id: Parent phase ID.

    Returns:
        Agent instance.
    """
    agent_id = str(data.get("id", ""))
    if not agent_id:
        raise ValueError("Agent missing required field: id")

    mode_str = data.get("mode", "interactive").lower()
    mode = (
        AgentMode.ONESHOT
        if mode_str == "oneshot"
        else AgentMode.INTERACTIVE
    )

    # Parse agent plan if present
    agent_plan = None
    if "plan" in data:
        agent_plan = parse_plan(data["plan"])

    return Agent(
        id=agent_id,
        name=data.get("name", f"Agent {agent_id}"),
        prompt=data.get("prompt", ""),
        scope=data.get("scope", []),
        mode=mode,
        phase_id=phase_id,
        plan=agent_plan,
        contributes_to=data.get("contributes_to", []),
    )


def create_default_config(
    project: str,
    workdir: Path,
) -> OrchestratorConfig:
    """Create a default configuration.

    Args:
        project: Project name.
        workdir: Working directory path.

    Returns:
        Default OrchestratorConfig.
    """
    return OrchestratorConfig(
        project=project,
        workdir=workdir,
        phases=[
            Phase(
                id="0",
                name="Setup",
                agents=[
                    Agent(
                        id="0",
                        name="Coordinator",
                        prompt="Initialize the project structure.",
                        phase_id="0",
                    )
                ],
            )
        ],
    )


def plan_to_dict(plan: Plan) -> dict[str, Any]:
    """Convert a Plan to a dictionary for YAML serialization.

    Args:
        plan: Plan to convert.

    Returns:
        Dictionary representation.
    """
    def step_to_dict(step: PlanStep) -> dict[str, Any]:
        d = {
            "id": step.id,
            "description": step.description,
        }
        if step.done:
            d["done"] = True
        if step.substeps:
            d["substeps"] = [step_to_dict(s) for s in step.substeps]
        return d

    d = {
        "title": plan.title,
        "goal": plan.goal,
    }
    if plan.context:
        d["context"] = plan.context
    if plan.steps:
        d["steps"] = [step_to_dict(s) for s in plan.steps]
    if plan.references:
        d["references"] = plan.references
    if plan.acceptance_criteria:
        d["acceptance_criteria"] = plan.acceptance_criteria
    return d


def save_config(config: OrchestratorConfig, path: Path) -> None:
    """Save configuration to YAML file.

    Args:
        config: Configuration to save.
        path: Output file path.
    """
    data = {
        "project": config.project,
        "workdir": str(config.workdir),
    }

    if config.description:
        data["description"] = config.description

    if config.plan:
        data["plan"] = plan_to_dict(config.plan)

    data["phases"] = []

    for phase in config.phases:
        phase_data = {
            "id": phase.id,
            "name": phase.name,
        }
        if phase.description:
            phase_data["description"] = phase.description
        if phase.depends_on:
            phase_data["depends_on"] = phase.depends_on
        if phase.contributes_to:
            phase_data["contributes_to"] = phase.contributes_to
        if phase.plan:
            phase_data["plan"] = plan_to_dict(phase.plan)

        phase_data["agents"] = []

        for agent in phase.agents:
            agent_data = {
                "id": agent.id,
                "name": agent.name,
                "prompt": agent.prompt,
            }
            if agent.scope:
                agent_data["scope"] = agent.scope
            if agent.mode != AgentMode.INTERACTIVE:
                agent_data["mode"] = agent.mode.value
            if agent.contributes_to:
                agent_data["contributes_to"] = agent.contributes_to
            if agent.plan:
                agent_data["plan"] = plan_to_dict(agent.plan)

            phase_data["agents"].append(agent_data)

        data["phases"].append(phase_data)

    data["signals"] = {
        "done_file": config.done_file_pattern,
        "output_file": config.output_file_pattern,
    }

    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
