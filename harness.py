#!/usr/bin/env python3
"""
Agent Harness - A tool for managing long-running AI agent sessions.

Based on patterns from Anthropic's "Effective Harnesses for Long-Running Agents"
https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents

This harness helps maintain agent progress across multiple context windows through:
- Structured feature lists (JSON)
- Progress tracking files
- Git integration for state management
- Consistent session startup routines
"""

import argparse
import sys
from pathlib import Path

from features import FeatureManager
from progress import ProgressTracker
from session import SessionManager
from agents import AgentCoordinator, AgentRole, get_agent_prompt


def cmd_init(args):
    """Initialize a new project with harness scaffolding."""
    project_path = Path(args.path).resolve()

    print(f"Initializing agent harness in: {project_path}")

    session = SessionManager(project_path)
    session.initialize_project(
        project_name=args.name or project_path.name,
        project_type=args.type
    )

    print("\nHarness initialized successfully!")
    print("\nNext steps:")
    print("  1. Edit features.json to add your feature list")
    print("  2. Run 'python harness.py start' to begin a coding session")


def cmd_start(args):
    """Start a new coding session with proper context loading."""
    project_path = Path(args.path).resolve()

    session = SessionManager(project_path)
    context = session.start_session()

    print("\n" + "=" * 60)
    print("SESSION STARTED")
    print("=" * 60)
    print(f"\nProject: {context['project_name']}")
    print(f"Session: {context['session_id']}")
    print(f"\nRecent commits:")
    for commit in context['recent_commits'][:5]:
        print(f"  - {commit}")

    print(f"\nFeature progress: {context['completed_features']}/{context['total_features']} complete")

    if context['next_feature']:
        print(f"\nSuggested next feature:")
        print(f"  Category: {context['next_feature'].get('category', 'N/A')}")
        print(f"  Description: {context['next_feature']['description']}")
        if context['next_feature'].get('steps'):
            print("  Steps:")
            for step in context['next_feature']['steps']:
                print(f"    - {step}")

    print("\n" + "=" * 60)


def cmd_feature(args):
    """Manage features in the feature list."""
    project_path = Path(args.path).resolve()
    features = FeatureManager(project_path / "features.json")

    if args.action == "list":
        all_features = features.list_features(status=args.status)
        for i, f in enumerate(all_features):
            status = "PASS" if f.get('passes') else "FAIL"
            print(f"[{i}] [{status}] {f['description'][:60]}")

    elif args.action == "add":
        features.add_feature(
            description=args.description,
            category=args.category,
            steps=args.steps.split(";") if args.steps else None
        )
        print(f"Added feature: {args.description}")

    elif args.action == "pass":
        features.mark_passing(args.index)
        print(f"Marked feature {args.index} as passing")

    elif args.action == "fail":
        features.mark_failing(args.index)
        print(f"Marked feature {args.index} as failing")

    elif args.action == "next":
        next_feature = features.get_next_feature()
        if next_feature:
            print(f"Next feature to implement:")
            print(f"  Index: {next_feature['index']}")
            print(f"  Category: {next_feature.get('category', 'N/A')}")
            print(f"  Description: {next_feature['description']}")
            if next_feature.get('steps'):
                print("  Steps:")
                for step in next_feature['steps']:
                    print(f"    - {step}")
        else:
            print("All features are passing!")


def cmd_progress(args):
    """Log progress or view progress history."""
    project_path = Path(args.path).resolve()
    tracker = ProgressTracker(project_path / "claude-progress.txt")

    if args.action == "log":
        tracker.log(args.message, category=args.category)
        print("Progress logged.")

    elif args.action == "view":
        entries = tracker.get_recent(count=args.count)
        for entry in entries:
            print(f"[{entry['timestamp']}] [{entry['category']}] {entry['message']}")

    elif args.action == "summary":
        summary = tracker.get_summary()
        print(summary)


def cmd_commit(args):
    """Create a git commit with proper formatting."""
    project_path = Path(args.path).resolve()
    session = SessionManager(project_path)

    session.create_commit(
        message=args.message,
        feature_index=args.feature
    )
    print(f"Committed: {args.message}")


