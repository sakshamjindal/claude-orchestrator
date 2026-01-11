# Claude Orchestrator

A TUI application for orchestrating parallel Claude Code agents across development phases.

## Features

- **Phase-based organization**: Organize work into phases (0, 1, 2...) with dependency management
- **Parallel agents**: Run multiple Claude agents simultaneously within each phase
- **tmux integration**: Each agent runs in its own tmux pane for easy navigation
- **Dashboard**: Real-time status overview with output preview
- **Navigation**: Jump to any agent via keyboard shortcuts (0, 1.1, 1.2, etc.)
- **File coordination**: Uses `.done` signal files for phase dependencies
- **Dual mode**: Supports both interactive `claude` and one-shot `claude -p "prompt"`

## Installation

### Using uv (Recommended)

```bash
# Install directly from GitHub
uv tool install git+https://github.com/sakshamjindal/claude-orchestrator.git

# Or add to your project
uv add git+https://github.com/sakshamjindal/claude-orchestrator.git
```

### Using pip

```bash
# Install from GitHub
pip install git+https://github.com/sakshamjindal/claude-orchestrator.git

# Or clone and install locally
git clone https://github.com/sakshamjindal/claude-orchestrator.git
cd claude-orchestrator
pip install -e .
```

### Using uv (Local Development)

```bash
git clone https://github.com/sakshamjindal/claude-orchestrator.git
cd claude-orchestrator
uv sync
uv run orchestrator --help
```

## Requirements

- Python 3.11+
- tmux
- Claude CLI (`claude`)

## Quick Start

1. Initialize configuration in your project:
```bash
cd /path/to/your/project
orchestrator init
```

2. Edit `orchestrator.yaml` to define phases and agents:
```yaml
project: my-project
workdir: /path/to/your/project

phases:
  - id: "0"
    name: "Setup"
    agents:
      - id: "0"
        name: "Coordinator"
        prompt: |
          Set up the project structure...

  - id: "1"
    name: "Core"
    depends_on: ["0"]
    agents:
      - id: "1.1"
        name: "Module A"
        prompt: |
          Implement Module A...
        scope:
          - src/module_a/**

      - id: "1.2"
        name: "Module B"
        prompt: |
          Implement Module B...
        scope:
          - src/module_b/**
```

3. Start the orchestrator:
```bash
orchestrator start
```

## CLI Commands

```bash
orchestrator init          # Create orchestrator.yaml
orchestrator start         # Launch TUI dashboard
orchestrator status        # Show status without TUI
orchestrator attach        # Attach to tmux session
orchestrator abort         # Kill all agents
orchestrator clean         # Clear signal files
```

## Keybindings (in TUI)

| Key | Action |
|-----|--------|
| `d` | Return to dashboard |
| `0-9` | Jump to phase window |
| `s` | Start pending agents |
| `a` | Abort agent |
| `r` | Refresh status |
| `q` | Quit |

## tmux Layout

```
Session: orchestrator-{project}
├── Window 0: Dashboard (TUI)
├── Window 1: Phase 0
│   └── Agent [0]
├── Window 2: Phase 1 (split panes)
│   ├── Agent [1.1]
│   ├── Agent [1.2]
│   └── ...
└── ...
```

## Configuration

### Phase Options

| Field | Description |
|-------|-------------|
| `id` | Phase identifier (e.g., "0", "1") |
| `name` | Human-readable name |
| `depends_on` | List of phase IDs that must complete first |
| `agents` | List of agents in this phase |

### Agent Options

| Field | Description |
|-------|-------------|
| `id` | Agent identifier (e.g., "1", "1.1") |
| `name` | Human-readable name |
| `prompt` | Prompt for one-shot mode |
| `mode` | `interactive` or `oneshot` |
| `scope` | File patterns this agent works on |

### Signals

```yaml
signals:
  done_file: ".orchestrator/{agent_id}.done"
  output_file: ".orchestrator/{agent_id}.log"
```

## Development

```bash
# Clone the repo
git clone https://github.com/sakshamjindal/claude-orchestrator.git
cd claude-orchestrator

# Install with dev dependencies using uv
uv sync --dev

# Run tests
uv run pytest

# Run linting
uv run ruff check .

# Run the CLI
uv run orchestrator --help
```

## License

MIT
