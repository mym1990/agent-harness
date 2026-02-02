#!/usr/bin/env python3
"""
Multi-agent coordination for the agent harness.

Defines specialized agent roles and manages their coordination:
- Initializer Agent: Sets up new projects
- Coding Agent: Implements features incrementally
- Verifier Agent: Tests completed features
- Reviewer Agent: Reviews code quality
- Cleanup Agent: Refactors and improves code

Each agent has a specific role, prompt template, and set of allowed actions.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from features import FeatureManager
from progress import ProgressTracker
from session import SessionManager


class AgentRole(Enum):
    """Defined agent roles in the system."""
    INITIALIZER = "initializer"
    CODING = "coding"
    VERIFIER = "verifier"
    REVIEWER = "reviewer"
    CLEANUP = "cleanup"


@dataclass
class AgentTask:
    """A task assigned to an agent."""
    id: str
    role: AgentRole
    description: str
    feature_index: Optional[int] = None
    priority: int = 5
    status: str = "pending"  # pending, in_progress, completed, failed
    assigned_at: Optional[str] = None
    completed_at: Optional[str] = None
    result: Optional[str] = None
    metadata: dict = field(default_factory=dict)


class AgentCoordinator:
    """
    Coordinates multiple specialized agents working on a project.

    The coordinator manages:
    - Task queue for each agent role
    - Handoffs between agents
    - Progress synchronization
    - Conflict resolution
    """

    def __init__(self, project_path: Path):
        self.project_path = Path(project_path)
        self.queue_path = self.project_path / ".harness" / "agent_queue.json"
        self.handoff_path = self.project_path / ".harness" / "handoffs.json"

        self.session = SessionManager(project_path)
        self.features = FeatureManager(project_path / "features.json")
        self.progress = ProgressTracker(project_path / "claude-progress.txt")

        self._queue: list[dict] = []
        self._handoffs: list[dict] = []
        self._load_state()

    def _load_state(self):
        """Load coordinator state from disk."""
        if self.queue_path.exists():
            with open(self.queue_path, "r") as f:
                self._queue = json.load(f)

        if self.handoff_path.exists():
            with open(self.handoff_path, "r") as f:
                self._handoffs = json.load(f)

    def _save_state(self):
        """Save coordinator state to disk."""
        self.queue_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.queue_path, "w") as f:
            json.dump(self._queue, f, indent=2)

        with open(self.handoff_path, "w") as f:
            json.dump(self._handoffs, f, indent=2)

    def create_task(
        self,
        role: AgentRole,
        description: str,
        feature_index: Optional[int] = None,
        priority: int = 5,
        metadata: Optional[dict] = None
    ) -> str:
        """Create a new task for an agent."""
        import uuid

        task_id = str(uuid.uuid4())[:8]
        task = {
            "id": task_id,
            "role": role.value,
            "description": description,
            "feature_index": feature_index,
            "priority": priority,
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "assigned_at": None,
            "completed_at": None,
            "result": None,
            "metadata": metadata or {}
        }

        self._queue.append(task)
        self._save_state()

        self.progress.log(
            f"Task created for {role.value}: {description[:50]}",
            category="progress"
        )

        return task_id

    def get_next_task(self, role: AgentRole) -> Optional[dict]:
        """Get the next pending task for a specific agent role."""
        pending = [
            t for t in self._queue
            if t["role"] == role.value and t["status"] == "pending"
        ]

        if not pending:
            return None

        # Sort by priority (lower = higher priority)
        pending.sort(key=lambda t: t["priority"])
        return pending[0]

    def claim_task(self, task_id: str) -> bool:
        """Mark a task as in-progress."""
        for task in self._queue:
            if task["id"] == task_id:
                if task["status"] != "pending":
                    return False
                task["status"] = "in_progress"
                task["assigned_at"] = datetime.now().isoformat()
                self._save_state()
                return True
        return False

    def complete_task(self, task_id: str, result: str = "", success: bool = True):
        """Mark a task as completed or failed."""
        for task in self._queue:
            if task["id"] == task_id:
                task["status"] = "completed" if success else "failed"
                task["completed_at"] = datetime.now().isoformat()
                task["result"] = result
                self._save_state()

                self.progress.log(
                    f"Task {task_id} {'completed' if success else 'failed'}: {result[:50]}",
                    category="progress"
                )
                return True
        return False

    def create_handoff(
        self,
        from_role: AgentRole,
        to_role: AgentRole,
        context: str,
        feature_index: Optional[int] = None
    ):
        """Create a handoff from one agent to another."""
        handoff = {
            "id": f"handoff-{len(self._handoffs) + 1}",
            "from_role": from_role.value,
            "to_role": to_role.value,
            "context": context,
            "feature_index": feature_index,
            "created_at": datetime.now().isoformat(),
            "acknowledged": False
        }

        self._handoffs.append(handoff)
        self._save_state()

        # Auto-create task for receiving agent
        self.create_task(
            role=to_role,
            description=f"Handoff from {from_role.value}: {context[:100]}",
            feature_index=feature_index,
            priority=3  # Handoffs are high priority
        )

        self.progress.log(
            f"Handoff: {from_role.value} -> {to_role.value}: {context[:50]}",
            category="progress"
        )

    def get_pending_handoffs(self, role: AgentRole) -> list:
        """Get unacknowledged handoffs for a role."""
        return [
            h for h in self._handoffs
            if h["to_role"] == role.value and not h["acknowledged"]
        ]

    def acknowledge_handoff(self, handoff_id: str):
        """Mark a handoff as acknowledged."""
        for handoff in self._handoffs:
            if handoff["id"] == handoff_id:
                handoff["acknowledged"] = True
                self._save_state()
                return True
        return False

    def get_queue_status(self) -> dict:
        """Get status summary of the task queue."""
        status = {
            "total": len(self._queue),
            "by_role": {},
            "by_status": {"pending": 0, "in_progress": 0, "completed": 0, "failed": 0}
        }

        for role in AgentRole:
            role_tasks = [t for t in self._queue if t["role"] == role.value]
            status["by_role"][role.value] = {
                "total": len(role_tasks),
                "pending": sum(1 for t in role_tasks if t["status"] == "pending"),
                "in_progress": sum(1 for t in role_tasks if t["status"] == "in_progress"),
                "completed": sum(1 for t in role_tasks if t["status"] == "completed"),
            }

        for task in self._queue:
            status["by_status"][task["status"]] += 1

        return status

    def suggest_next_action(self) -> dict:
        """Suggest what the next agent action should be based on project state."""
        feature_progress = self.features.get_progress()
        queue_status = self.get_queue_status()

        # Check if project needs initialization
        if feature_progress["total"] == 0:
            return {
                "agent": AgentRole.INITIALIZER,
                "action": "initialize_features",
                "reason": "No features defined yet"
            }

        # Check for features ready for verification
        passing_count = feature_progress["passing"]
        pending_verifications = [
            t for t in self._queue
            if t["role"] == "verifier" and t["status"] == "pending"
        ]

        if passing_count > 0 and not pending_verifications:
            return {
                "agent": AgentRole.VERIFIER,
                "action": "verify_features",
                "reason": f"{passing_count} features marked passing need verification"
            }

        # Check for failing features to implement
        next_feature = self.features.get_next_feature()
        if next_feature:
            return {
                "agent": AgentRole.CODING,
                "action": "implement_feature",
                "feature_index": next_feature["index"],
                "reason": f"Feature {next_feature['index']} is next to implement"
            }

        # All features passing - suggest cleanup
        if feature_progress["failing"] == 0:
            return {
                "agent": AgentRole.CLEANUP,
                "action": "refactor",
                "reason": "All features passing, time for cleanup"
            }

        return {
            "agent": AgentRole.CODING,
            "action": "continue",
            "reason": "Continue current work"
        }


def get_agent_prompt(role: AgentRole, project_path: str) -> str:
    """Generate a specialized prompt for an agent role."""
    coordinator = AgentCoordinator(Path(project_path))
    session = coordinator.session

    # Base context
    base_context = session.generate_agent_prompt()

    # Role-specific instructions
    role_instructions = {
        AgentRole.INITIALIZER: """