def cmd_status(args):
    """Show current harness status."""
    project_path = Path(args.path).resolve()
    session = SessionManager(project_path)

    status = session.get_status()

    print("\n" + "=" * 60)
    print("HARNESS STATUS")
    print("=" * 60)
    print(f"\nProject: {status['project_name']}")
    print(f"Git branch: {status['git_branch']}")
    print(f"Uncommitted changes: {'Yes' if status['has_changes'] else 'No'}")
    print(f"\nFeatures: {status['completed_features']}/{status['total_features']} complete")
    print(f"Progress entries: {status['progress_entries']}")
    print(f"Total commits: {status['total_commits']}")


def cmd_agent(args):
    """Multi-agent coordination commands."""
    project_path = Path(args.path).resolve()
    coordinator = AgentCoordinator(project_path)

    if args.agent_action == "prompt":
        role = AgentRole(args.role)
        prompt = get_agent_prompt(role, str(project_path))
        print(prompt)

    elif args.agent_action == "task":
        if args.task_action == "create":
            role = AgentRole(args.role)
            task_id = coordinator.create_task(
                role=role,
                description=args.description,
                feature_index=args.feature
            )
            print(f"Created task: {task_id}")

        elif args.task_action == "list":
            status = coordinator.get_queue_status()
            print("\nAgent Task Queue:")
            for role, stats in status["by_role"].items():
                if stats["total"] > 0:
                    print(f"  {role}: {stats['pending']} pending, {stats['in_progress']} in progress, {stats['completed']} done")

        elif args.task_action == "claim":
            if coordinator.claim_task(args.task_id):
                print(f"Claimed task: {args.task_id}")
            else:
                print(f"Could not claim task: {args.task_id}")

        elif args.task_action == "complete":
            coordinator.complete_task(args.task_id, result=args.result)
            print(f"Completed task: {args.task_id}")

    elif args.agent_action == "handoff":
        from_role = AgentRole(args.from_role)
        to_role = AgentRole(args.to_role)
        coordinator.create_handoff(
            from_role=from_role,
            to_role=to_role,
            context=args.context,
            feature_index=args.feature
        )
        print(f"Created handoff: {from_role.value} -> {to_role.value}")

    elif args.agent_action == "status":
        status = coordinator.get_queue_status()
        print("\n" + "=" * 60)
        print("AGENT QUEUE STATUS")
        print("=" * 60)
        print(f"\nTotal tasks: {status['total']}")
        print(f"  Pending: {status['by_status']['pending']}")
        print(f"  In Progress: {status['by_status']['in_progress']}")
        print(f"  Completed: {status['by_status']['completed']}")
        print(f"  Failed: {status['by_status']['failed']}")

    elif args.agent_action == "suggest":
        suggestion = coordinator.suggest_next_action()
        print("\nSuggested next action:")
        print(f"  Agent: {suggestion['agent'].value}")
        print(f"  Action: {suggestion['action']}")
        print(f"  Reason: {suggestion['reason']}")
        if 'feature_index' in suggestion:
            print(f"  Feature: {suggestion['feature_index']}")


def cmd_test(args):
    """Run browser tests for features."""
    project_path = Path(args.path).resolve()

    try:
        from browser_testing import BrowserTester, run_all_feature_tests
    except ImportError as e:
        print("Browser testing requires Playwright. Install with:")
        print("  pip install playwright")
        print("  playwright install chromium")
        sys.exit(1)

    if args.install:
        BrowserTester.ensure_playwright()
        print("Playwright installed successfully!")
        return

    if args.action == "run":
        print(f"Running browser tests against {args.url}...")
        results = run_all_feature_tests(str(project_path), args.url)
        print(f"\n{'=' * 40}")
        print(f"Results: {results['passed']}/{results['total']} passed")

        if results['failed'] > 0:
            print("\nFailed features:")
            for r in results['features']:
                if not r['passed']:
                    print(f"  - {r['feature']['description'][:50]}")
                    print(f"    Error: {r.get('error', 'Unknown')}")

    elif args.action == "screenshot":
        with BrowserTester(project_path, args.url) as tester:
            page = tester.create_page()
            page.goto(args.url)
            path = tester.take_screenshot(page, args.name or "manual")
            print(f"Screenshot saved: {path}")


