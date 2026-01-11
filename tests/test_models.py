"""Tests for orchestrator models."""

import pytest
from pathlib import Path

from orchestrator.models import (
    Agent,
    AgentMode,
    AgentStatus,
    OrchestratorConfig,
    Phase,
)


def test_agent_creation():
    """Test basic agent creation."""
    agent = Agent(
        id="1.1",
        name="Test Agent",
        prompt="Do something",
        phase_id="1",
    )

    assert agent.id == "1.1"
    assert agent.name == "Test Agent"
    assert agent.status == AgentStatus.PENDING
    assert agent.mode == AgentMode.INTERACTIVE


def test_agent_full_id():
    """Test agent full ID generation."""
    agent = Agent(id="1", name="Test", prompt="", phase_id="1")
    assert agent.full_id == "1"

    agent = Agent(id="2", name="Test", prompt="", phase_id="1")
    assert agent.full_id == "1.2"


def test_agent_status_icon():
    """Test agent status icons."""
    agent = Agent(id="0", name="Test", prompt="")

    agent.status = AgentStatus.PENDING
    assert agent.status_icon == "○"

    agent.status = AgentStatus.RUNNING
    assert agent.status_icon == "●"

    agent.status = AgentStatus.DONE
    assert agent.status_icon == "✓"

    agent.status = AgentStatus.FAILED
    assert agent.status_icon == "✗"


def test_phase_progress():
    """Test phase progress calculation."""
    phase = Phase(
        id="1",
        name="Test Phase",
        agents=[
            Agent(id="1", name="A1", prompt="", status=AgentStatus.DONE),
            Agent(id="2", name="A2", prompt="", status=AgentStatus.RUNNING),
            Agent(id="3", name="A3", prompt="", status=AgentStatus.PENDING),
        ],
    )

    done, total = phase.progress
    assert done == 1
    assert total == 3


def test_phase_status():
    """Test phase aggregate status."""
    # All pending
    phase = Phase(
        id="1",
        name="Test",
        agents=[
            Agent(id="1", name="A1", prompt="", status=AgentStatus.PENDING),
        ],
    )
    assert phase.status == AgentStatus.PENDING

    # Some running
    phase.agents[0].status = AgentStatus.RUNNING
    assert phase.status == AgentStatus.RUNNING

    # All done
    phase.agents[0].status = AgentStatus.DONE
    assert phase.status == AgentStatus.DONE

    # Some failed
    phase.agents.append(
        Agent(id="2", name="A2", prompt="", status=AgentStatus.FAILED)
    )
    assert phase.status == AgentStatus.FAILED


def test_phase_can_start():
    """Test phase dependency checking."""
    phase = Phase(id="2", name="Test", depends_on=["0", "1"])

    assert not phase.can_start(set())
    assert not phase.can_start({"0"})
    assert phase.can_start({"0", "1"})
    assert phase.can_start({"0", "1", "2"})


def test_config_get_agent():
    """Test finding agents in config."""
    config = OrchestratorConfig(
        project="test",
        workdir=Path("/tmp"),
        phases=[
            Phase(
                id="1",
                name="Phase 1",
                agents=[
                    Agent(id="1.1", name="A1", prompt="", phase_id="1"),
                    Agent(id="1.2", name="A2", prompt="", phase_id="1"),
                ],
            ),
        ],
    )

    agent = config.get_agent("1.1")
    assert agent is not None
    assert agent.name == "A1"

    agent = config.get_agent("1.2")
    assert agent is not None
    assert agent.name == "A2"

    agent = config.get_agent("999")
    assert agent is None


def test_config_done_file_path():
    """Test done file path generation."""
    config = OrchestratorConfig(
        project="test",
        workdir=Path("/tmp/project"),
        done_file_pattern=".orchestrator/{agent_id}.done",
    )

    path = config.get_done_file("1.1")
    assert path == Path("/tmp/project/.orchestrator/1.1.done")
