#!/usr/bin/env python3
"""
Session management for the agent harness.

Handles:
- Project initialization (creating scaffolding files)
- Session startup (loading context, git logs, progress)
- Session teardown (committing, logging)
- Git integration for state management
"""

import json
import subprocess
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from features import FeatureManager, create_sample_features
from progress import ProgressTracker


class SessionManager:
    """Manages agent sessions for a project."""

    def __init__(self, project_path: Path):
        self.project_path = Path(project_path)
        self.features_path = self.project_path / "features.json"
        self.progress_path = self.project_path / "claude-progress.txt"
        self.config_path = self.project_path / ".harness" / "config.json"
        self.init_script_path = self.project_path / "init.sh"

        self.features = FeatureManager(self.features_path)
        self.progress = ProgressTracker(self.progress_path)

    def _run_git(self, *args) -> tuple[bool, str]:
        """Run a git command and return (success, output)."""
        try:
            result = subprocess.run(
                ["git"] + list(args),
                cwd=self.project_path,
                capture_output=True,
                text=True
            )
            return result.returncode == 0, result.stdout.strip()
        except Exception as e:
            return False, str(e)

    def _is_git_repo(self) -> bool:
        """Check if the project is a git repository."""
        success, _ = self._run_git("rev-parse", "--git-dir")
        return success

    def _init_git(self):
        """Initialize a git repository if not already initialized."""
        if not self._is_git_repo():
            self._run_git("init")

    def _get_recent_commits(self, count: int = 10) -> list:
        """Get recent commit messages."""
        success, output = self._run_git(
            "log", "--oneline", f"-{count}", "--format=%s"
        )
        if success and output:
            return output.split("\n")
        return []

    def _get_git_branch(self) -> str:
        """Get current git branch."""
        success, output = self._run_git("branch", "--show-current")
        return output if success else "unknown"

    def _has_uncommitted_changes(self) -> bool:
        """Check if there are uncommitted changes."""
        success, output = self._run_git("status", "--porcelain")
        return bool(output)

    def _load_config(self) -> dict:
        """Load harness configuration."""
        if self.config_path.exists():
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_config(self, config: dict):
        """Save harness configuration."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)

    def initialize_project(
        self,
        project_name: str,
        project_type: str = "webapp"
    ):
        """Initialize a project with harness scaffolding."""
        # Create project directory if needed
        self.project_path.mkdir(parents=True, exist_ok=True)

        # Initialize git
        self._init_git()

        # Create config
        config = {
            "project_name": project_name,
            "project_type": project_type,
            "created_at": datetime.now().isoformat(),
            "sessions": []
        }
        self._save_config(config)

        # Create init.sh script
        init_script = self._generate_init_script(project_type)
        with open(self.init_script_path, "w", encoding="utf-8") as f:
            f.write(init_script)

        # Create sample features.json
        self.features.create_initial_list(create_sample_features())

        # Create initial progress entry
        self.progress.log(
            f"Project '{project_name}' initialized with harness scaffolding",
            category="session_start"
        )

        # Create .gitignore if it doesn't exist
        gitignore_path = self.project_path / ".gitignore"
        if not gitignore_path.exists():
            gitignore_content = """# Dependencies
node_modules/
__pycache__/
venv/
.venv/

# Build outputs
dist/
build/
*.egg-info/

# IDE
.idea/
.vscode/
*.swp
*.swo

# Environment
.env
.env.local

# OS
.DS_Store
Thumbs.db

# Logs
*.log
npm-debug.log*
"""
            with open(gitignore_path, "w", encoding="utf-8") as f:
                f.write(gitignore_content)

        # Create CLAUDE.md with agent instructions
        claude_md_path = self.project_path / "CLAUDE.md"
        claude_md_content = f"""# Agent Instructions for {project_name}

## Session Startup Routine

When starting a new session, follow these steps:

1. Run `pwd` to confirm you're in the correct directory
2. Review git logs: `git log --oneline -10`
3. Read the progress file: `cat claude-progress.txt`
4. Check feature list: `python harness.py feature list`
5. Get the next feature: `python harness.py feature next`
6. Start the dev server: `./init.sh` (or `bash init.sh` on Windows)
7. Run a basic test to ensure the app is in a working state
8. Begin implementing the selected feature

