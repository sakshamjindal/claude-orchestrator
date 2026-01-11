"""Plan view screens for the orchestrator."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Footer, Markdown, Static, Tree
from textual.widgets.tree import TreeNode

from ..models import Agent, OrchestratorConfig, Phase, Plan, PlanStep


class PlanTreeScreen(Screen):
    """Screen showing the full plan hierarchy as a tree."""

    BINDINGS = [
        Binding("d", "dashboard", "Dashboard", show=True),
        Binding("escape", "back", "Back", show=True),
        Binding("p", "show_plan", "Plan Details", show=True),
        Binding("enter", "select_node", "View", show=True),
    ]

    DEFAULT_CSS = """
    PlanTreeScreen {
        layout: vertical;
    }

    PlanTreeScreen #header {
        width: 100%;
        height: 3;
        background: $primary;
        padding: 1;
    }

    PlanTreeScreen #tree-container {
        width: 100%;
        height: 1fr;
        padding: 1;
    }

    PlanTreeScreen Tree {
        width: 100%;
        height: 100%;
    }

    PlanTreeScreen .plan-step-done {
        color: $success;
    }

    PlanTreeScreen .plan-step-pending {
        color: $text-muted;
    }
    """

    def __init__(self, config: OrchestratorConfig, **kwargs):
        """Initialize plan tree screen.

        Args:
            config: Orchestrator configuration.
        """
        super().__init__(**kwargs)
        self.config = config

    def compose(self) -> ComposeResult:
        """Compose the screen."""
        yield Static(
            f" Plan Hierarchy - {self.config.project}",
            id="header",
        )

        with Container(id="tree-container"):
            tree: Tree[dict] = Tree(
                f"📋 {self.config.project}",
                id="plan-tree",
            )
            tree.root.expand()
            yield tree

        yield Footer()

    def on_mount(self) -> None:
        """Build the tree on mount."""
        tree = self.query_one("#plan-tree", Tree)
        self._build_tree(tree)

    def _build_tree(self, tree: Tree) -> None:
        """Build the plan hierarchy tree.

        Args:
            tree: Tree widget to populate.
        """
        root = tree.root

        # Main plan
        if self.config.plan:
            plan_node = root.add(
                f"📝 Main Plan: {self.config.plan.title}",
                data={"type": "plan", "plan": self.config.plan},
            )
            self._add_plan_steps(plan_node, self.config.plan)

        # Phases
        for phase in self.config.phases:
            phase_icon = self._get_status_icon(phase.status.value)
            contrib = ""
            if phase.contributes_to:
                contrib = f" → [{', '.join(phase.contributes_to)}]"

            phase_node = root.add(
                f"{phase_icon} Phase {phase.id}: {phase.name}{contrib}",
                data={"type": "phase", "phase": phase},
            )

            # Phase plan
            if phase.plan:
                phase_plan_node = phase_node.add(
                    f"📝 {phase.plan.title}",
                    data={"type": "plan", "plan": phase.plan},
                )
                self._add_plan_steps(phase_plan_node, phase.plan)

            # Agents
            for agent in phase.agents:
                agent_icon = self._get_status_icon(agent.status.value)
                agent_contrib = ""
                if agent.contributes_to:
                    agent_contrib = f" → [{', '.join(agent.contributes_to)}]"

                agent_node = phase_node.add(
                    f"{agent_icon} [{agent.full_id}] {agent.name}{agent_contrib}",
                    data={"type": "agent", "agent": agent},
                )

                # Agent plan
                if agent.plan:
                    agent_plan_node = agent_node.add(
                        f"📝 {agent.plan.title}",
                        data={"type": "plan", "plan": agent.plan},
                    )
                    self._add_plan_steps(agent_plan_node, agent.plan)

                # Scope
                if agent.scope:
                    scope_node = agent_node.add(
                        "📁 Scope",
                        data={"type": "scope"},
                    )
                    for s in agent.scope:
                        scope_node.add_leaf(f"  {s}")

    def _add_plan_steps(self, node: TreeNode, plan: Plan) -> None:
        """Add plan steps to a tree node.

        Args:
            node: Parent tree node.
            plan: Plan with steps.
        """
        for step in plan.steps:
            self._add_step(node, step)

    def _add_step(self, node: TreeNode, step: PlanStep) -> None:
        """Add a plan step to a tree node.

        Args:
            node: Parent tree node.
            step: Plan step to add.
        """
        icon = "✓" if step.done else "○"
        step_node = node.add(
            f"{icon} [{step.id}] {step.description}",
            data={"type": "step", "step": step},
        )

        for substep in step.substeps:
            self._add_step(step_node, substep)

    def _get_status_icon(self, status: str) -> str:
        """Get icon for status.

        Args:
            status: Status string.

        Returns:
            Status icon.
        """
        icons = {
            "pending": "○",
            "running": "●",
            "done": "✓",
            "failed": "✗",
        }
        return icons.get(status, "?")

    def action_dashboard(self) -> None:
        """Return to dashboard."""
        self.app.pop_screen()

    def action_back(self) -> None:
        """Go back."""
        self.app.pop_screen()

    def action_show_plan(self) -> None:
        """Show detailed plan view."""
        if self.config.plan:
            self.app.push_screen(
                PlanDetailScreen(self.config.plan, "Main Plan")
            )

    def action_select_node(self) -> None:
        """Handle node selection."""
        tree = self.query_one("#plan-tree", Tree)
        node = tree.cursor_node
        if node and node.data:
            data = node.data
            if data["type"] == "plan":
                self.app.push_screen(
                    PlanDetailScreen(data["plan"], data["plan"].title)
                )
            elif data["type"] == "phase":
                phase = data["phase"]
                if phase.plan:
                    self.app.push_screen(
                        PlanDetailScreen(
                            phase.plan,
                            f"Phase {phase.id}: {phase.name}",
                        )
                    )
            elif data["type"] == "agent":
                agent = data["agent"]
                if agent.plan:
                    self.app.push_screen(
                        PlanDetailScreen(
                            agent.plan,
                            f"[{agent.full_id}] {agent.name}",
                        )
                    )


class PlanDetailScreen(Screen):
    """Screen showing detailed plan view in markdown."""

    BINDINGS = [
        Binding("escape", "back", "Back", show=True),
        Binding("d", "dashboard", "Dashboard", show=True),
    ]

    DEFAULT_CSS = """
    PlanDetailScreen {
        layout: vertical;
    }

    PlanDetailScreen #header {
        width: 100%;
        height: 3;
        background: $primary;
        padding: 1;
    }

    PlanDetailScreen #content {
        width: 100%;
        height: 1fr;
        padding: 1 2;
    }

    PlanDetailScreen Markdown {
        width: 100%;
        height: auto;
    }
    """

    def __init__(self, plan: Plan, title: str, **kwargs):
        """Initialize plan detail screen.

        Args:
            plan: Plan to display.
            title: Screen title.
        """
        super().__init__(**kwargs)
        self.plan = plan
        self.title_text = title

    def compose(self) -> ComposeResult:
        """Compose the screen."""
        yield Static(f" {self.title_text}", id="header")

        with VerticalScroll(id="content"):
            yield Markdown(self.plan.to_markdown())

        yield Footer()

    def action_back(self) -> None:
        """Go back."""
        self.app.pop_screen()

    def action_dashboard(self) -> None:
        """Return to dashboard."""
        # Pop until we're at dashboard
        while len(self.app.screen_stack) > 1:
            self.app.pop_screen()


class PlanOverviewScreen(Screen):
    """Screen showing plan overview with hierarchy visualization."""

    BINDINGS = [
        Binding("d", "dashboard", "Dashboard", show=True),
        Binding("escape", "back", "Back", show=True),
        Binding("t", "tree_view", "Tree View", show=True),
    ]

    DEFAULT_CSS = """
    PlanOverviewScreen {
        layout: vertical;
    }

    PlanOverviewScreen #header {
        width: 100%;
        height: 3;
        background: $primary;
        padding: 1;
    }

    PlanOverviewScreen #content {
        width: 100%;
        height: 1fr;
        padding: 1;
    }

    PlanOverviewScreen .tree-text {
        width: 100%;
        height: auto;
    }
    """

    def __init__(self, config: OrchestratorConfig, **kwargs):
        """Initialize plan overview screen.

        Args:
            config: Orchestrator configuration.
        """
        super().__init__(**kwargs)
        self.config = config

    def compose(self) -> ComposeResult:
        """Compose the screen."""
        yield Static(
            f" Plan Overview - {self.config.project}",
            id="header",
        )

        with VerticalScroll(id="content"):
            yield Static(
                self.config.render_plan_tree(),
                classes="tree-text",
            )

        yield Footer()

    def action_dashboard(self) -> None:
        """Return to dashboard."""
        self.app.pop_screen()

    def action_back(self) -> None:
        """Go back."""
        self.app.pop_screen()

    def action_tree_view(self) -> None:
        """Show interactive tree view."""
        self.app.push_screen(PlanTreeScreen(self.config))