## Your Role: Initializer Agent

You are responsible for setting up new projects with proper scaffolding.

### Your Tasks
1. Analyze project requirements
2. Create comprehensive features.json (20-50 features)
3. Set up project structure (directories, config files)
4. Configure init.sh for the tech stack
5. Make initial commit

### Feature Categories to Include
- **functional**: Core business logic (priority 1-2)
- **ui**: User interface components (priority 2-3)
- **integration**: API and service connections (priority 2-3)
- **performance**: Optimization features (priority 4-5)
- **accessibility**: A11y compliance (priority 3-4)
- **error-handling**: Edge cases and errors (priority 3)

### When Done
Create a handoff to the Coding Agent:
```bash
python harness.py progress log -c decision -m "Initialization complete. Handoff to coding agent."
```
""",

        AgentRole.CODING: """
## Your Role: Coding Agent

You implement features incrementally, one at a time.

### Session Workflow
1. Check for handoffs: Review progress log for context from other agents
2. Get next feature: `python harness.py feature next`
3. Implement the feature with clean, tested code
4. Log progress regularly
5. Mark complete only after self-verification
6. Create handoff to Verifier when ready

### Rules
- ONE feature per session
- Small, atomic commits
- Test your own work before marking complete
- Document any decisions or issues

### Handoff to Verifier
When you complete a feature:
```bash
python harness.py feature pass -i INDEX
python harness.py progress log -m "Feature INDEX ready for verification"
```
""",

        AgentRole.VERIFIER: """