## Working on Features

- Work on ONE feature at a time
- Make small, incremental commits
- Update progress regularly: `python harness.py progress log -m "message"`
- Mark features as passing only after verification
- Test changes from a user's perspective

## Commit Guidelines

Use descriptive commit messages that explain the "why":
- `feat: Add user login form with validation`
- `fix: Resolve null pointer in user service`
- `refactor: Extract API client to separate module`

## Important Files

- `features.json` - Feature list (only modify "passes" field)
- `claude-progress.txt` - Progress log across sessions
- `init.sh` - Development server startup script
- `.harness/config.json` - Harness configuration

## Recovery from Broken State

If the project is in a broken state:
1. Check `git log` for recent commits
2. Use `git diff` to see uncommitted changes
3. Consider `git stash` or `git checkout .` to reset
4. Re-run `./init.sh` to restart fresh
"""
        with open(claude_md_path, "w", encoding="utf-8") as f:
            f.write(claude_md_content)

        # Initial commit
        self._run_git("add", "-A")
        self._run_git(
            "commit", "-m",
            f"Initialize project with agent harness scaffolding"
        )

        print(f"Created: .harness/config.json")
        print(f"Created: features.json")
        print(f"Created: claude-progress.txt")
        print(f"Created: init.sh")
        print(f"Created: CLAUDE.md")
        print(f"Created: .gitignore")
        print(f"Created initial git commit")

    def _generate_init_script(self, project_type: str) -> str:
        """Generate an init.sh script based on project type."""
        scripts = {
            "webapp": """#!/bin/bash
# Development server startup script

echo "Starting development environment..."

# Check for package.json (Node.js project)
if [ -f "package.json" ]; then
    echo "Detected Node.js project"

    # Install dependencies if node_modules doesn't exist
    if [ ! -d "node_modules" ]; then
        echo "Installing dependencies..."
        npm install
    fi

    # Start the dev server
    echo "Starting development server..."
    npm run dev
    exit 0
fi

# Check for requirements.txt (Python project)
if [ -f "requirements.txt" ]; then
    echo "Detected Python project"

    # Create venv if it doesn't exist
    if [ ! -d "venv" ]; then
        echo "Creating virtual environment..."
        python -m venv venv
    fi

    # Activate and install
    source venv/bin/activate 2>/dev/null || source venv/Scripts/activate
    pip install -r requirements.txt

    # Try common entry points
    if [ -f "app.py" ]; then
        python app.py
    elif [ -f "main.py" ]; then
        python main.py
    else
        echo "No entry point found. Please specify how to start the server."
    fi
    exit 0
fi

echo "Could not detect project type. Please configure init.sh manually."
""",
            "api": """#!/bin/bash
# API server startup script

echo "Starting API server..."

# Check for package.json (Node.js project)
if [ -f "package.json" ]; then
    if [ ! -d "node_modules" ]; then
        npm install
    fi
    npm run start:dev
    exit 0
fi

# Check for requirements.txt (Python project)
if [ -f "requirements.txt" ]; then
    source venv/bin/activate 2>/dev/null || source venv/Scripts/activate
    pip install -r requirements.txt

    # Try FastAPI/uvicorn
    if grep -q "fastapi" requirements.txt; then
        uvicorn main:app --reload
    elif grep -q "flask" requirements.txt; then
        flask run --reload
    else
        python main.py
    fi
    exit 0
fi

echo "Could not detect project type."
""",
            "fullstack": """#!/bin/bash
# Full-stack development startup script

echo "Starting full-stack development environment..."

# Function to run in background
run_backend() {
    cd backend 2>/dev/null || cd api 2>/dev/null || cd server 2>/dev/null
    if [ -f "package.json" ]; then
        npm install && npm run dev
    elif [ -f "requirements.txt" ]; then
        pip install -r requirements.txt && python main.py
    fi
}

run_frontend() {
    cd frontend 2>/dev/null || cd client 2>/dev/null || cd web 2>/dev/null
    if [ -f "package.json" ]; then
        npm install && npm run dev
    fi
}

