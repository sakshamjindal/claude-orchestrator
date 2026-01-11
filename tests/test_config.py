"""Tests for configuration loading."""

import pytest
from pathlib import Path
import tempfile

from orchestrator.config import (
    load_config,
    parse_config,
    save_config,
    create_default_config,
)
from orchestrator.models import AgentMode


def test_parse_config_minimal():
    """Test parsing minimal config."""
    data = {
        "project": "test-project",
        "workdir": "/tmp/test",
        "phases": [],
    }

    config = parse_config(data)

    assert config.project == "test-project"
    assert config.workdir == Path("/tmp/test")
    assert len(config.phases) == 0


def test_parse_config_with_phases():
    """Test parsing config with phases and agents."""
    data = {
        "project": "test",
        "workdir": "/tmp",
        "phases": [
            {
                "id": "0",
                "name": "Setup",
                "agents": [
                    {
                        "id": "0",
                        "name": "Coordinator",
                        "prompt": "Initialize...",
                    }
                ],
            },
            {
                "id": "1",
                "name": "Core",
                "depends_on": ["0"],
                "agents": [
                    {
                        "id": "1.1",
                        "name": "Module A",
                        "prompt": "Build A...",
                        "mode": "oneshot",
                        "scope": ["src/a/**"],
                    },
                    {
                        "id": "1.2",
                        "name": "Module B",
                        "prompt": "Build B...",
                    },
                ],
            },
        ],
    }

    config = parse_config(data)

    assert len(config.phases) == 2

    # Phase 0
    phase0 = config.phases[0]
    assert phase0.id == "0"
    assert phase0.name == "Setup"
    assert len(phase0.agents) == 1
    assert phase0.depends_on == []

    # Phase 1
    phase1 = config.phases[1]
    assert phase1.id == "1"
    assert phase1.name == "Core"
    assert phase1.depends_on == ["0"]
    assert len(phase1.agents) == 2

    # Agent 1.1
    agent11 = phase1.agents[0]
    assert agent11.id == "1.1"
    assert agent11.mode == AgentMode.ONESHOT
    assert agent11.scope == ["src/a/**"]

    # Agent 1.2
    agent12 = phase1.agents[1]
    assert agent12.mode == AgentMode.INTERACTIVE


def test_parse_config_missing_project():
    """Test error on missing project."""
    data = {"workdir": "/tmp"}

    with pytest.raises(ValueError, match="project"):
        parse_config(data)


def test_parse_config_missing_workdir():
    """Test error on missing workdir."""
    data = {"project": "test"}

    with pytest.raises(ValueError, match="workdir"):
        parse_config(data)


def test_save_and_load_config():
    """Test saving and loading config."""
    config = create_default_config("test-project", Path("/tmp/test"))

    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".yaml",
        delete=False,
    ) as f:
        config_path = Path(f.name)

    try:
        save_config(config, config_path)
        loaded = load_config(config_path)

        assert loaded.project == config.project
        assert len(loaded.phases) == len(config.phases)
    finally:
        config_path.unlink()


def test_create_default_config():
    """Test creating default configuration."""
    config = create_default_config("my-project", Path("/home/user/project"))

    assert config.project == "my-project"
    assert config.workdir == Path("/home/user/project")
    assert config.session_name == "orchestrator-my-project"
    assert len(config.phases) == 1
    assert config.phases[0].id == "0"
    assert len(config.phases[0].agents) == 1