## Your Role: Verifier Agent

You test completed features from a user's perspective.

### Your Tasks
1. Start the application: `./init.sh`
2. Test each "passing" feature thoroughly
3. Use browser automation when available
4. Mark features as failing if they don't work
5. Document specific issues found

### Testing Approach
- Follow the steps in features.json exactly
- Test edge cases and error states
- Check mobile responsiveness
- Verify accessibility (keyboard nav, screen reader)
- Test with different data scenarios

### When Issues Found
```bash
python harness.py feature fail -i INDEX
python harness.py progress log -c issue -m "Feature INDEX failed: [specific issue]"
```

### When Verified
```bash
python harness.py progress log -m "Verified features X, Y, Z - all working correctly"
```
""",

        AgentRole.REVIEWER: """
## Your Role: Reviewer Agent

You review code quality and suggest improvements.

### Your Tasks
1. Review recent commits for code quality
2. Check for security vulnerabilities
3. Identify code smells and anti-patterns
4. Suggest refactoring opportunities
5. Verify test coverage

### Review Checklist
- [ ] No hardcoded secrets or credentials
- [ ] Proper error handling
- [ ] Input validation at boundaries
- [ ] No obvious performance issues
- [ ] Code follows project conventions
- [ ] No duplicated code

### Reporting Issues
```bash
python harness.py progress log -c issue -m "Code review: [specific issue and location]"
python harness.py progress log -c todo -m "Refactor: [suggestion]"
```
""",

        AgentRole.CLEANUP: """
## Your Role: Cleanup Agent

You refactor and improve code quality after features are complete.

### Your Tasks
1. Remove dead code and unused imports
2. Consolidate duplicate logic
3. Improve naming and documentation
4. Optimize performance bottlenecks
5. Update dependencies

### Rules
- Don't change behavior, only improve quality
- Run tests after each change
- Make small, focused commits
- Document what was improved

### Handoff Back
If cleanup reveals bugs:
```bash
python harness.py feature fail -i INDEX
python harness.py progress log -c issue -m "Cleanup revealed bug in feature INDEX"
```
"""
    }

    # Get pending handoffs for this role
    handoffs = coordinator.get_pending_handoffs(role)
    handoff_context = ""
    if handoffs:
        handoff_context = "\n\n## Pending Handoffs\n"
        for h in handoffs:
            handoff_context += f"- From {h['from_role']}: {h['context']}\n"

    # Get next task
    next_task = coordinator.get_next_task(role)
    task_context = ""
    if next_task:
        task_context = f"\n\n## Your Next Task\n{next_task['description']}"

    return f"""{base_context}

{role_instructions.get(role, '')}
{handoff_context}
{task_context}
"""


# CLI Integration
def add_agent_commands(subparsers):
    """Add agent-related commands to the CLI."""
    agent_parser = subparsers.add_parser("agent", help="Multi-agent coordination")
    agent_subparsers = agent_parser.add_subparsers(dest="agent_action")

    # agent prompt <role>
    prompt_parser = agent_subparsers.add_parser("prompt", help="Generate agent prompt")
    prompt_parser.add_argument("role", choices=[r.value for r in AgentRole])

    # agent task create
    task_parser = agent_subparsers.add_parser("task", help="Manage agent tasks")
    task_parser.add_argument("task_action", choices=["create", "list", "claim", "complete"])
    task_parser.add_argument("--role", "-r", choices=[r.value for r in AgentRole])
    task_parser.add_argument("--description", "-d")
    task_parser.add_argument("--task-id", "-t")
    task_parser.add_argument("--result", default="")

    # agent handoff
    handoff_parser = agent_subparsers.add_parser("handoff", help="Create handoff")
    handoff_parser.add_argument("from_role", choices=[r.value for r in AgentRole])
    handoff_parser.add_argument("to_role", choices=[r.value for r in AgentRole])
    handoff_parser.add_argument("--context", "-c", required=True)
    handoff_parser.add_argument("--feature", "-f", type=int)

    # agent status
    status_parser = agent_subparsers.add_parser("status", help="Show agent queue status")

    # agent suggest
    suggest_parser = agent_subparsers.add_parser("suggest", help="Suggest next action")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print("Usage: python agents.py <role> <project_path>")
        print("Roles:", ", ".join(r.value for r in AgentRole))
        sys.exit(1)

    role = AgentRole(sys.argv[1])
    project_path = sys.argv[2]

    print(get_agent_prompt(role, project_path))