# Start backend in background
run_backend &
BACKEND_PID=$!

# Start frontend
run_frontend

# Cleanup on exit
trap "kill $BACKEND_PID 2>/dev/null" EXIT
"""
        }
        return scripts.get(project_type, scripts["webapp"])

    def start_session(self) -> dict:
        """Start a new coding session with context loading."""
        config = self._load_config()
        session_id = str(uuid.uuid4())[:8]

        # Log session start
        self.progress.log_session_start(session_id)

        # Update config with session
        if "sessions" not in config:
            config["sessions"] = []
        config["sessions"].append({
            "id": session_id,
            "started_at": datetime.now().isoformat()
        })
        self._save_config(config)

        # Gather context
        recent_commits = self._get_recent_commits(10)
        feature_progress = self.features.get_progress()
        next_feature = self.features.get_next_feature()

        return {
            "session_id": session_id,
            "project_name": config.get("project_name", "Unknown"),
            "recent_commits": recent_commits,
            "total_features": feature_progress["total"],
            "completed_features": feature_progress["passing"],
            "next_feature": next_feature,
            "progress_context": self.progress.get_context_for_agent()
        }

    def end_session(self, session_id: str, summary: str = ""):
        """End a coding session."""
        self.progress.log_session_end(session_id, summary)

    def create_commit(self, message: str, feature_index: Optional[int] = None):
        """Create a git commit with proper formatting."""
        # Stage all changes
        self._run_git("add", "-A")

        # If feature index provided, include it in the message
        if feature_index is not None:
            message = f"[feature-{feature_index}] {message}"

        # Commit
        success, output = self._run_git("commit", "-m", message)
        if not success:
            raise RuntimeError(f"Git commit failed: {output}")

        # Log progress
        self.progress.log(f"Committed: {message}", category="progress")

    def get_status(self) -> dict:
        """Get current harness status."""
        config = self._load_config()
        feature_progress = self.features.get_progress()

        _, commits_output = self._run_git("rev-list", "--count", "HEAD")
        total_commits = int(commits_output) if commits_output.isdigit() else 0

        return {
            "project_name": config.get("project_name", "Unknown"),
            "git_branch": self._get_git_branch(),
            "has_changes": self._has_uncommitted_changes(),
            "total_features": feature_progress["total"],
            "completed_features": feature_progress["passing"],
            "progress_entries": len(self.progress.get_all()),
            "total_commits": total_commits
        }

    def generate_agent_prompt(self) -> str:
        """Generate a prompt for injecting into an agent."""
        config = self._load_config()
        feature_progress = self.features.get_progress()
        next_feature = self.features.get_next_feature()
        recent_commits = self._get_recent_commits(5)

        prompt_parts = [
            f"# Project: {config.get('project_name', 'Unknown')}",
            "",
            "## Current Status",
            f"- Features: {feature_progress['passing']}/{feature_progress['total']} complete",
            f"- Git branch: {self._get_git_branch()}",
            "",
            "## Recent Commits",
        ]

        for commit in recent_commits:
            prompt_parts.append(f"- {commit}")

        prompt_parts.append("")
        prompt_parts.append("## Progress Log (last 20 entries)")
        prompt_parts.append(self.progress.get_context_for_agent())

        if next_feature:
            prompt_parts.extend([
                "",
                "## Next Feature to Implement",
                f"Index: {next_feature['index']}",
                f"Category: {next_feature.get('category', 'N/A')}",
                f"Description: {next_feature['description']}",
            ])
            if next_feature.get("steps"):
                prompt_parts.append("Steps:")
                for step in next_feature["steps"]:
                    prompt_parts.append(f"  - {step}")

        prompt_parts.extend([
            "",
            "## Instructions",
            "1. Review the progress log and recent commits",
            "2. Work on the suggested feature (or select another failing feature)",
            "3. Make incremental commits with clear messages",
            "4. Update progress: `python harness.py progress log -m 'message'`",
            "5. Mark feature as passing when complete: `python harness.py feature pass -i INDEX`",
        ])

        return "\n".join(prompt_parts)