def main():
    parser = argparse.ArgumentParser(
        description="Agent Harness - Manage long-running AI agent sessions"
    )
    parser.add_argument(
        "--path", "-p",
        default=".",
        help="Path to the project directory"
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init command
    init_parser = subparsers.add_parser("init", help="Initialize harness in a project")
    init_parser.add_argument("--name", "-n", help="Project name")
    init_parser.add_argument(
        "--type", "-t",
        choices=["webapp", "api", "fullstack"],
        default="webapp",
        help="Project type"
    )

    # start command
    start_parser = subparsers.add_parser("start", help="Start a coding session")

    # feature command
    feature_parser = subparsers.add_parser("feature", help="Manage features")
    feature_parser.add_argument(
        "action",
        choices=["list", "add", "pass", "fail", "next"],
        help="Feature action"
    )
    feature_parser.add_argument("--index", "-i", type=int, help="Feature index")
    feature_parser.add_argument("--description", "-d", help="Feature description")
    feature_parser.add_argument("--category", "-c", default="functional", help="Feature category")
    feature_parser.add_argument("--steps", "-s", help="Steps separated by semicolons")
    feature_parser.add_argument(
        "--status",
        choices=["all", "passing", "failing"],
        default="all",
        help="Filter by status"
    )

    # progress command
    progress_parser = subparsers.add_parser("progress", help="Track progress")
    progress_parser.add_argument(
        "action",
        choices=["log", "view", "summary"],
        help="Progress action"
    )
    progress_parser.add_argument("--message", "-m", help="Progress message")
    progress_parser.add_argument("--category", "-c", default="progress", help="Log category")
    progress_parser.add_argument("--count", "-n", type=int, default=10, help="Number of entries to show")

    # commit command
    commit_parser = subparsers.add_parser("commit", help="Create a git commit")
    commit_parser.add_argument("message", help="Commit message")
    commit_parser.add_argument("--feature", "-f", type=int, help="Related feature index")

    # status command
    status_parser = subparsers.add_parser("status", help="Show harness status")

    # agent command
    agent_parser = subparsers.add_parser("agent", help="Multi-agent coordination")
    agent_subparsers = agent_parser.add_subparsers(dest="agent_action")

    # agent prompt
    agent_prompt = agent_subparsers.add_parser("prompt", help="Generate agent prompt")
    agent_prompt.add_argument("role", choices=["initializer", "coding", "verifier", "reviewer", "cleanup"])

    # agent task
    agent_task = agent_subparsers.add_parser("task", help="Manage agent tasks")
    agent_task.add_argument("task_action", choices=["create", "list", "claim", "complete"])
    agent_task.add_argument("--role", "-r", choices=["initializer", "coding", "verifier", "reviewer", "cleanup"])
    agent_task.add_argument("--description", "-d")
    agent_task.add_argument("--task-id", "-t")
    agent_task.add_argument("--feature", "-f", type=int)
    agent_task.add_argument("--result", default="")

    # agent handoff
    agent_handoff = agent_subparsers.add_parser("handoff", help="Create agent handoff")
    agent_handoff.add_argument("from_role", choices=["initializer", "coding", "verifier", "reviewer", "cleanup"])
    agent_handoff.add_argument("to_role", choices=["initializer", "coding", "verifier", "reviewer", "cleanup"])
    agent_handoff.add_argument("--context", "-c", required=True)
    agent_handoff.add_argument("--feature", "-f", type=int)

    # agent status
    agent_subparsers.add_parser("status", help="Show agent queue status")

    # agent suggest
    agent_subparsers.add_parser("suggest", help="Suggest next agent action")

    # test command
    test_parser = subparsers.add_parser("test", help="Browser testing")
    test_parser.add_argument("action", nargs="?", choices=["run", "screenshot"], default="run")
    test_parser.add_argument("--url", "-u", default="http://localhost:3000", help="Base URL to test")
    test_parser.add_argument("--install", action="store_true", help="Install Playwright")
    test_parser.add_argument("--name", "-n", help="Screenshot name")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "init": cmd_init,
        "start": cmd_start,
        "feature": cmd_feature,
        "progress": cmd_progress,
        "commit": cmd_commit,
        "status": cmd_status,
        "agent": cmd_agent,
        "test": cmd_test,
    }

    try:
        commands[args.command](args)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
